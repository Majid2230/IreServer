"""Check every bound campaign spawn against its predecessor and native moves."""
import csv
from collections import defaultdict
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('DefensePower','FireResist','WindResist','ElectronicResist','DarknessResist')


def table(name):
    with (ROOT/'DB_Data'/f'SystemData_{name}.csv').open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def strength(m):
    return int(m['AttackPower']) + int(m['ElementPower'])


def durability(m, key, level):
    d = float(m[key])
    blocked = d * (1.15-.001*level) / ((125-.25*level)*level+400-level+d)
    return int(m['MaxHP']) / (1 - max(.1, min(.95, blocked)))


class LastRift(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monsters = {int(r['Index']): r for r in table('Monster')}
        if 184053 not in cls.monsters:
            raise unittest.SkipTest('Requires baked NG+5 campaign')
        cls.actions = defaultdict(dict)
        for r in table('MonsterAction'):
            cls.actions[r['Key']][r['Name']] = r
        cls.effects = {r['Name']: r for r in table('MonsterAffect')}

    def test_roster_and_resistances(self):
        from QuestsHandlers.quests_handler import _build_spawn_monsters_from_spawner_index as build, quests
        from expansion import world_rules
        slots, stages = set(), set()
        for stage in range(20001, 20064):
            def roster(cycle):
                return {r['uid']:self.monsters[r['index']] for r in build(quests.get_exact(stage,cycle))}
            previous, current = roster(5), roster(6)
            self.assertEqual(current.keys(),previous.keys())
            bosses = [m for m in current.values() if not m['Resource'].startswith('Normal/')]
            if stage in world_rules.SEALS:
                hp, force = 1.12, 1.05
            elif len(bosses)>1 or stage in (20058,20060):
                hp, force = 1.16, 1.08
            else:
                hp, force = 1.25, 1.12
            for uid,m in current.items():
                slot = int(m['Index'])
                if not m['Resource'].startswith(('EliteBoss/','GuildRaid/')):
                    continue
                if slot==179114:
                    self.assertEqual((stage, m['MaxHP']),(20063,'99999999'))
                    continue
                with self.subTest(stage=stage,slot=slot):
                    self.assertEqual((slot-184000)//10,stage-20000)
                    slots.add(slot)
                    stages.add(stage)
                    old = previous[uid]
                    self.assertGreaterEqual(int(m['MaxHP']),round(hp*int(old['MaxHP'])))
                    self.assertGreaterEqual(strength(m),round(force*strength(old)))
                    low = min(float(m[k]) for k in FIELDS)
                    weak = [k for k in FIELDS if float(m[k])==low]
                    for key in FIELDS:
                        counter = key!='DefensePower' and weak==[key]
                        for lv in (75,100,120):
                            self.assertGreaterEqual(durability(m,key,lv)/durability(old,key,lv),
                                                    .7999 if counter else 1.0999, (key,lv))
        self.assertEqual((len(slots),len(stages)), (46,40))
        extras = {i for i,m in self.monsters.items() if 184012<=i<=184624 and
                  m['Resource'].startswith(('EliteBoss/','GuildRaid/'))} - slots
        self.assertEqual(extras,{184583,184603})
        self.assertEqual([int(self.monsters[i]['MaxHP']) for i in sorted(extras)],[98000,224000])

    def test_fight_totals_and_bars(self):
        for ident, old, other, combined in ((184193,43988,184192,231768),
                                             (184323,48982,184322,309185),
                                             (184552,57817,184553,386048)):
            m = self.monsters[ident]
            hp = int(m['MaxHP'])
            self.assertEqual(hp + int(self.monsters[other]['MaxHP']),combined)
            self.assertAlmostEqual(int(m['GroggyResist'])/hp,.54,delta=.00003)
            self.assertAlmostEqual(int(m['DecStability'])*hp/(100*old),1,delta=.015)
        for ident,key in ((184193,'ElectronicResist'),(184323,'DefensePower'),
                          (184552,'DefensePower'),(184062,'WindResist')):
            m = self.monsters[ident]
            self.assertLess(float(m[key]),min(float(m[k]) for k in FIELDS if k!=key))

    def test_action_links_and_peaks(self):
        # Campaign-specific controller keys must never bind to paid fights.
        paired = 0
        for slot,m in self.monsters.items():
            key = m['Name']
            if not key.startswith('Campaign'):
                continue
            self.assertEqual(key,'Campaign'+str(slot))
            self.assertTrue(184012<=slot<=184624 and slot%10>=2)
            self.assertTrue(m['Resource'].startswith(('EliteBoss/','GuildRaid/')))
            group = m['Group']
            source = 'StormHound' if group=='Rifthound' and m['ElementType']=='Wind' else group
            self.assertEqual(self.actions[key].keys(),self.actions[source].keys(),key)
            for name,a in self.actions[key].items():
                before = self.actions[source][name]
                # Text CSVs carry two representations of Unity float fields.
                for field in before.keys()-{'Key','AffectName'}:
                    if field in ('Speed','Distance','Stick','HoldTime','OptimalDistance'):
                        self.assertAlmostEqual(float(a[field]),float(before[field]),places=4)
                    else:
                        self.assertEqual(a[field],before[field],(key,name,field))
                if a['AffectName']==before['AffectName']:
                    continue
                self.assertEqual(a['AffectName'],key+'_'+before['AffectName'])
                f, orig = self.effects[a['AffectName']], self.effects[before['AffectName']]
                self.assertEqual((a['Target'],f['Type']),('2','0'))
                for field in orig.keys()-{'Name','AttackRate','ElementRate'}:
                    if field in ('HoldTime','OptimalDistance'):
                        self.assertAlmostEqual(float(f[field]),float(orig[field]),places=4)
                    else:
                        self.assertEqual(orig[field],f[field],(key,name,field))
                for field in ('AttackRate','ElementRate'):
                    self.assertEqual(bool(int(f[field])),bool(int(orig[field])))
                    self.assertLessEqual(int(f[field]),int(orig[field]))
            paired += 1
        self.assertEqual(paired,30)
        # Absolute ceilings include a couple of points for integer rate rounding.
        for slot,limit in ((184062,34681),(184122,30805),(184512,43222),
                            (184562,37988),(184552,27525),(184564,27645)):
            m = self.monsters[slot]
            values = [(int(m['AttackPower'])*int(f['AttackRate'])+
                       int(m['ElementPower'])*int(f['ElementRate']))/10000
                      for a in self.actions[m['Name']].values()
                      if a['Target']=='2' and (f:=self.effects.get(a['AffectName'])) and f['Type']=='0']
            self.assertGreater(max(values),limit-10)
            self.assertLessEqual(max(values),limit)
