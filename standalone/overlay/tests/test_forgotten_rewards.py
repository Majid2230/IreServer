"""Verified Depth I victory rolls, native Codex claims and Relic awakening."""
from collections import Counter
import json
import os
import unittest
from unittest.mock import patch

from expansion import forgotten_rewards as rewards
from test_server import EncryptedBMNet
from test_solo_collection_buffs import DATA, request, rows


CARDS = {
    175600: ((8, 12), (3200006, 3200110), [97600]),
    175601: ((7, 10), (3200211, 3200315), [97601]),
    175602: ((5, 20), (3200401, 3200501, 3200601, 3200701, 3200801, 3200901), [25009, 97602]),
}
AWAKEN = ((3200030, 3160000, 3002016), (3200230, 3160001, 3004216), (3200430, 3160002, 3201016))


class Odds(unittest.TestCase):
    def test_every_boundary_and_combination(self):
        for card, (rates, gear, _) in CARDS.items():
            for mask in range(4):
                with self.subTest(card=card, mask=mask):
                    draws = [rate - ((mask >> i) & 1) for i, rate in enumerate(rates)]
                    with patch.object(rewards, "randrange", side_effect=draws) as rng, \
                            patch.object(rewards, "choice", return_value=gear[-1]) as piece:
                        expected = [idx for i, idx in enumerate((gear[0], gear[-1])) if mask & 1 << i]
                        self.assertEqual(rewards.roll(card), expected)
                    self.assertEqual([call.args for call in rng.call_args_list], [(100,)] * 2)
                    if card == 175602 and mask & 2:
                        piece.assert_called_once_with(list(gear[1:]))
                    else:
                        piece.assert_not_called()
        self.assertEqual(rewards.roll(175599), [])
        self.assertEqual(rewards.roll(175603), [])


class ForgottenPackets(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        cls.items = {int(i["Index"]): i for i in rows("Item")}
        if 3200006 not in cls.items:
            raise unittest.SkipTest("Generate the Forgotten Relics catalog first")
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="0"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gold=200000, gem=10000)
        with self.db.packet():
            self.player()["quests"]["cleared_map"].update({"20001:1": True, "20035:1": True, "20063:1": True})

    def player(self):
        return self.db.get_player("guest-A")

    def add(self, idx, amount=1):
        return dict(self.db.add_item("guest-A", idx, amount), item_count=amount)

    def reload(self):
        self.db.data = {"players": {}}
        self.db._load()
        self.c, _ = self.login("guest-A")

    def test_paid_reentry_first_repeat_and_spoofed_pickup(self):
        for card, (_, gear, first) in CARDS.items():
            for n in range(2):
                req = dict(crack_index=card, crack_level=1)
                self.send(self.c, 82005, crack_index=card, is_gem=True)
                with patch.object(rewards, "randrange", return_value=0) as rng, \
                        patch.object(rewards, "choice", return_value=gear[-1]):
                    actors = self.send(self.c, 82009, **req)["boss_data"]
                    self.reload()
                    self.assertEqual(self.send(self.c, 82009, **req)["boss_data"], actors)
                    self.assert_rejected(self.c, 82015, 306, items_drop=[dict(item_index=gear[0], item_count=1)])
                    rng.assert_not_called()
                    win = self.send(self.c, 82015, items_drop=[])
                    self.assert_rejected(self.c, 82015, 9997, items_drop=[])
                    self.assertEqual(rng.call_count, 2)
                expected = ([] if n else first) + [gear[0], gear[-1], 96200]
                self.assertEqual([i["item_index"] for i in win["get_quest_Items"]], expected)
                received = Counter()
                for slot in win["total_remain_items"]:
                    received[slot["item_index"]] += slot["get_item_count"]
                self.assertEqual(received, Counter(expected) + Counter({96200:2}))
                self.reload()
                self.assert_rejected(self.c, 82015, 9997, items_drop=[])
                self.assertEqual(self.player()["exp_cards"][str(card)], n + 1)

    def test_no_generic_boxes_or_ordinary_rift_pickups(self):
        from WorldUtilities.item_handler_boxes import pools
        for table in pools(str(DATA / "SystemData_Item.csv")):
            for box,weights in table.items():
                special={i for _,pool in weights for i in pool if 3200000<=i<3210000}
                self.assertEqual(special,{3201016} if box==97764 else set(),box)
        for q in rows("Quest"):
            drops = {int(i) for i in q["DropItems"].split(",") if i}
            self.assertFalse(any(3200000 <= i < 3210000 for i in drops), q["Index"])

    def test_two_native_claims_missing_owned_then_replayed(self):
        catalog = json.loads((DATA / "SystemData_Collection.json").read_text())
        for page, ids, gem in ((740000, (3200016, 3200216, 3200416), 40),
                               (740001, CARDS[175602][1][1:], 20)):
            row, = [r for r in catalog if r["Index"] == page]
            self.assertEqual(row["CollectItemGroup"], [self.items[i]["Group"] for i in ids])
            for i in ids[:-1]:
                self.add(i)
            self.assert_rejected(self.c, 80247, 839, **request(row))
            self.add(ids[-1])
            before = self.profile(self.c)["character_gem"]
            self.assertEqual(self.send(self.c, 80247, **request(row))["remain_gem"], before + gem)
            self.reload()
            self.assert_rejected(self.c, 80247, 9999, **request(row))

    def test_all_recipes_conserve_plus_experience_and_serial(self):
        from WorldUtilities.item_handler import _transcendence_entry
        with self.db.packet():
            self.player()["quests"]["cleared_map"]["20063:6"] = True
        for original, part, result in AWAKEN:
            main = self.add(original)
            sn = main["inven_sn"]
            mats = [self.add(part, 10), self.add(96200, 50)]
            req = dict(compose_main=main, compose_material=mats, compose_sub=[])
            self.send(self.c, 80259, itemdata=dict(set_num=0, weapon=sn, head=2, set_name="Awaken"))
            with self.db.packet():
                slot = next(i for i in self.player()["inventory"] if i["inven_sn"] == sn)
                slot.update(transcendence_level=40, transcendence_exp=0,
                            bonus_roll=dict(bonusattack=1, bonuselement=0, bonusabnormal=0),
                            items_socket=[dict(socket_arr=1, socket_index=96000, isfree=True)],
                            items_skill=[dict(skill_index=4, skill_point=51), dict(skill_index=6, skill_point=14)])
                self.player()["inven_index"] = len(self.player()["inventory"])
            old = self.inventory(self.c)[sn]
            made = self.send(self.c, 82325, **req)
            self.assertEqual((made["compose_main"]["item_count"], made["compose_main"]["inven_sn"]), (0, sn))
            self.assertEqual([i["item_count"] for i in made["compose_material"]], [0, 0])
            out = made["compose_result"]
            self.assertEqual((out["item_count"], out["item_index"], out["inven_sn"]), (1, result, sn))
            self.assertEqual(out["items_socket"][:len(old["items_socket"])], old["items_socket"])
            self.assertEqual(out["items_skill"], old["items_skill"])
            cost = _transcendence_entry(int(self.items[result]["TranscendenceIndex"]), out["transcendence_level"])
            self.assertEqual(cost["SumExp"] + out["transcendence_exp"], 4198400 if original == 3200430 else 2099200)
            self.assertEqual(made["remain_gold"], 200000)
            self.reload()
            self.assertEqual(self.inventory(self.c)[sn], out)
            self.assertEqual(self.send(self.c, 80203)["itemset_list"][0]["weapon"], sn)
            self.assert_rejected(self.c, 82325, 306, **req)

    def test_invalid_awakening_never_spends(self):
        main = self.add(3200030)
        part, shard = self.add(3160000, 11), self.add(96200, 51)
        valid = [dict(part, item_count=10), dict(shard, item_count=50)]
        req = dict(compose_main=main, compose_material=valid)
        self.assert_rejected(self.c, 82325, 403, **req)
        with self.db.packet():
            self.player()["quests"]["cleared_map"]["20063:5"] = True
        self.assert_rejected(self.c, 82325, 306, **req, compose_sub=[self.add(3200030)])
        for slot in (main, part, shard):
            self.send(self.c, 80257, inven_sn=slot["inven_sn"], islock=True)
            self.assert_rejected(self.c, 82325, 306, **req)
            self.send(self.c, 80257, inven_sn=slot["inven_sn"], islock=False)
        self.assert_rejected(self.c, 82325, 306, compose_main=main, compose_material=valid + valid)
        for wrong in ([part, shard], [part], [self.add(3160001, 10), valid[1]], [valid[0], dict(shard, item_count=49)]):
            self.assert_rejected(self.c, 82325, 839, compose_main=main, compose_material=wrong)
        with self.db.packet():
            next(s for s in self.player()["inventory"] if s["inven_sn"] == main["inven_sn"])["item_state"] = 1
        self.assert_rejected(self.c, 82325, 306, **req)
