"""Verify the published promotion schedule and the scaled forge experience separately."""
import json
from collections import Counter
from replay import ROOT
from test_exp_plus import catalog, unity_rows
from test_server import EncryptedBMNet


class Forge90(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rows = catalog()
        cls.recipes = {r['Index']: r for r in json.loads((ROOT / 'DB_Data/SystemData_Recipe.json').read_bytes())}

    def test_all_promotions_match_the_display_and_their_rarity(self):
        # C, B, A, S costs for Amber, boss parts, then the Wound count.
        prices = {
            'Normal': ((1, 2, 3, 2), (1, 2, 3, 5), 1),
            'OtherWorldly': ((1, 3, 6, 3), (1, 3, 6, 9), 1),
            'Hero': ((2, 6, 12, 6), (2, 4, 8, 12), 2),
            'Legendary': ((3, 9, 18, 9), (2, 5, 9, 14), 3),
            'Mythical': ((4, 12, 24, 12), (2, 6, 11, 16), 4),
            'Chaos': ((5, 15, 30, 15), (3, 9, 18, 27), 5),
        }
        client = {r['Index']: r for r in unity_rows('inventorydata.10birds', 'Recipe')}
        checked = Counter()
        for idx, row in self.rows.items():
            category = row['Category']
            key, grade = int(row['ComposeIndex']), int(row['Grade'])
            if not key or category not in ('Weapon','Armor','Accessory','Shard'):
                continue
            recipe = self.recipes[key]
            parts = recipe['Materials']
            self.assertEqual(parts, client[key]['Materials'], idx)
            self.assertEqual(recipe['Price'], client[key]['Price'], idx)
            self.assertEqual(recipe['ResultIndex'], client[key]['ResultIndex'], idx)
            self.assertLessEqual(int(row['Compose']) + len(parts), 4, idx)
            if grade not in (10,15,20,25) or int(row['Compose']) == 4:
                continue
            step = grade // 5 - 2
            amber, boss, wounds = prices[row['Rarity']]
            if category == 'Shard':
                self.assertEqual(parts, [dict(Index=97200+step,Value=(1,3,6,9)[step])], idx)
            elif category == 'Accessory':
                self.assertEqual(parts, [dict(Index=97200+step,Value=amber[step])], idx)
            else:
                self.assertEqual(len(parts), 2, idx)
                self.assertEqual(parts[1], dict(Index=98760+step, Value=wounds), idx)
                self.assertEqual(parts[0]['Value'], (amber if parts[0]['Index']==97200+step else boss)[step], idx)
                checked[grade] += 1
        self.assertEqual(checked, {10:262, 15:316, 20:1131, 25:1131})

    def test_forge_steps_and_special_cases(self):
        # Compare five reinforcement steps with the fresh item of the same rank.
        inspected = Counter()
        for start in self.rows.values():
            if (start['Category'] not in ('Armor','Weapon') or start['Group'].startswith('MemoryOf')
                    or int(start['Grade']) not in (11,16,21,26)):
                continue
            row, base = start, int(start['TranscendenceEXP'])
            for step, pct in enumerate((100,105,110,117,125)):
                self.assertEqual(int(row['TranscendenceEXP']), (base*pct+50)//100, row['Index'])
                self.assertEqual(row['TranscendenceGold'], start['TranscendenceGold'], row['Index'])
                inspected[step] += 1
                if step < 4:
                    row = self.rows[int(row['UpgradeIndex'])]
        self.assertEqual(min(inspected.values()), inspected[0])
        self.assertGreater(inspected[0], 3600)

    def test_ophir_sword_exact_debit_underpayment_and_reconnect(self):
        c = self.create()
        self.db.set_currency('guest-A', gold=100000000)
        for grade, part_cost, catalyst in ((20,18,98762),(25,27,98763)):
            idx = 3048000+grade
            main, donor = [self.db.add_item('guest-A', idx) for _ in range(2)]
            parts = self.db.add_item('guest-A', 3160020, part_cost)
            wound = self.db.add_item('guest-A', catalyst, 5)
            args = dict(compose_main=main, compose_sub=[donor])
            for a,b in ((part_cost-1,5),(part_cost,4)):
                self.assert_rejected(c,82325,839,**args,compose_material=[
                    dict(parts,item_count=a),dict(wound,item_count=b)])
            result = self.send(c,82325,**args,compose_material=[parts,wound])['compose_result']
            self.assertEqual((result['item_index'],result['inven_sn']),(idx+1,main['inven_sn']))
            self.db._load()
            bag = self.inventory(c)
            self.assertEqual(bag[main['inven_sn']]['item_index'], idx+1)
            for paid in (parts,wound,donor):
                self.assertNotIn(paid['inven_sn'],bag)

    def test_max_exp_with_partial_carry_and_no_double_bonus(self):
        from WorldUtilities.item_handler import _transcendence_entry
        c = self.create()
        self.db.set_currency('guest-A',gold=100000000)
        for category in ('Weapon','Armor'):
            idx = next(i for i,r in self.rows.items() if r['Rarity']=='Chaos'
                       and r['Category']==category and r['Grade']=='30')
            target, feed = [self.db.add_item('guest-A',idx) for _ in range(2)]
            with self.db.packet():
                src = next(r for r in self.db.get_player('guest-A')['inventory'] if r['inven_sn']==feed['inven_sn'])
                src.update(transcendence_level=1,transcendence_exp=1234)
            result = self.send(c,80249,item_main=target,item_material=[feed])['item_result']
            credited = _transcendence_entry(7,result['transcendence_level'])['SumExp'] + result['transcendence_exp']
            self.assertEqual(credited, 2457600 + (15360+1234)*9//10)
            self.assert_rejected(c,80249,306,item_main=target,item_material=[feed])
