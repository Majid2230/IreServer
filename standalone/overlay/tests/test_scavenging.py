"""Only a fresh, solo campaign chest can substitute an ordinary equipment roll."""
from collections import Counter
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class Merchants(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO='1'))
        self.client = self.create()

    def test_all_rolls_and_cycles(self):
        from QuestsHandlers import scavenging
        from QuestsHandlers.quests_handler import _items_index, _campaign_loot, quests
        for level in range(1, 7):
            ore, weapon, armour = scavenging.resources(level)
            row = quests.get_exact(20001, level)
            row = dict(row, drop_items=[30000])
            for i, kind in zip((ore, weapon, armour), ('Material', 'WeaponUpgrade', 'ArmorUpgrade')):
                info = _items_index.info(i)
                self.assertEqual((info['type'], int(info['grade'])), (kind, level * 5))
            points = [dict(type="Item", guid=str(i)) for i in range(100)]
            with patch.object(scavenging._rng, 'randrange', side_effect=range(100)):
                boxes = _campaign_loot(row, [], points)
            self.assertEqual(len(boxes), 100)
            self.assertEqual(Counter(b["drop_items"][0]["item_index"] for b in boxes),
                             {30000: 5, ore: 25, weapon: 35, armour: 35})

    def test_enemy_and_progression_materials_unchanged(self):
        from QuestsHandlers import scavenging
        from QuestsHandlers.quests_handler import _campaign_loot, quests
        row = dict(quests.get_exact(20001, 1), drop_items=[30000, 97510, 96200, 35000],
                   first_clear_reward=135000)
        points = [dict(type="Item", guid=str(i)) for i in range(3)]
        actors = [dict(uid="4", drop_items=[])]
        with patch("QuestsHandlers.quests_handler.random.shuffle"), \
                patch.object(scavenging._rng, "randrange", return_value=30) as roll:
            boxes = _campaign_loot(row, actors, points)
            roll.assert_called_once_with(100)
        self.assertEqual([b['drop_items'][0]['item_index'] for b in boxes + actors],
                         [97002, 97510, 96200, 35000])

    def test_roll_once_collect_only_opened_and_stack(self):
        from QuestsHandlers import scavenging
        req = dict(quest_index=20001, quest_level=1)
        self.db.add_item("guest-A", 96500, 998)
        with patch.object(scavenging._rng, "randrange", side_effect=[5, 29, 65]) as roll:
            start = self.send(self.client, 80407, **req)
            self.db._load()
            self.assertEqual(start, self.send(self.client, 80407, **req))
            self.assertEqual(roll.call_count, 3)
        self.assertEqual([b['drop_items'][0]['item_index'] for b in start['item_data']],
                         [96500, 96500, 97102])
        self.assert_rejected(self.client, 80403, 306, items_drop=[dict(item_index=96500, item_count=3)])
        req = dict(items_drop=[dict(item_index=96500, item_count=2)])
        result = self.send(self.client, 80403, **req)
        self.assertEqual([(x['item_index'], x['item_count']) for x in result['get_items_drop']], [(96500, 2)])
        self.assertEqual(sorted(i['item_count'] for i in result['total_remain_items']), [1, 999])
        self.assert_rejected(self.client, 80403, 9997, **req)
