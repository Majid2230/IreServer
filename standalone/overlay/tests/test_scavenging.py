"""The campaign preview belongs to named bosses. Merchant ore stacks independently."""
from collections import Counter
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class Merchants(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO='1'))
        self.client = self.create()

    def test_each_ore_band_and_invalid_values(self):
        from QuestsHandlers.scavenging import ore
        from QuestsHandlers.quests_handler import _items_index
        for level in range(1, 7):
            info = _items_index.info(ore(level))
            self.assertEqual((info['type'], int(info['grade'])), ('Material', level * 5))
        for invalid in (0, 7):
            with self.assertRaises(ValueError):
                ore(invalid)

    def test_campaign_rank_rates_and_all_listed_items_for_every_normal_stage(self):
        from QuestsHandlers.quests_handler import quests, _items_index
        from QuestsHandlers import scavenging

        targets = [(60, 10, 0, 0), (50, 20, 5, 0), (40, 25, 15, 0),
                   (30, 30, 15, 5), (0, 40, 30, 10), (0, 35, 30, 15)]
        missing = Counter()
        for level, rates in enumerate(targets, 1):
            for index in range(20001, 20063):
                row = quests.get_exact(index, level)
                offers = set(row["drop_items"])
                groups = scavenging.campaign_pools(level, row["drop_items"], _items_index)
                self.assertEqual(sum(weight for weight, _ in groups), 100)
                flat = [i for weight, pool in groups for i in pool if weight > 0]
                self.assertCountEqual(flat, offers)
                def rank(i):
                    info = _items_index.info(i)
                    if info["category"] in ("Weapon", "Armor"):
                        return (int(info["grade"]) - 1) // 5
                    return 4
                high = max(rank(i) for i in offers if rank(i) != 4)
                expected = Counter()
                for slot, weight in enumerate(rates):
                    if slot > high and weight:
                        missing[level] += 1
                    expected[min(slot, high)] += weight
                expected[4] = 100 - sum(rates)
                actual = Counter()
                for weight, pool in groups:
                    choices = {rank(i) for i in pool} or {4}
                    self.assertEqual(len(choices), 1)
                    actual[choices.pop()] += weight
                self.assertEqual(actual, expected, (index, level))
        self.assertEqual(missing, {2: 4, 3: 2, 4: 6})

    def test_all_percentile_boundaries_and_non_equipment_fallback(self):
        from QuestsHandlers.quests_handler import quests, _items_index
        from QuestsHandlers import scavenging

        for cycle, rates in enumerate(((60,10,0,0), (50,20,5,0), (40,25,15,0),
                                       (30,30,15,5), (0,40,30,10), (0,35,30,15)), 1):
            offers = quests.get_exact(20001, cycle)["drop_items"]
            with patch.object(scavenging, "randrange", side_effect=range(100)):
                picks = [scavenging.campaign_drop(cycle, offers, _items_index) for _ in range(100)]
            expected = [n for n, count in enumerate(rates) for _ in range(count)]
            actual = [(int(_items_index.info(i)["grade"]) - 1) // 5 for i in picks[:sum(rates)]]
            self.assertEqual(actual, expected)
            if cycle == 6:
                self.assertTrue(set(picks[80:]) <= {96200, 98762, 97201})
            else:
                self.assertTrue(all(i is None for i in picks[sum(rates):]))

    def test_both_offerings_and_equipment_can_land_on_either_boss(self):
        from QuestsHandlers.quests_handler import _campaign_loot, quests
        row = dict(quests.get_exact(20001, 1), drop_items=[30000, 97510, 96200, 35000],
                   first_clear_reward=135000)
        points = [dict(type="Item", guid=str(i)) for i in range(3)]
        points += [dict(type="Monster", guid=k, name="[Boss] Hellhound") for k in ("A","B")]
        for idx in row["drop_items"]:
            for k in range(2):
                actors = [dict(uid=uid, drop_items=[]) for uid in ("A","B","C")]
                roll = 0 if idx in (30000, 35000) else 99
                with patch("QuestsHandlers.scavenging.randrange", return_value=roll), \
                        patch("QuestsHandlers.scavenging.choice", side_effect=lambda pool: pool[pool.index(idx)]), \
                        patch("QuestsHandlers.quests_handler.random.choice", return_value=actors[k]):
                    boxes, roll_id = _campaign_loot(row, actors, points)
                self.assertEqual(roll_id, idx)
                self.assertEqual([b['drop_items'][0]['item_index'] for b in boxes], [96500] * 3)
                self.assertEqual(actors[k]["drop_items"][0]["item_index"], idx)
                self.assertEqual(actors[1-k]["drop_items"], [])
                self.assertEqual(actors[2]["drop_items"], [])

    def test_one_draw_on_entry_and_only_opened_chests_can_be_collected(self):
        req = dict(quest_index=20001, quest_level=1)
        self.db.add_item("guest-A", 96500, 998)
        with patch("QuestsHandlers.scavenging._patrol.randrange", side_effect=lambda n: n-1), \
                patch("QuestsHandlers.scavenging.randrange", return_value=99):
            start = self.send(self.client, 80407, **req)
        materials = [d for m in start["monster_data"] for d in m["drop_items"]]
        self.assertEqual(len(materials), 4)
        self.assertTrue(all(d["item_index"] in (97002,97102) for d in materials))
        self.db._load()
        with patch("QuestsHandlers.quests_handler._campaign_loot", side_effect=AssertionError):
            self.assertEqual(start, self.send(self.client, 80407, **req))
        self.assertEqual([b['drop_items'][0]['item_index'] for b in start['item_data']], [96500]*3)
        self.assert_rejected(self.client, 80403, 306, items_drop=[dict(item_index=96500, item_count=4)])
        req = dict(items_drop=[dict(item_index=96500, item_count=2)])
        result = self.send(self.client, 80403, **req)
        self.assertEqual([(x['item_index'], x['item_count']) for x in result['get_items_drop']], [(96500, 2)])
        self.assertEqual(sorted(i['item_count'] for i in result['total_remain_items']), [1, 999])
        self.assert_rejected(self.client, 80403, 9997, **req)
