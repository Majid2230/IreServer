"""Exact per-stage odds, ranked dungeon equipment and same-ID pickups."""
import os
from collections import Counter
from unittest.mock import patch
from test_server import EncryptedBMNet


class StageAndCorridor(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO='1'))
        self.c = self.create()
        from QuestsHandlers import scavenging, quests_handler
        self.s = scavenging
        self.q = quests_handler
        self.items = self.q._items_index

    def test_weapon_roll_all_10000_outcomes_in_each_cycle(self):
        rates = [(500, 0, 0, 0), (0, 500, 25, 0), (0, 500, 50, 0),
                 (0, 500, 50, 0), (0, 500, 100, 0), (0, 1000, 200, 20)]
        for level, counts in enumerate(rates, 1):
            row = self.q.quests.get_exact(20001, level)
            totals = Counter()
            draws = iter(range(10000))
            def draw(n):
                self.assertEqual(n, 10000)
                return next(draws)
            with patch.object(self.s._patrol, 'randrange', draw):
                for _ in range(10000):
                    won = self.s.patrol_weapon(row, self.items)
                    if won is not None:
                        self.assertIn(won, row['drop_items'])
                        info = self.items.info(won)
                        self.assertEqual((info['category'], info['rarity']), ('Weapon', 'Normal'))
                        totals[int(info['grade'])] += 1
            self.assertEqual(totals, Counter(dict(zip((1, 6, 11, 16), counts))))

    def test_amber_is_independent_and_only_once(self):
        from QuestsHandlers.quests_bosscrack_handler import _itemdata_entry
        row = self.q.quests.get_exact(20001, 1)
        points = self.q.spawner_index.find_spawners_for_quest(20001, None)
        for weapon in (0, 9999):
            paid = 0
            for roll in range(100):
                actors = self.q._build_spawn_monsters_from_spawner_index(row)
                with patch.object(self.s._patrol, 'randrange', side_effect=[roll, weapon]):
                    self.s.campaign_materials(actors, points, row, self.items, _itemdata_entry)
                drops = [d for m in actors for d in m['drop_items']]
                amber = sum(d['item_index'] == 97200 for d in drops)
                self.assertEqual(amber, int(roll < 10))
                self.assertEqual(sum(d['item_type'] in range(7) for d in drops), int(weapon == 0))
                paid += amber
            self.assertEqual(paid, 10)

    def test_all_rooms_with_both_extras_forced(self):
        no_carriers = {20012,20016,20023,20028,20033,20038,20045,20052,20059,20032,20055,20057}
        for level, expected in enumerate((33, 30, 29, 29, 29, 29), 1):
            weapons = amber = 0
            for number in range(20001, 20063):
                row = self.q.quests.get_exact(number, level)
                actors = self.q._build_spawn_monsters_from_spawner_index(row)
                points = self.q.spawner_index.find_spawners_for_quest(number, None)
                eligible = self.s.ordinary_ids(points)
                with patch.object(self.s._patrol, 'randrange', return_value=0), \
                        patch.object(self.s, 'randrange', return_value=99):
                    self.q._campaign_loot(row, actors, points)
                dropped = [d for m in actors if m['uid'] in eligible for d in m['drop_items']]
                self.assertTrue(all(d['item_count'] == 1 for d in dropped))
                if number in no_carriers:
                    self.assertFalse(dropped, (level, number))
                    continue
                self.assertIn(len(dropped), range(2, 7))
                self.assertEqual(sum(d['item_index'] == 97200 for d in dropped), 1)
                amber += 1
                gear = [d['item_index'] for d in dropped if d['item_type'] in range(7)]
                allowed = [idx for idx in row['drop_items'] if self.items.info(idx)['category'] == 'Weapon'
                           and int(self.items.info(idx)['grade']) == (1 if level == 1 else 6)]
                self.assertEqual(len(gear), int(bool(allowed)), (level, number))
                self.assertTrue(set(gear) <= set(allowed))
                self.assertTrue(all(d['item_type'] in (301,302) or d['item_index'] in gear + [97200]
                                    for d in dropped))
                weapons += len(gear)
            self.assertEqual((amber, weapons), (50, expected))

    def test_merged_duplicate_weapon_awards_two_distinct_slots_once(self):
        req = dict(quest_index=20001, quest_level=1)
        with patch.object(self.s, 'randrange', return_value=0), \
                patch.object(self.s, 'choice', side_effect=lambda pool: pool[0]), \
                patch.object(self.s._patrol, 'randrange', return_value=0), \
                patch.object(self.s._patrol, 'choice', side_effect=lambda pool: pool[0]):
            start = self.send(self.c, 80407, **req)
        gear = [d['item_index'] for mob in start['monster_data'] for d in mob['drop_items']
                if d['item_type'] in range(7)]
        self.assertIn(gear, ([30000, 30000], [45000, 45000]))
        first = gear[0]
        self.db._load()
        with patch.object(self.s, 'campaign_materials', side_effect=AssertionError):
            self.assertEqual(self.send(self.c, 80407, **req), start)
        def count():
            return sum(s['item_index'] == first for s in self.inventory(self.c).values())
        before = count()
        self.assert_rejected(self.c, 80403, 306, items_drop=[dict(item_index=first, item_count=3)])
        report = [dict(item_index=first, item_count=2), dict(item_index=97200, item_count=1)]
        result = self.send(self.c, 80403, items_drop=report)
        self.assertCountEqual([(d['item_index'], d['item_count']) for d in result['get_items_drop']],
                              [(first, 1), (first, 1), (97200, 1)])
        self.assert_rejected(self.c, 80403, 9997, items_drop=report)
        self.db._load()
        self.assertEqual(count(), before + 2)

    def test_dungeon_rank_distribution_per_category_without_material_changes(self):
        from QuestsHandlers.quests_bosscrack_handler import _itemdata_entry as entry
        for boss in (215003, 215013, 215023):
            for level in (1, 5, 6, 11, 12, 20):
                row = self.q.quests.get_exact(boss, level)
                for kind in ('Weapon', 'Armor'):
                    options = [i for i in row['drop_items'] if self.items.info(i)['category'] == kind]
                    material = next(i for i in row['drop_items']
                                    if self.items.info(i)['category'] not in ('Weapon', 'Armor'))
                    rates = ((80,20,0,0) if level < 6 else
                             (55,35,10,0) if level < 12 else (0,65,30,5))
                    if boss == 215023 and kind == 'Armor' and level < 6:
                        rates = (100,0,0,0)
                    counts = Counter()
                    for roll in range(100):
                        slots = [entry(material), entry(options[0])]
                        with patch.object(self.s._dungeon, 'randrange', lambda total: roll % total):
                            self.s.rank_dungeon_equipment(row, [dict(drop_items=slots)], self.items, entry)
                        self.assertEqual(slots[0], entry(material))
                        self.assertIn(slots[1]['item_index'], options)
                        counts[int(self.items.info(slots[1]['item_index'])['grade'])] += 1
                    self.assertEqual(counts, Counter(dict(zip((1,6,11,16), rates))), (boss, level, kind))

    def test_dungeon_all_rooms_and_grades(self):
        from QuestsHandlers.otherquests_handler import _build_dungeon_info
        for index in (215000, 215010, 215020):
            for level in range(1, 21):
                meta = dict(index=index, quest_indices=list(range(index+1, index+4)))
                with patch.object(self.s._patrol, 'randrange', side_effect=AssertionError):
                    rooms = _build_dungeon_info(meta, level)
                self.assertEqual([len(room['boss_data']) for room in rooms], [0, 0, 1])
                for room in rooms:
                    for mob in room['monster_data']:
                        self.assertFalse(any(d['item_type'] in range(7) for d in mob['drop_items']))
                drops = rooms[-1]['boss_data'][0]['drop_items']
                ids = [d['item_index'] for d in drops]
                self.assertIn(len(ids), (1, 2, 3))
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(set(ids) <= set(self.q.quests.get_exact(index+3, level)['drop_items']))
