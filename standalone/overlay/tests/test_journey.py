"""The journal reports mastery and shop allowance without changing supplies."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class Journey(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.c = self.create()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                     IRE_TEST_UNLIMITED="1"))
        from expansion import journey
        self.rules = journey

    def player(self):
        return self.db.get_player("guest-A")

    def board(self, tap=0, profile="guest-A", character=10000, status=200, **extra):
        packet = dict(pid=91542,packet=dict(profile=profile,character=character,tap=tap,**extra))
        response = self.c.post("/patch/",json=packet)
        self.assertEqual(response.status_code,status)
        return response.get_data(as_text=True).split("|")

    def test_journal_is_read_only(self):
        before = self.save.read_bytes()
        self.assertEqual(self.board(), ["41", "0", "$40.00 banked / +$40 in 24h 00m", "", "0"])
        self.assertEqual(self.board(revision=5), self.board())
        self.assertEqual(self.save.read_bytes(), before)
        self.assertNotIn("journey", self.player())
        self.assertEqual(self.player()["virtual_shop"]["balance_cents"],4000)

    def test_reject_all_legacy_write_modes(self):
        before = self.save.read_bytes()
        for tap in (True, False, 1, 2, 3, -1, "1", 1.0, None):
            for args in ({}, {"revision": 0}):
                self.board(tap, status=400, **args)
        self.assertEqual(self.save.read_bytes(), before)
        self.assertNotIn("journey", self.player())

    def test_balance_survives_reconnect_and_reinstall(self):
        for _ in range(4):
            self.send(self.c, 80803, index=125130)
        self.assertEqual(self.board()[2],"$0.04 banked / +$40 in 24h 00m")
        self.db._load()
        self.assertEqual(self.board(profile="reinstalled")[2],"$0.04 banked / +$40 in 24h 00m")
        self.assert_rejected(self.c, 80803, 901, index=125105)

    def test_no_restock_or_currency_refund_on_crafting(self):
        self.db.set_currency("guest-A", gold=50000)
        from replay import ROOT
        import json
        recipe = next(r for r in json.loads((ROOT/"DB_Data/SystemData_Recipe.json").read_text())
                      if 3750000 <= r["Index"] < 3750100)
        stone = self.db.add_item("guest-A",recipe["Materials"][0]["Index"],3)
        with self.db.packet():
            self.player()["journey"] = dict(stock=True, loan=dict(
                slots={str(stone["inven_sn"]): [stone["item_index"], 2]}))
            self.player()["inven_index"] = len(self.player()["inventory"])
        result = self.send(self.c,82325,compose_main=dict(stone,item_count=1),
                           compose_material=[dict(stone,item_count=2)])
        self.assertEqual(result["remain_gold"], 20000)
        self.assertEqual(result["compose_result"]["item_index"],recipe["ResultIndex"])
        self.db._load()
        self.assertNotIn(stone["inven_sn"], self.inventory(self.c))
        self.assertEqual(self.db.get_currency("guest-A")["gold"], 20000)

    def test_no_duplicate_shard_after_socketing(self):
        self.db.set_currency("guest-A",gold=500000)
        shard = self.db.add_item("guest-A",99000,1)
        self.board(1,status=400)
        self.send(self.c,80235,inven_sn=1)
        args = dict(inven_sn=1,item_index=45000,shard_item_index=99000)
        res = self.send(self.c,80223,shard_inven_sn=shard["inven_sn"],shard_slot_num=1,**args)
        self.assertEqual(res["remain_shard"]["item_count"],0)
        self.db._load()
        self.assertNotIn(shard["inven_sn"], self.inventory(self.c))
        self.assertEqual(self.inventory(self.c)[1]["items_socket"][0]["socket_index"],99000)

    def test_no_switch_during_combat_and_first_clear_marks(self):
        with self.db.packet():
            self.player()["quests"]["cleared_map"].update({"20001:1":True,"20014:1":True})
        self.send(self.c,82704,boss_index=176000,boss_grade=1)
        self.board(1,status=400)
        self.assert_rejected(self.c,82710,9999,add_reward_gold=101)
        self.assertNotIn("boss_marks",self.player())
        res = self.send(self.c,82710,recovery_use_count=0)
        self.assertTrue({96200,97200}.issubset(x["item_index"] for x in res["get_quest_Items"]))
        self.db._load()
        self.assertIn("176000:1:3",self.board()[3])
        self.assert_rejected(self.c,82710,9997,recovery_use_count=0)

    def test_fifth_clear_and_flaskless_each_paid_once(self):
        p = {"exp_cards":{"175300":3}}
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":1}),[])
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":0}),[3160000,97202])
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":0}),[])
        self.assertEqual(p["boss_marks"]["175300"],dict(wins=6,badges=7))

