"""Equipment bonuses and the Android bonus-item and inventory fields."""
from collections import Counter
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class Discovery(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.c = self.create()
        self.roll = self.enterContext(patch("QuestsHandlers.discovery.randrange", return_value=4999))
        self.count = self.enterContext(patch("QuestsHandlers.discovery.randint", return_value=3))
        self.pick = self.enterContext(patch("QuestsHandlers.discovery.choice", side_effect=lambda pool: pool[0]))

    def unlock(self, quest):
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"][f"{quest}:1"] = True

    def totals(self):
        result = Counter()
        for slot in self.inventory(self.c).values():
            result[slot["item_index"]] += slot["item_count"]
        return result

    def check_reload(self, before, result, pid, dungeon=False, **kwargs):
        slots = result["get_items_drop" if dungeon else "total_remain_items"]
        delta = Counter()
        for slot in slots:
            delta[slot["item_index"]] += slot["get_item_count"]
        self.assertEqual(len(slots), len({slot["inven_sn"] for slot in slots}))
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.totals(), before + delta)
        self.assert_rejected(self.c, pid, 9997, **kwargs)
        self.roll.assert_called_once_with(10000)
        self.count.assert_called_once_with(1, 3)
        self.assertEqual(self.pick.call_count, 3)
        return delta

    def test_skill_percentage_boundary_empty_pool_and_unit_counts(self):
        from QuestsHandlers.discovery import rewards
        loot = {"30000": 100, "30001": 0}
        self.assertEqual(rewards(0, loot), [])
        self.assertEqual(rewards(5000, {}), [])
        self.roll.assert_not_called()
        self.roll.return_value = 1700
        self.assertEqual(rewards(1700, loot), [])
        self.roll.return_value = 1699
        for n in (1, 2, 3):
            self.count.return_value = n
            won = rewards(1700, loot)
            self.assertEqual([(item["item_index"], item["item_count"]) for item in won], [(30000, 1)] * n)
        self.assertEqual(loot, {"30000": 100, "30001": 0})

    def test_campaign_paid_once_in_bonus_list_even_when_all_pickups_collected(self):
        request = dict(quest_index=20001, quest_level=1)
        before = self.totals()
        with patch("QuestsHandlers.scavenging._patrol.randrange", side_effect=lambda n: n-1), \
                patch("QuestsHandlers.scavenging.randrange", return_value=0):
            battle = self.send(self.c, 80407, **request)
        loot = [it for obj in battle["item_data"] + battle["monster_data"] for it in obj["drop_items"]]
        self.assertEqual([it["item_index"] for it in loot].count(96500), 3)
        self.assertEqual(len(loot), 8)
        self.assertEqual(sum(it["item_type"] in (301,302) for it in loot), 4)
        self.assert_rejected(self.c, 80403, 306, items_drop=loot + [loot[0]], add_reward_item=100)
        self.roll.assert_not_called()
        self.db._load()
        self.assertEqual(self.send(self.c, 80407, **request), battle)
        result = self.send(self.c, 80403, items_drop=loot, add_reward_item=100)
        delta = self.check_reload(before, result, 80403)
        paid = Counter()
        for item in result["get_items_drop"]:
            paid[item["item_index"]] += item["item_count"]
        self.assertEqual(paid, Counter(it["item_index"] for it in loot))
        bonus = result["get_quest_Items"][-3:]
        self.assertEqual(len(bonus), 3)
        idx = bonus[0]["item_index"]
        self.assertIn(idx, [item["item_index"] for item in loot])
        self.assertGreaterEqual(delta[idx], 4)

    def test_world_boss_swapped_android_field_and_rift_use_their_own_rolls(self):
        # A separate material is paid on timed World Boss clears, even
        # when Discovery is rolled. Exercise both paths on every weekday.
        for boss, timed in ((True, False), (True, True), (False, False)):
            with self.subTest(boss=boss, timed=timed), patch(
                    "QuestsHandlers.quests_bosscrack_handler.bonus_left",
                    return_value=3600 if timed else 0):
                for mock in (self.count, self.roll, self.pick):
                    mock.reset_mock()
                self.unlock(20014 if boss else 20001)
                before = self.totals()
                if boss:
                    battle = self.send(self.c, 82704, boss_index=176000, boss_grade=1)
                    pid = 82710
                    result = self.send(self.c, pid, add_reward_exp=100)
                else:
                    self.send(self.c, 82005, crack_index=175000, is_gem=True)
                    battle = self.send(self.c, 82009, crack_index=175000, crack_level=1)
                    pid = 82015
                    result = self.send(self.c, pid, add_reward_item=100)
                self.assertEqual(result["get_exp"], 0)
                self.assertEqual(result["get_items_drop"], [])
                from QuestsHandlers.encounters import loot_budget
                pool = loot_budget(battle["boss_data"])
                items = result["get_quest_Items"]
                self.assertEqual(len(items), 3 + timed + int(not boss))
                if not boss:
                    self.assertEqual((items[3]["item_index"],items[3]["item_count"]),(96200,3))
                    self.assertNotIn("96200",pool)
                self.assertTrue(all(str(it["item_index"]) in pool for it in items[:3]))
                if timed:
                    from expansion.honing import TIMED
                    self.assertIn(items[3]["item_index"], TIMED[176000])
                    self.assertEqual(items[3]["item_count"], 1)
                wounds = sum(boss and 98760 <= it["item_index"] <= 98763 for it in items[:3])
                self.assertEqual(sum(self.check_reload(before, result, pid).values()),
                                 3 + wounds + timed + 3*int(not boss))

    def test_expansion_reports_one_merged_delta_and_no_unearned_atone(self):
        self.unlock(20051)
        before = self.totals()
        start = self.send(self.c, 82812, dungeon_index=215000, dungeon_lev=1, buy_type="Gem")
        saved = start["dungeonData"][2]["boss_data"][0]["drop_items"]
        clear = dict(dungeon_index=215000, dungeon_level=1)
        self.assert_rejected(self.c, 82814, 9999, **clear, add_reward_bone=101)
        result = self.send(self.c, 82814, **clear, add_reward_item=100, add_reward_bone=100)
        self.assertEqual(result["get_bone"], 0)
        delta = self.check_reload(before, result, 82814, dungeon=True, **clear)
        for drop in saved:
            delta[drop["item_index"]] -= drop["item_count"]
        self.assertEqual(sum(delta.values()), 3)
        self.assertTrue(all(n >= 0 for n in delta.values()))

    def test_despair_flat_points_and_hunt_with_no_base_experience(self):
        self.unlock(20032)
        self.unlock(20025)
        self.send(self.c, 83101)
        self.send(self.c, 83103, despair_index=270001, despair_lev=1)
        result = self.send(self.c, 83105, despair_index=270001, despair_level=1, clear_rank=2,
                           add_reward_exp=100, add_reward_gold=5)
        self.assertEqual((result["get_exp"], result["get_gold"]), (64, 4))
        sn = self.send(self.c, 80551)["salvation_data"][0]["character_sn"]
        self.send(self.c, 80555, quest_index=29707, quest_level=1, target_character_sn=sn, use_bone=5)
        won = self.send(self.c, 80559, add_reward_exp=100)
        self.assertEqual((won["get_exp"], won["remain_exp"], won["get_fame"]), (0, result["remain_exp"], 1))
