"""Endgame Rift checks on the actual Unity tables and offline database."""
from collections import Counter
from statistics import median
import unittest

from expansion import balance86, returns, rifts, rift_pressure
import test_balance48 as reference
from test_exp_class_floor import contribution


class LateRifts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = reference.Endurance()
        cls.data.setUpClass()
        if cls.data.revision < 86:
            raise unittest.SkipTest('Bake the late Rift catalog first')

    def test_defenses_and_breaks(self):
        data = self.data
        cards = set()
        physical = 0
        expected = {4: (0,2,1,1,3,0,1,2,1,3,2),
                    5: (0,2,1,2,0,2,2,1,0,3,2,1,2,2),
                    6: (3,1,2,0,3,2,3,3,1,3,0)}
        weak = {d:[] for d in expected}
        for idx, defenses in balance86.DEFENSE.items():
            card, depth = next((c,d) for c,i,d in rift_pressure.schedule() if i==idx)
            cards.add(card)
            row, mob = data.csv[idx], data.mobs[idx]
            self.assertIn(idx, data.rooms[card])
            keys = rift_pressure.DEFENCES + balance86.STATUS
            for name in keys+('MaxHP','GroggyResist','Stability','DecStability',
                               'PoisonAffect','ExplosionAffect'):
                value = mob[name] if name in mob else mob['Ability'][name]
                self.assertEqual(value, row[name] if name.endswith("Affect") else int(row[name]), (idx,name))
            self.assertEqual(tuple(int(row[key]) for key in keys[:5]), defenses)
            self.assertLessEqual(sorted(defenses)[1], 35500)
            self.assertGreater(max(defenses), min(defenses))
            physical += defenses[0] <= sorted(defenses)[1]
            thresholds = [int(row[k]) for k in balance86.STATUS]
            weak[depth].append(thresholds.index(min(thresholds)))
            self.assertLess(min(thresholds), sorted(thresholds)[1])
            for key in ('MaxHP', 'GroggyResist', 'Stability', 'DecStability'):
                # Pale is a summoned add without a separate part-break reward.
                if idx == returns.SON and key == 'GroggyResist':
                    self.assertEqual(int(row[key]), 0)
                else:
                    self.assertGreater(int(row[key]), 0, (idx,key))
        self.assertEqual({d:tuple(v) for d,v in weak.items()}, expected)
        self.assertEqual(len(cards),28)
        self.assertEqual(Counter(d for _,_,d in rift_pressure.schedule()), {4:11,5:14,6:11})
        self.assertEqual(physical,18)
        for card in cards:
            group = data.rooms[card]
            if len(group)>1:
                for i in group:
                    defenses = balance86.DEFENSE[i]
                    self.assertLessEqual(defenses[0], sorted(defenses)[1], card)

    def test_matching_weapon_upgrades(self):
        pairs = ((3132030,3132430),(3132830,3133230),(3133630,3134030),
                 (3138830,3139230),(3134430,3134830),(3134470,3134870),
                 (3134510,3134910),(3134550,3134950))
        for idx in balance86.DEFENSE:
            defenses = [int(self.data.csv[idx][k]) for k in rift_pressure.DEFENCES]
            for m,c in pairs:
                for capped in (False,True):
                    myth = contribution(self.data.items[m], defenses, 120, 65, capped)
                    chaos = contribution(self.data.items[c], defenses, 120, 70, capped)
                    self.assertGreater(chaos, myth * 1.09, (idx,m,c,capped))

    def test_time_for_movement_and_transitions(self):
        data = self.data
        medians = []
        for depth, order in returns.ORDER.items():
            times = []
            for slot, profile in enumerate(order):
                card = rifts.index(depth,profile)
                level = 90+10*(depth-4)+round(slot*10/(len(order)-1))
                slow = 1.2*data.direct_seconds(data.rooms[card],reference.PREVIOUS[depth],level,35+5*depth)
                self.assertLessEqual(slow+50, data.limits[card,1], card)
                times.append(slow)
            medians.append(median(times))
        self.assertLess(medians[0],medians[1])
        self.assertLess(medians[1],medians[2])
