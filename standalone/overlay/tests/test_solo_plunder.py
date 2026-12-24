"""Solo Plunder through encrypted BMNet, using only disposable saves."""
from copy import deepcopy
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class SoloPlunder(EncryptedBMNet):
    mine = 185010

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.clock = self.enterContext(patch("QuestsHandlers.plunder.time", return_value=1780000000))
        self.enterContext(patch("time.time", self.clock))
        self.c = self.create()

    def search(self, index=185010):
        return self.send(self.c, 82603, expedition_index=index)["target_list"]

    @staticmethod
    def attack(target):
        return dict(expedition_index=target["expedition_index"], target_character_sn=target["character_sn"])

    def test_searched_npc_with_two_helpers_and_no_extra_players(self):
        from QuestsHandlers import encounters
        helpers = [card["character_sn"] for card in self.send(self.c, 80605)["friends_data"]]
        self.assertEqual(len(helpers), 2)
        before = self.profile(self.c)
        found = self.search()
        self.assertEqual(len(found), 5)
        ids = {card["character_sn"] for card in found}
        self.assertEqual(len(ids), len(found))
        self.assertTrue(ids.isdisjoint(helpers))
        self.assertTrue(all(encounters.npc_card(sn) for sn in ids))
        self.assertFalse(any(card["isLogin"] for card in found))
        self.assertEqual(self.profile(self.c)["character_bone"], before["character_bone"] - 1)
        req = self.attack(found[0])
        self.assert_rejected(self.c, 82605, 1001, **req, is_retake=True)
        self.assert_rejected(self.c, 82605, 1010, **req, friends=[found[0]["character_sn"]])
        self.assert_rejected(self.c, 82605, 1002, **req, friends=[helpers[0]] * 2)
        self.assert_rejected(self.c, 82605, 1002, **req, friends=[{}])
        stage = self.send(self.c, 82605, **req, friends=helpers)
        self.assertEqual(stage["object_data"][0]["index"], 19900)
        actors = stage["comrade_data"]
        self.assertEqual([actor["spawner_type"] for actor in actors], [3, 4, 4])
        self.assertEqual([actor["comrade_data"]["character_sn"] for actor in actors],
                         [found[0]["character_sn"], *helpers])
        self.assertTrue(all(encounters.equipped(actor["comrade_data"]) for actor in actors))
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.send(self.c, 82605, **req, friends=helpers), stage)
        self.assert_rejected(self.c, 82605, 1005, **self.attack(found[1]))
        win = self.send(self.c, 82609, quest=[True] * 3)
        self.assertEqual(win["defender_character_name"], found[0]["character_name"])
        self.assertEqual(win["get_count"], found[0]["total_product"])
        self.assertTrue(win["isplunder"])
        self.assertEqual(self.profile(self.c)["character_gold"], before["character_gold"] + 8000)
        self.assert_rejected(self.c, 82609, 9997)
        self.assert_rejected(self.c, 82603, 1006, expedition_index=self.mine)
        self.assertTrue(self.send(self.c, 82501)["Mine"])
        self.assertEqual(self.send(self.c, 82601)["plunder"][0]["remain_sec"], 1800)
        self.clock.return_value += 1799
        self.assert_rejected(self.c, 82615, 1007, expedition_index=self.mine)
        self.db._load()
        self.clock.return_value += 1
        self.assertEqual(self.send(self.c, 82615, expedition_index=self.mine)["get_count"], 8000)
        self.assert_rejected(self.c, 82615, 1015, expedition_index=self.mine)
        self.assertFalse(self.send(self.c, 82501)["Mine"])
        self.assertEqual(self.profile(self.c)["character_gold"], before["character_gold"] + 16000)
        self.assertEqual(set(self.db.data["players"]), {"guest-A"})

    def test_no_fee_on_empty_catalog_and_no_real_player_interactions(self):
        other = self.create("guest-B", "Elm")
        human = self.profile(other)["character_sn"]
        saved = deepcopy(self.db.get_player("guest-B"))
        with patch("QuestsHandlers.encounters.npc_cards", return_value=[]):
            self.assert_rejected(self.c, 82603, 1001, expedition_index=self.mine)
        with patch("QuestsHandlers.plunder.player_by_sn", side_effect=AssertionError("player lookup")):
            choices = self.search()
            self.assertNotIn(human, {card["character_sn"] for card in choices})
            for sn in (human, 0, -1, self.profile(self.c)["character_sn"]):
                self.assert_rejected(self.c, 82605, 1001, expedition_index=self.mine, target_character_sn=sn)
            req = self.attack(choices[0])
            self.assert_rejected(self.c, 82605, 1010, **req, friends=[human])
            self.send(self.c, 82605, **req)
            self.send(self.c, 82609)
        self.assertEqual(self.db.get_player("guest-B"), saved)
        self.assertEqual(set(self.db.data["players"]), {"guest-A", "guest-B"})

    def test_failure_timeout_and_superseded_battle_do_not_award(self):
        before = self.profile(self.c)
        for mode in ("lose", "timeout", "supersede"):
            req = self.attack(self.search()[0])
            self.send(self.c, 82605, **req)
            if mode == "lose":
                self.send(self.c, 82611)
            elif mode == "timeout":
                self.clock.return_value += 300
            else:
                self.send(self.c, 80407, quest_index=20001, quest_level=1)
            self.assert_rejected(self.c, 82609, 9997)
            self.assert_rejected(self.c, 82611, 9997)
            self.assert_rejected(self.c, 82605, 1001, **req)
            self.assertEqual(self.send(self.c, 82601)["plunder"], [])
        self.assertEqual(self.profile(self.c)["character_gold"], before["character_gold"])
        self.assertEqual(self.profile(self.c)["character_bone"], before["character_bone"] - 3)

    def test_offered_grade_does_not_change_when_upgrading_own_facility(self):
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20012:1"] = True
        req = self.attack(self.search()[0])
        self.send(self.c, 82209, expedition_index=self.mine, pay_type=0)
        stage = self.send(self.c, 82605, **req)
        self.assertEqual((stage["expedition_level"], stage["object_data"][0]["index"]), (1, 19900))
        self.assertEqual(self.send(self.c, 82609)["get_count"], 8000)
        self.clock.return_value += 1800
        self.assertEqual(self.send(self.c, 82615, expedition_index=self.mine)["get_count"], 8000)
        higher = self.search()[0]
        self.assertEqual((higher["expedition_level"], higher["total_product"]), (2, 17600))
        self.assertEqual(self.send(self.c, 82605, **self.attack(higher))["object_data"][0]["index"], 19901)

    def test_bone_and_refinery_rewards_and_fees(self):
        self.assert_rejected(self.c, 82603, 303, expedition_index=185020)
        self.db.set_currency("guest-A", gold=3500, bone=0)
        for index, symbol, amount in ((185020, 19930, 21), (185030, 19960, 6)):
            target = self.search(index)[0]
            start = self.send(self.c, 82605, **self.attack(target))
            self.assertEqual(start["object_data"][0]["index"], symbol)
            result = self.send(self.c, 82609)
            self.assertEqual(result["get_count"], amount)
        self.assertEqual(self.profile(self.c)["character_gold"], 0)
        self.assertEqual(self.profile(self.c)["character_bone"], 21 - 9)
        item = result["get_item"]
        self.assertEqual((item["item_index"], item["item_count"]), (97200, 6))
        self.clock.return_value += 43200
        claim = self.send(self.c, 82615, expedition_index=185030)
        self.assertEqual(claim["get_item"]["item_count"], 12)
        self.assertEqual(claim["get_item"]["get_item_count"], 6)
        self.assert_rejected(self.c, 82615, 1015, expedition_index=185030)

    def test_refinery_pays_one_serial_per_reply_and_reloads_after_each_payout(self):
        self.db.set_currency("guest-A", gold=1500, bone=9)
        original = self.db.add_item("guest-A", 97200, 994)["inven_sn"]
        before = self.inventory(self.c)
        self.send(self.c, 82605, **self.attack(self.search(185030)[0]))
        self.assertEqual(self.inventory(self.c), before)
        win = self.send(self.c, 82609)
        item = win["get_item"]
        fresh = item["inven_sn"]
        self.assertNotIn(fresh, before)
        self.assertEqual((item["item_index"], item["item_count"], item["get_item_count"]), (97200, 6, 6))
        self.assertEqual((win["get_count"], win["remain_count"]), (6, 6))
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.inventory(self.c), {**before, fresh: item})
        self.assert_rejected(self.c, 82609, 9997)
        self.clock.return_value += 43199
        self.assertEqual(self.send(self.c, 82601)["plunder"][0]["remain_sec"], 1)
        self.assert_rejected(self.c, 82615, 1007, expedition_index=185030)
        self.clock.return_value += 1
        claim = self.send(self.c, 82615, expedition_index=185030)
        self.assertEqual(claim["get_item"], dict(item, item_count=12))
        self.assertEqual((claim["get_count"], claim["remain_count"]), (6, 12))
        self.db._load()
        self.c, _ = self.login("guest-A")
        after = self.inventory(self.c)
        self.assertEqual(after[original], before[original])
        self.assertEqual(after[fresh]["item_count"], 12)
        self.assertEqual(set(after), set(before) | {fresh})
        self.assertEqual(self.send(self.c, 82601)["plunder"], [])
        self.assert_rejected(self.c, 82615, 1015, expedition_index=185030)

    def test_refinery_can_allocate_a_new_slot_only_at_collection(self):
        self.db.set_currency("guest-A", gold=1500, bone=9)
        original = self.db.add_item("guest-A", 97200, 992)["inven_sn"]
        self.send(self.c, 82605, **self.attack(self.search(185030)[0]))
        self.assertEqual(self.send(self.c, 82609)["get_item"]["item_count"], 998)
        self.clock.return_value += 43200
        item = self.send(self.c, 82615, expedition_index=185030)["get_item"]
        self.assertNotEqual(item["inven_sn"], original)
        self.assertEqual((item["item_count"], item["get_item_count"]), (6, 6))
        self.db._load()
        self.assertEqual(self.inventory(self.c)[original]["item_count"], 998)
        self.assertEqual(self.inventory(self.c)[item["inven_sn"]], item)

    def test_refinery_cannot_charge_or_lose_a_claim_without_room_for_a_whole_stack(self):
        self.db.set_currency("guest-A", gold=1500, bone=9)
        stack = self.db.add_item("guest-A", 97200, 994)
        capacity = self.db.get_player("guest-A")["inven_index"]
        self.db.add_item("guest-A", 45000, capacity - len(self.inventory(self.c)))
        self.assert_rejected(self.c, 82603, 324, expedition_index=185030)
        self.db.consume_inventory_slot("guest-A", stack["inven_sn"], 5)
        self.send(self.c, 82605, **self.attack(self.search(185030)[0]))
        self.assertEqual(self.send(self.c, 82609)["get_item"]["item_count"], 995)
        self.clock.return_value += 43200
        self.assert_rejected(self.c, 82615, 324, expedition_index=185030)
        self.db._load()
        self.db.consume_inventory_slot("guest-A", stack["inven_sn"], 2)
        self.assertEqual(self.send(self.c, 82615, expedition_index=185030)["get_item"]["item_count"], 999)

    def test_player_attempt_cannot_be_completed_in_solo(self):
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.create("guest-B", "Elm")
            req = self.attack(self.search()[0])
            self.send(self.c, 82605, **req)
        saved = deepcopy(self.db.get_player("guest-B"))
        self.assert_rejected(self.c, 82609, 9997)
        self.assert_rejected(self.c, 82605, 1001, **req)
        self.send(self.c, 82605, **self.attack(self.search()[0]))
        self.send(self.c, 82609)
        self.assertEqual(self.db.get_player("guest-B"), saved)

    def test_npc_attempt_cannot_be_replayed_in_player_mode(self):
        req = self.attack(self.search()[0])
        with patch.dict(os.environ, IRE_SOLO="0"), patch(
                "QuestsHandlers.plunder.player_by_sn", side_effect=AssertionError("NPC used as player")):
            self.assert_rejected(self.c, 82605, 1001, **req)
            self.assert_rejected(self.c, 82605, 1001, **req, is_retake=True)
        self.send(self.c, 82605, **req)
        self.db._load()
        with patch.dict(os.environ, IRE_SOLO="0"), patch(
                "QuestsHandlers.plunder.player_by_sn", side_effect=AssertionError("NPC used as player")):
            self.assert_rejected(self.c, 82609, 9997)
            self.assert_rejected(self.c, 82605, 1001, **req)
            self.assertEqual(self.send(self.c, 82601)["plunder"], [])
        self.assert_rejected(self.c, 82609, 9997)
