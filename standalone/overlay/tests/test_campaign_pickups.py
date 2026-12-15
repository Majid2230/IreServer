"""New solo saves should not be over capacity by the second battle."""
from collections import Counter
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class SoloPickups(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.client = self.create()

    def collect_all(self, index):
        req = dict(quest_index=index, quest_level=1)
        start = self.send(self.client, 80407, **req)
        self.db._load()
        self.assertEqual(start, self.send(self.client, 80407, **req))
        self.assertTrue(all(len(node["drop_items"]) == 1 for node in start["item_data"]))
        drops = Counter()
        for node in start["item_data"] + start["monster_data"]:
            for item in node["drop_items"]:
                drops[item["item_index"]] += item["item_count"]
        self.assertEqual(sum(drops.values()), 4 if index in (20005, 20014) else 3)
        pickups = [dict(item_index=k, item_count=v) for k, v in drops.items()]
        inflated = [dict(pickups[0], item_count=pickups[0]["item_count"] + 1)]
        self.assert_rejected(self.client, 80403, 306, items_drop=inflated)
        inventory = self.inventory(self.client)
        before = Counter()
        for slot in inventory.values():
            before[slot['item_index']] += slot['item_count']
        result = self.send(self.client, 80403, items_drop=pickups)
        after = Counter()
        for slot in self.inventory(self.client).values():
            after[slot['item_index']] += slot['item_count']
        self.assertFalse(drops - (after - before))
        self.assertEqual({x["item_index"]: x["item_count"] for x in result["get_items_drop"]}, drops)

    def test_all_collected_pickups_through_act_two_fit_the_first_tier(self):
        starting = len(self.inventory(self.client))
        for index in range(20001, 20015):
            self.collect_all(index)
            total = len(self.inventory(self.client))
            if index == 20002:
                # Shards and ore can share a stack. Each pickup must still
                # contribute one item and no more than one inventory slot.
                self.assertGreater(total, starting)
                self.assertLessEqual(total, starting + 6)
            self.assertLess(total, self.db.get_player("guest-A")["inven_index"], index)

    def test_old_active_roll_remains_collectible_after_update(self):
        req = dict(quest_index=20001, quest_level=1)
        with patch.dict(os.environ, IRE_SOLO="0"):
            original = self.send(self.client, 80407, **req)
        self.db._load()
        resumed = self.send(self.client, 80407, **req)
        self.assertEqual(resumed["monster_data"], original["monster_data"])
        self.assertEqual(resumed["item_data"], original["item_data"])
        result = self.send(self.client, 80403, items_drop=[dict(item_index=30000, item_count=8)])
        self.assertEqual(len(result["total_remain_items"]), 8)
        self.assert_rejected(self.client, 80403, 9997)

    def test_replay_matches_quest_guide_before_adding_objective_bonuses(self):
        # At level 4 Awakening (recommended 1) pays full value. The first
        # overlevel reduction applies on the next run, after reaching level 5.
        from player_db import _level_starts
        for earned, level, xp, gold, bonus_xp, bonus_gold in (
                (39, 4, 5, 41, 1, 3), (44, 5, 4, 38, 1, 2), (_level_starts()[62], 63, 1, 8, 0, 0)):
            with self.subTest(level=level):
                with self.db.packet():
                    self.db.get_player("guest-A")["character_exp"] = earned
                before = self.profile(self.client)
                self.assertEqual(before["character_level"], level)
                self.send(self.client, 80407, quest_index=20001, quest_level=1)
                result = self.send(self.client, 80403, quest=[True, True, False],
                                   add_reward_exp=100, add_reward_gold=25)
                self.assertEqual((result["reward_exp"], result["reward_gold"]), (xp, gold))
                self.assertEqual(result["remain_exp"], earned + xp + bonus_xp)
                self.assertEqual(result["remain_gold"], before["character_gold"] + gold + bonus_gold)
                self.db._load()
                self.assertEqual(self.profile(self.client)["character_exp"], result["remain_exp"])
