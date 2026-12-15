"""Exercise the final client and server numbers, independently of saved progress."""
from collections import Counter, defaultdict
from importlib.util import find_spec
from math import ceil
from statistics import median
import unittest

from replay import ROOT
from expansion import balance48, bosses, bridge_floors, gear, returns, rift_forge, rifts
from test_exp_balance import CHANNELS, rows, throughput
from test_exp_class_floor import contribution, int_product


class Schedule(unittest.TestCase):
    def test_late_opponents_only(self):
        changes = list(balance48.schedule())
        adjusted = dict(changes)
        self.assertEqual(len(changes), len(adjusted))
        self.assertEqual(Counter(k//1000 for k in adjusted),
                         {181: 61, 182: 14, 183: 20, 350: 65, 360: 65, 370: 65})
        self.assertTrue(all(0 < pct < 100 for _, pct in changes))
        self.assertTrue(set(rift_forge.BASE.values()).isdisjoint(adjusted))
        self.assertNotIn(179114, adjusted)
        self.assertNotIn(returns.SON, rift_forge.BASE.values())
        for band in range(3):
            for floor in range(1, 51):
                base = 350000 + band*10000 + floor*10
                self.assertNotIn(base+1, adjusted)  # repeated vanguard
                self.assertNotIn(base+2, adjusted)
                self.assertEqual(base+6 in adjusted, floor % 10 != 9)


# Prior tier, excluding earned rewards from the very encounter being tested.
# The Sounding Hammer comes from Torv. The physical Mythical hammer is only
# available after Morgan. A Legendary Rifthound sword is available in IV.
PREVIOUS = {4: (837179, 835523, 836023, 836523, 837023),
            5: (3120430, 935523, 936023, 936523, 937023, 3004230),
            6: (3026230, 3026350, 3126430, 3138830)}
RERUN = {4: PREVIOUS[5], 5: PREVIOUS[6][:-1], 6: (3139230, 3048030, 3132430)}


@unittest.skipUnless(find_spec('UnityPy'), 'Requires UnityPy for baked data')
class Endurance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import UnityPy
        path = ROOT/'patch/Android/251'
        rev = (path/'0/bundle_version.txt').read_text().strip()
        if int(rev) < 48:
            raise unittest.SkipTest('Build the Edition 48 catalog first')
        env = UnityPy.load(str(path/rev/'defaultdata.10birds'))
        objects = {o.peek_name(): o for o in env.objects if o.type.name == 'MonoBehaviour'}
        def index(table, key='Index'):
            return {r[key]: r for r in objects['SystemData_'+table].read_typetree()['data']}
        cls.mobs = index('Monster')
        cls.items = index('Item')
        cls.skills = index('PlayerSkill', 'Type')
        cls.csv = {int(v['Index']): v for v in rows('Monster')}
        cls.limits = {(int(r['Index']), int(r['QuestLevel'])): int(r['LimitTime']) for r in rows('Quest')}
        cls.affects = {r['Name']: r for r in rows('PlayerAffect')}
        cls.rooms = defaultdict(list)
        for card, actor, _ in rift_forge.curve():
            if card in rifts.ALL_CARDS:
                cls.rooms[card].append(actor)

    def test_server_client_hp_and_break_meters(self):
        for idx, _ in balance48.schedule():
            actor = self.mobs[idx]
            for k in CHANNELS + ('MaxHP', 'GroggyResist', 'Stability', 'DecStability'):
                value = actor[k] if k in actor else actor['Ability'][k]
                self.assertEqual(value, int(self.csv[idx][k]), (idx, k))
        for idx, old_hp, old_break, old_decay in (
                (181000, 1056550, 813450, 100), (bosses.CROWN, 1021020, 746460, 100),
                (bosses.VEIL, 830620, 607260, 310), (183532, 1770000, 795000, 200),
                (183592, 885000, 397500, 300), (183548, 2008600, 979400, 100),
                (183590, 1095050, 533950, 100)):
            actor = self.mobs[idx]
            self.assertAlmostEqual(actor['GroggyResist']/actor['MaxHP'], old_break/old_hp, places=5)
            recover = actor['Ability']['DecStability']*actor['MaxHP']
            self.assertAlmostEqual(recover/(old_hp*old_decay), 1, delta=.01)
        self.assertEqual(self.mobs[returns.SON]['GroggyResist'], 0)

    def test_groups_and_counter_paths(self):
        self.assertEqual(len(self.rooms), 28)
        self.assertEqual(sum(map(len, self.rooms.values())), 36)
        self.assertEqual(sum(self.mobs[i]['MaxHP'] for i in self.rooms[returns.MOT]), 4220964)
        self.assertEqual(sum(self.mobs[i]['MaxHP'] for i in self.rooms[returns.MORGAN]), 3681600)
        leader, *guards = (self.mobs[i] for i in self.rooms[returns.MORGAN])
        self.assertEqual(bosses.counters(leader)[0][0], 'DARKNESSELEMENTAL')
        for guard in guards:
            self.assertEqual(2*guard['MaxHP'], leader['MaxHP'])
            self.assertEqual(2*guard['GroggyResist'], leader['GroggyResist'])
            self.assertEqual(bosses.counters(guard)[0][0], 'FIREELEMENTAL')
        # All tested expansion routes must be in an active drop pool.
        active = {4: set(), 5: set(), 6: set()}
        for d, leader in rifts.ALL_CARDS.values():
            for member in returns.members(d, leader):
                for tier in gear.bonus_tiers(d, member):
                    active[d].update(i+14 for i in gear.bonus_gear(d, member, tier))
        for d, ids in RERUN.items():
            self.assertTrue({idx for idx in ids if idx >= 3000000} <= active[d] | active[d-1 if d>4 else 4])
        self.assertIn(3138830, active[5])
        self.assertNotIn(3138830, RERUN[5])

    def test_stress_loadout_fits_real_sockets(self):
        gear_ids = [3134830, *(3134990 + slot*40 for slot in range(5)), *range(3090260, 3090264)]
        self.assertEqual(sum(self.items[i]['MinShardSlot'] for i in gear_ids), 80)
        # Five weapon rolls plus three each on the ring and bracelet. The
        # fourth accessory slot is reserved for utility. Deathly pair adds 10.
        points = Counter({15: 10})
        for idx in gear_ids:
            for line in self.items[idx]['Lookup']['SkillPoints']:
                points[line['Type']] += line['Value']
        for key in (8, 10):
            points[key] += 42  # Attire.Adapt mirrors the ring's intrinsic line
        for key in (4, 8, 10, 17, 18, 4, 8, 10, 6, 17, 18):
            points[key] += 51
        slots = 0
        for key in (4, 8, 10, 17, 18, 6, 31, 15):
            line = self.items[3150100 + key]['Lookup']['SkillPoints'][0]
            self.assertEqual(line['Type'], key)
            slots += ceil((self.skills[key]['MaxValue'] - points[key])/line['Value'])
        self.assertEqual(slots, 66)
        spirit = self.skills[31]
        self.assertEqual(spirit['MaxValue'] * spirit['Ability']['SkillValues'][31], 10000)

    def direct_seconds(self, actors, ids, level, plus, maxed=False):
        """1 contact/s, native chains, no status, super combo, set or skill proc."""
        def seconds(idx):
            item = self.items[idx]
            a = item['Ability']
            chain = 'Sword_Vertical_Cut_0' if item['Type'] == 1 else 'Hammer_Attack01_'
            hits = [self.affects[chain + str(k)] for k in range(1, 4)]
            self.assertTrue(all(r['ElementRate'] == r['AttackRate'] for r in hits))
            rate = sum(int(r['AttackRate']) for r in hits)/30000
            crit = a['Ability']['CriticalRate'] + int_product(a['TcCriticalRate'], plus)
            # Ordinary +36% gear, Codex 4. Stress +100% gear, Codex 9, Aid
            # 11 and Spirit at +100%. Buffs enter after the skill cap.
            rate *= (2.78*2 if maxed else 1.51) * (1 + .3*(crit+(3000 if maxed else 1200))/10000)
            result = 0
            for k in actors:
                row = self.mobs[k]
                defense = [row['Ability'][key] for key in CHANNELS]
                result += row['MaxHP'] / (rate*contribution(item, defense, level, plus, maxed))
            return result
        return min(map(seconds, ids))

    def test_rift_timers_on_prior_tier_and_stress(self):
        middle = []
        for d, order in returns.ORDER.items():
            durations = []
            for slot, profile in enumerate(order):
                card = rifts.index(d, profile)
                actors = self.rooms[card]
                level = 90 + 10*(d-4) + round(slot*10/(len(order)-1))
                slow = self.direct_seconds(actors, PREVIOUS[d], level, 35+5*d)
                fast = self.direct_seconds(actors, RERUN[d], 120, 40+5*d, True)
                self.assertLess(slow, self.limits[card, 1] - 35, card)
                self.assertTrue(25 < fast < slow, (card, fast, slow))
                durations.append(fast)
            middle.append(median(durations))
        self.assertEqual(middle, sorted(middle))

    def test_statue_grades_and_bridge_finals(self):
        for slot in range(3):
            previous = None
            for grade in range(1, 16):
                row = self.mobs[bosses.world(slot, grade)[0]]
                hull = min(row['MaxHP']/throughput(110, row['Ability'][k]) for k in CHANNELS)
                if previous:
                    self.assertTrue(previous < hull < previous*1.13, (slot, grade))
                previous = hull
        for band in range(3):
            league = 6 + band
            for f in range(10, 51, 10):
                actors = [350000+band*10000+10*f+offset for offset in (1, 5, 6)]
                seconds = self.direct_seconds(actors, PREVIOUS[4+band],
                                              bridge_floors.recommended(league, f), 55+5*band)
                self.assertLess(seconds, self.limits[270000+f, league]*.70)
