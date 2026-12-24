"""Assert against the final mobile catalog, at every rank and enhancement."""
import unittest
from collections import Counter
from importlib.util import find_spec
from replay import ROOT
from expansion import arsenal,gear
from test_exp_plus import unity_rows
from test_exp_class_floor import contribution,direct,int_product

@unittest.skipUnless(find_spec('UnityPy') and (ROOT/'DB_Data/Gear46.json').exists(),'requires baked Edition 47')
class ChaosForge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items={i["Index"]:i for i in unity_rows('defaultdata.10birds','Item')}
        cls.mobs={i['Index']:i for i in unity_rows('defaultdata.10birds','Monster')}

    def test_profiles_match_actual_items_and_source(self):
        self.assertEqual((ROOT/'expansion/PowerMap.cs').read_text(),arsenal.generate())
        self.assertNotIn(3150000,self.items)
        self.assertIsNone(arsenal.profile(3150000))
        from expansion import rifts, returns
        starts={i for d,leader in rifts.ALL_CARDS.values() for p in returns.members(d,leader) for tier in gear.bonus_tiers(d,p)
                for i in gear.bonus_gear(d,p,tier)}
        got=set()
        line=Counter()
        for index,item in self.items.items():
            tier=item["Rarity"]
            if tier not in ('Mythical','Chaos'):
                self.assertIsNone(arsenal.profile(index))
                continue
            if index in (97754,97755,97756,97764,97765,97766):
                # Edition 72 high-rarity Memories and Relics have no combat slots.
                self.assertEqual(item['Category'],self.items[97753]['Category'])
                self.assertEqual(item['MaxSkillCount'],0)
                self.assertIsNone(arsenal.profile(index))
                continue
            expected={'Mythical':(4,4,3),'Chaos':(5,4,4)}[tier][item['Category']]
            self.assertEqual(item["MaxSkillCount"],expected)
            if item['Grade']>=26:self.assertEqual(item['MinSkillCount'],expected)
            if item['Category']:continue
            got.add(index)
            a,b,s,t=arsenal.profile(index)
            self.assertEqual((a,s),(item['Ability']['ElementType'],item['Ability']['AbnormalType']))
            self.assertTrue(s!=t and 0<=s<4 and 0<=t<4)
            base=gear._raw(item)
            self.assertGreater(base['AbnormalPower'],0)
            self.assertGreater(item['Ability']['TcAbnormalPower'],0)
            self.assertEqual(len(arsenal.legacy(index)),3)
            if tier=='Mythical':
                self.assertTrue(bool(base['AttackPower']) ^ bool(base['ElementPower']))
                self.assertEqual((a>=0,b),(bool(base['ElementPower']),-1))
            else:
                self.assertTrue(a!=b and 0<=a<4 and 0<=b<4)
                self.assertGreater(min(base['AttackPower'],base['ElementPower']),0)
            if item['Grade']==30 and index-14 in starts:line[tier]+=1
            for polish in (False,True):
                prev=0
                for plus in range(66 if b<0 else 71):
                    value=direct(item,plus,polish)
                    self.assertGreater(value,prev,(index,plus))
                    if item['Grade']<30:self.assertGreater(direct(self.items[index+1],plus,polish),value,(index,plus))
                    prev=value
        self.assertEqual(got,set(arsenal.WEAPONS))
        self.assertEqual(len(got),660)
        self.assertEqual(line,{'Chaos':12,'Mythical':20})

    def test_chaos_identities(self):
        profiles=[v for v in arsenal.PROFILE.values() if v[1]>=0]
        self.assertEqual(len(set(profiles)),16)
        self.assertEqual(arsenal.profile(3139230),(0,1,0,3))

    def test_chaos_deathly_values(self):
        self.assertEqual(direct(self.items[3134430],65,False),18071)
        item=self.items[3134830]
        self.assertEqual(arsenal.profile(3134830),(3,1,2,1))
        a=item['Ability']
        p=a['Ability']['AttackPower']+int_product(a['TcAttackPower'],70)
        e=a['Ability']['ElementPower']+int_product(a['TcElementPower'],70)
        n=gear._round(e*139/279)
        self.assertEqual((p,n,e-n),(4200,13900,14000))

    def test_matching_capped_direct_hits_all_32_rift_opponents(self):
        from expansion import returns
        ids=list(range(181000,181015))+[181018]+[returns.actor(*key) for key in returns.ROSTER]
        self.assertEqual(len(set(ids)),32)
        for i in ids:
            defense=[self.mobs[i]['Ability'][k] for k in ['DefensePower','FireResist','WindResist','ElectronicResist','DarknessResist']]
            for m,c in ((3132030,3132430),(3132830,3133230),(3133630,3134030),(3138830,3139230),
                        (3134430,3134830),(3134470,3134870),(3134510,3134910),(3134550,3134950)):
                for capped in (False,True):
                    myth=contribution(self.items[m],defense,120,65,capped)
                    chaos=contribution(self.items[c],defense,120,70,capped)
                    self.assertGreater(chaos,myth,(i,c,capped))
