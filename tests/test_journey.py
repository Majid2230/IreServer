"""Read-only character journal and retired development supplies through the local and encrypted routes."""
from copy import deepcopy
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class Journey(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.c = self.create()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                     IRE_TEST_UNLIMITED="0"))
        from expansion import journey
        self.rules = journey

    def player(self):
        return self.db.get_player("guest-A")

    def board(self, tap=0, profile="guest-A", character=10000, status=200, **extra):
        packet = dict(pid=91542,packet=dict(profile=profile,character=character,tap=tap,**extra))
        response = self.c.post("/patch/",json=packet)
        self.assertEqual(response.status_code,status)
        return response.get_data(as_text=True).split("|")

    def test_old_switches_cannot_activate_resources(self):
        before = deepcopy(self.player())
        for tap in (0, 1, 2, 1):
            result = self.board(tap, revision=0)
            self.assertEqual(len(result), 6)
            self.assertEqual(result[0:2], ["41", "0"])
            self.assertEqual(result[4], "0")
        self.assertEqual(self.player(), before)
        self.board(3, status=400)
        self.board(1, revision=-1, status=400)
        self.assertEqual(len(self.board()), 5)

    def test_retire_existing_tracked_loan_once(self):
        with self.db.packet():
            player = self.player()
            player["currency"]["gold"] = 1100
            player["journey"] = {
                "stock": True, "revision": 7,
                "loan": {"coins": {"gold": 1000}, "slots": {},
                         "first_new": player["next_inven_sn"]}
            }
        self.assertEqual(self.board(1, revision=7)[1], "0")
        self.assertEqual(self.player()["currency"]["gold"], 100)
        self.assertNotIn("loan", self.player()["journey"])
        self.assertEqual(self.player()["journey"]["revision"], 8)
        self.assertEqual(self.board(1, revision=7)[5], "8")
        self.assertEqual(self.player()["currency"]["gold"], 100)

    def test_login_retires_test_blade_without_losing_other_items(self):
        with self.db.packet():
            player = self.player()
            for item in player["inventory"]:
                if item.get("item_state") == 1:
                    item["item_state"] = 0
            blade = self.db.add_item("guest-A", 3150000, equipped=True)
            self.assertTrue(self.db.retire_test_gear(player))
            self.assertFalse(self.db.retire_test_gear(player))
            self.assertEqual(player["retired_test_gear"][0]["inven_sn"], blade["inven_sn"])
            self.assertFalse(any(i["item_index"] == 3150000 for i in player["inventory"]))
            self.assertTrue(any(i.get("item_state") == 1 for i in player["inventory"]))

    def test_ambiguous_profile_still_rejected(self):
        self.assertEqual(self.board(1, profile="reinstalled")[1], "0")
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.create("guest-B", "Oak")
        other = deepcopy(self.db.get_player("guest-B"))
        self.board(1, profile="reinstalled", status=400)
        self.assertEqual(self.board(1)[1], "0")
        self.assertEqual(self.db.get_player("guest-B"), other)

    def test_read_only_journal_during_combat_and_first_clear_marks(self):
        with self.db.packet():
            self.player()["quests"]["cleared_map"].update({"20001:1":True,"20014:1":True})
        self.send(self.c,82704,boss_index=176000,boss_grade=1)
        self.assertEqual(self.board(1)[1],"0")
        self.assert_rejected(self.c,82710,9999,add_reward_gold=101)
        self.assertNotIn("boss_marks",self.player())
        res = self.send(self.c,82710,recovery_use_count=0)
        self.assertTrue({96200,97200}.issubset(x["item_index"] for x in res["get_quest_Items"]))
        self.db._load()
        self.assertIn("176000:1:3",self.board()[3])
        self.assert_rejected(self.c,82710,9997,recovery_use_count=0)

    def test_fifth_clear_and_flaskless_each_paid_once(self):
        p = {"exp_cards":{"175300":3}}
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":1}),[96200])
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":0}),[3160000,97202])
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":0}),[])
        self.assertEqual(p["boss_marks"]["175300"],dict(wins=6,badges=7))

