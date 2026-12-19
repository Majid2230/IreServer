"""Ordinary boss pickups share one saved roll, separate from parts and bonuses."""
from collections import Counter
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class BossPickupCounts(EncryptedBMNet):
    def test_every_percentile_and_exact_probability(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses

        for boosted, odds in ((True, (40, 45, 15)), (False, (60, 30, 10))):
            with patch.object(bosses.random, "randrange", side_effect=range(100)) as draw:
                counts = [bosses._boss_pickup_count(world_or_rift=boosted) for _ in range(100)]
            one, two, three = odds
            self.assertEqual(counts, [3] * three + [2] * two + [1] * one)
            self.assertEqual(draw.call_count, 100)
            self.assertTrue(all(call.args == (100,) for call in draw.call_args_list))

    def check_room(self, quest, index, level):
        from QuestsHandlers import quests_bosscrack_handler as bosses
        from QuestsHandlers.encounters import loot_budget, valid_pickups
        from expansion import gear, returns

        parts = None
        for expected in (1, 2, 3):
            with self.subTest(index=index, level=level, expected=expected):
                with patch.object(bosses, "_boss_pickup_count", return_value=expected) as draw:
                    actors = bosses._build_boss_spawn_data(quest, index, level)
                    draw.assert_called_once_with(world_or_rift=True)
                drops = [item for actor in actors for item in actor["drop_items"]]
                self.assertEqual(len(drops), expected)
                self.assertTrue(all(i["item_count"] == 1 and i["item_index"] in quest["drop_items"]
                                    for i in drops))
                if index in (176050, 176060, 176070):
                    first = next(i for i in quest["drop_items"] if 3100000 <= i < 3100300)
                    self.assertEqual(drops[0]["item_index"], first)
                if index == returns.KERR:
                    self.assertEqual([i["item_index"] for i in drops], [gear.SEAL] * expected)
                current = [actor[f"parts{n}_item"] for actor in actors for n in (1, 2, 3)]
                if parts is None:
                    parts = current
                self.assertEqual(current, parts)
                collected = drops + [p for p in parts if p["item_index"]]
                allowed = loot_budget(actors)
                self.assertTrue(valid_pickups(allowed, collected))
                self.assertFalse(valid_pickups(allowed, collected + [drops[0]]))

    def test_all_world_boss_grades_and_bonus_days(self):
        from QuestsHandlers.quests_bosscrack_handler import worldboss
        from QuestsHandlers.quests_handler import quests

        self.assertTrue(worldboss.by_grade)
        for (index, level), rule in worldboss.by_grade.items():
            quest = quests.get_exact(index, level)
            self.check_room(quest, index, level)
            if rule["bonus_drop_items"]:
                timed = dict(quest, drop_items=rule["bonus_drop_items"])
                self.check_room(timed, index, level)

    def test_all_openable_rifts_including_multi_actor_rooms(self):
        from QuestsHandlers.quests_bosscrack_handler import cracks, timespace_quests

        self.assertTrue(cracks.by_index)
        for index in cracks.by_index:
            self.check_room(timespace_quests.get(index, 1), index, 1)

    def test_only_dungeon_boss_gets_equipment_roll_across_three_rooms(self):
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        from QuestsHandlers import quests_bosscrack_handler as bosses
        from QuestsHandlers.otherquests_handler import _build_dungeon_info

        for group in (215000, 215010, 215020):
            meta = dict(index=group, quest_indices=[group + n for n in (1, 2, 3)])
            for count in (1, 2, 3):
                with patch.object(bosses, "_boss_pickup_count", return_value=count) as draw:
                    rooms = _build_dungeon_info(meta, 1)
                    draw.assert_called_once_with(world_or_rift=False)
                self.assertEqual(len(rooms), 3)
                actor, = rooms[-1]["boss_data"]
                self.assertEqual(len(actor["drop_items"]), count)
                for room in rooms:
                    for spawn in room["monster_data"]:
                        self.assertLessEqual(len(spawn["drop_items"]), 1)
                        for drop in spawn["drop_items"]:
                            self.assertIn(drop["item_index"], (97002,97102,97200))
                    for spawn in room["item_data"]:
                        self.assertEqual(len(spawn["drop_items"]), 1)

    def test_one_pickup_keeps_weapon_odds_without_a_second_draw(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses
        from expansion import gear

        # Mixed weapon + armor profile. The roll that selects weapon or armor
        # is independent of the count, and a missed weapon cannot reappear.
        quest = bosses.timespace_quests.get(175303, 1)
        if not quest:
            self.skipTest("Generate the expansion catalogs first")
        types = Counter()
        for roll in range(100):
            with patch.object(bosses.random, "randrange", side_effect=[roll, 99, 99, 99]):
                actor, = bosses._build_boss_spawn_data(quest, 175303, 1)
            drop, = actor["drop_items"]
            self.assertIn(drop["item_index"], gear.main_gear(4, 3))
            types[drop["item_type"] in range(7)] += 1
        self.assertEqual(types, {True: 30, False: 70})

    def test_saved_single_drop_cannot_be_rerolled_or_overclaimed(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses

        client = self.create()
        req = dict(boss_index=176000, boss_grade=1)
        with patch.object(bosses, "_boss_pickup_count", return_value=1) as draw:
            start = self.send(client, 82704, **req)
            draw.assert_called_once_with(world_or_rift=True)
        self.db._load()
        with patch.object(bosses, "_boss_pickup_count", return_value=3) as draw:
            self.assertEqual(self.send(client, 82704, **req), start)
            draw.assert_not_called()
        actor, = start["boss_data"]
        drop, = actor["drop_items"]
        collected = [drop] + [actor[f"parts{n}_item"] for n in (1, 2, 3)]
        self.assert_rejected(client, 82710, 306, items_drop=collected + [drop])
        result = self.send(client, 82710, items_drop=collected)
        self.assertEqual(result["get_items_drop"], collected)
