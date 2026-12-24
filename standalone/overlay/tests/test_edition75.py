"""Rematch pressure on serialized stats, using the native attack coefficients."""
from collections import Counter
from statistics import median
import csv
import unittest

from replay import ROOT
from expansion import rift_pressure as curve
from test_exp_balance import throughput

def rows(name):
    with (ROOT/'DB_Data'/('SystemData_'+name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

class RiftStats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        version=ROOT/'patch/Android/251/0/bundle_version.txt'
        if not version.exists() or int(version.read_text().strip())<75:
            raise unittest.SkipTest('Requires the built Edition 75 catalog')
        cls.revision=int(version.read_text().strip())
        cls.mon={int(m['Index']):m for m in rows('Monster')}
        cls.actions=rows('MonsterAction')
        cls.effects={a['Name']:a for a in rows('MonsterAffect')}

    def damage(self, idx, defense=100000, resist=70000):
        row=self.mon[idx]
        keys={r['AffectName'] for r in self.actions if r['Key']==row['Name']}
        level=int(row['Level'])
        phys=int(row['AttackPower'])*throughput(level,defense)
        element=int(row['ElementPower'])*throughput(level,resist)
        result={}
        for k in sorted(keys & self.effects.keys()):
            h=self.effects[k]
            p=int(h['AttackRate'])
            e=int(h['ElementRate'])
            if p or e:
                result[k]=(p,e,int((phys*p+element*e)/10000))
        return result

    def test_bloodwed_against_original_gatekeeper(self):
        for defense,resistance in ((100000,70000),(82000,42000),(66226,21148),(102325,26195)):
            blood=self.damage(183512,defense,resistance)
            gate=self.damage(179053,defense,resistance)
            secondary={'Bloodwed_Boss_001_Skill_'+k for k in ('02_1','03_1','04_2','05_2')}
            self.assertEqual({k for k,(p,e,d) in blood.items() if p==0 and e==2500},secondary)
            light=[int(blood[key][2]*1.45) for key in secondary]
            fire=[d for p,e,d in gate.values() if p==0 and e==5000]
            self.assertEqual(len(light),4)
            self.assertTrue(fire)
            self.assertGreater(min(light),max(fire))
            self.assertGreater(median(d for _,_,d in blood.values()),median(d for _,_,d in gate.values()))
            if resistance==70000:
                self.assertEqual((min(light),max(fire)),(1512,872))

    def test_native_profiles_and_meter_recovery(self):
        schedule=list(curve.schedule())
        self.assertEqual(Counter(d for _,_,d in set((card,0,d) for card,_,d in schedule)),{4:9,5:10,6:9})
        self.assertEqual(len(schedule),36)
        self.assertEqual(len({idx for card,idx,d in schedule}),36)
        self.assertEqual({idx for _,idx,d in schedule if idx>=183500},set(curve.POWER))
        for card,idx,depth in schedule:
            row=self.mon[idx]
            self.assertGreater(int(row['Force']),2400)
            self.assertGreater(int(row['Stability']),52000)
            self.assertGreater(int(row['DefensePower']),19000)
            self.assertEqual(int(row['GroggyResist'])==0,idx==183591)
            if idx not in curve.POWER:continue
            self.assertEqual((int(row['AttackPower']),int(row['ElementPower'])),curve.POWER[idx])
            decay=int(row['DecStability'])*int(row['MaxHP'])/10000/int(row['Stability'])
            from expansion import balance76
            solo=self.revision>=76 and idx in balance76.RECOVERY
            expected=balance76.RECOVERY[idx] if solo else .075+.005*(depth-4)
            self.assertAlmostEqual(decay,expected,delta=.003)
            # A filled yellow bar should be possible before killing the target.
            ratio=int(row['GroggyResist'])/int(row['MaxHP'])
            if solo:self.assertAlmostEqual(ratio/1.2,{4:.55,5:.58,6:.60}[depth],delta=.00001)
            else:self.assertLess(ratio,.56)
            damage=self.damage(idx)
            self.assertTrue(damage,idx)
            # Pale inherits Lyrius's data key, but its own controller
            # has no Skill_03 and never invokes those five lightning bolts.
            dormant={f'Lyrius_Boss_001_Skill_03_{n}' for n in range(1,6)} if idx==183591 else set()
            self.assertEqual({k for k,(_,_,v) in damage.items() if v<=0},dormant,idx)
            if idx==183547:
                self.assertGreater(damage['EasternAdvocate_Boss_001_Skill4_Tackle'][2],500)

    def test_klaus_progression_and_mot_counter_route(self):
        low=self.damage(183510)
        high=self.damage(183531)
        self.assertEqual(low.keys(),high.keys())
        self.assertTrue(all(high[k][2]>row[2] for k,row in low.items()))
        for idx,key in ((183590,'FireResist'),(183548,'DefensePower'),(183512,'FireResist'),(183511,'WindResist')):
            self.assertEqual(min(curve.DEFENCES,key=lambda k:int(self.mon[idx][k])),key)
