"""Release 41. Exercise actual managed conditions and disposable native presets."""
import csv
from importlib.util import find_spec
import json
import os
import re
import subprocess
import unittest

from replay import ROOT
from test_server import EncryptedBMNet
from test_exp_plus import unity_rows
from expansion import relics


SRC = ROOT / 'expansion'
IMAGE = os.environ.get('IRE_BOSS_MONO_IMAGE')
REV = int((ROOT/'patch/Android/251/0/bundle_version.txt').read_text().strip())


def catalog():
    with (ROOT/'DB_Data/SystemData_Item.csv').open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


@unittest.skipUnless(REV >= 41, 'Requires baked release 41')
class Loadouts(EncryptedBMNet):
    def test_16_presets_survive_reconnect_and_reject_overflow(self):
        client = self.create()
        self.db.set_currency('guest-A', gold=10_000_000)
        gold=10_000_000
        for i in range(16):
            if i:
                result=self.send(client,80241,presetslot_count=i)
                gold -= (i-1)*50_000
                self.assertEqual((result['remain_presetslot_count'],result['remain_gold']), (i+1,gold))
            self.send(client,80259,itemdata=dict(set_num=i,set_name='Build'+str(i),weapon=1,head=2))
        self.assert_rejected(client,80241,327,presetslot_count=16)
        self.assert_rejected(client,80259,327,itemdata=dict(set_num=16,weapon=1))
        self.db._load()
        client,_ = self.login('guest-A')
        packet=self.send(client,80203)
        self.assertEqual(packet['presetslot_count'],16)
        self.assertEqual({(r['set_num'],r['set_name'],r['weapon']) for r in packet['itemset_list']},
                         {(n,'Build'+str(n),1) for n in range(16)})


@unittest.skipUnless(REV >= 41, 'Requires baked release 41')
class Relics(unittest.TestCase):
    def test_every_grade_preview_and_passive(self):
        recipes={r['Index']:r['ResultIndex'] for r in json.loads((ROOT/'DB_Data/SystemData_Recipe.json').read_text())}
        special={int(k):int(v) for k,v in re.findall(r'case (\d+):return (\d+);',(SRC/'RelicsRecipes.cs').read_text())}
        labels=dict(re.findall(r'case (\d+): text="([^"]+)"', (SRC/'RelicsEffects.cs').read_text()))
        roots=set()
        for row in catalog():
            if row['Category'] not in ('Weapon','Armor'):
                continue
            uid=int(row['Index'])
            if int(row['ComposeIndex']):
                self.assertEqual(special.get(uid,uid+1),recipes[int(row['ComposeIndex'])],uid)
            if row['Category']=='Weapon' and row['Rarity'] in ('Mythical','Chaos'):
                roots.add(row['Localize'])
        self.assertEqual(roots,set(labels))
        self.assertEqual(len(set(labels.values())),44)

    @unittest.skipUnless(find_spec('UnityPy'), 'Requires UnityPy')
    def test_baked_gear_and_price_ladder(self):
        presets=unity_rows('inventorydata.10birds','PresetSlot')
        with (ROOT/'inventorydata/SystemData_PresetSlot.txt').open(encoding='utf-8-sig') as stream:
            self.assertEqual(presets,[{k:int(v) for k,v in row.items()} for row in csv.DictReader(stream)])
        self.assertEqual(len(presets),16)
        report=relics.audit(unity_rows('defaultdata.10birds','Item'),
                            unity_rows('inventorydata.10birds','Transcendence'),
                            unity_rows('inventorydata.10birds','Recipe'))
        self.assertEqual(set(report['findings']) - {'mixed_channel_overlap'},set(),report)
        self.assertGreater(report['checks']['upgrade_pairs'],850_000)
        self.assertGreater(report['checks']['adjacent_tier_endpoints'],280000)
        self.assertEqual(report['checks']['apex_vs_legendary'],89520)
        self.assertEqual(report['checks']['chaos_vs_mythical'],34080)
        self.assertEqual({t:r['cap'] for t,r in report['tiers'].items()},dict(
            Normal=40,OtherWorldly=50,Hero=55,Legendary=60,Mythical=65,Chaos=70))

    @unittest.skipUnless(find_spec('UnityPy'), 'Requires UnityPy')
    def test_player_level_hit_envelopes(self):
        from test_exp_balance import throughput
        from expansion.gear import _fp
        from expansion.rift_forge import POWER_CAP
        # Read the actual 120 levels and the most resistant native Rift
        # encounter in each channel. Exercise every weapon at its own cap.
        def rows(table):
            with (ROOT/f'DB_Data/SystemData_{table}.csv').open(encoding='utf-8-sig') as stream:
                return list(csv.DictReader(stream))
        levels=[int(v['Level']) for v in rows('Player')]
        self.assertEqual(levels,list(range(1,151)))
        foes=[v for v in rows('Monster') if 181000<=int(v['Index'])<181015]
        channels=['FireResist','WindResist','ElectronicResist','DarknessResist','DefensePower']
        factors=[[throughput(min(120,lv),max(int(v[k]) for v in foes))*(1+max(0,lv-120)/600) for lv in levels] for k in channels]
        caps={r['Index']:r['Level'] for r in unity_rows('inventorydata.10birds','Transcendence') if not r['Exp']}
        caps[0]=0
        self.assertEqual(POWER_CAP,334)
        self.assertLess((POWER_CAP-1)*30,10000)
        capped=min(POWER_CAP*30,10000)/10000
        self.assertEqual(capped,1.)
        tiers=set()
        for item in unity_rows('defaultdata.10birds','Item'):
            if item['Category']!=0:continue
            a=item['Ability']
            plus=caps[item['TranscendenceIndex']]
            def peak(key):
                return a['Ability'][key]+int(_fp(a['Tc'+key]*plus))+item['Lookup']['Bonus'+key]
            p,e=peak('AttackPower'),peak('ElementPower')
            tiers.add(item['Rarity'])
            last=0
            for phys,elem in zip(factors[-1],factors[a['ElementType']]):
                base=p*phys+e*elem
                powered=base*(1+capped)*1.14
                if not last<=powered<=base*2.280001:
                    self.fail((item['Index'],base,powered,last))
                last=powered
        self.assertEqual(len(tiers),6)

    @unittest.skipUnless(IMAGE,'Requires local Mono')
    def test_real_managed_effects(self):
        roots=sorted({item['Localize'] for item in catalog() if item['Category']=='Weapon'
                      and item['Rarity'] in ('Mythical','Chaos')})
        probe=PROBE.replace('ROOTS',','.join(roots))
        proc=subprocess.run(['docker','run','--rm','--pull=never','-i','--network','none',
            '--cap-drop','ALL','--read-only','--security-opt','no-new-privileges','--tmpfs','/tmp:rw,size=40m',
            '-v',f'{SRC}:/src:ro',IMAGE,'sh','-ec',
            'cat >/tmp/probe.cs; mcs -out:/tmp/run.exe /tmp/probe.cs /src/RelicsEffects.cs; mono /tmp/run.exe'],
            text=True,input=probe,capture_output=True,timeout=60)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)


PROBE = r"""
using Ire;
using System;
using System.Collections.Generic;
class Probe {
    static void Main(){
        HashSet<string> signatures=new HashSet<string>();
        foreach(int id in new int[]{ROOTS}){
            var rng=new Random(41);
            string text;
            int min=10000,max=0;
            var signature=new System.Text.StringBuilder();
            for(int i=0;i<2048;i++){
                Relics.Strike s=new Relics.Strike{
                    life=rng.Next(1,101)/100f,enemy=rng.Next(1,101)/100f,energy=rng.Next(1,101)/100f,
                    chain=rng.Next(1,9),ordinal=i+1,critical=rng.Next(5)==0,combo=rng.Next(6)==0,
                    ailing=rng.Next(4)==0,staggered=rng.Next(7)==0,switched=rng.Next(4)==0,
                    gap=rng.Next(5),sinceHurt=rng.Next(10),sinceCrit=rng.Next(11),sinceCombo=rng.Next(12)};
                int amount=Relics.Invoke(id,s,out text);
                min=Math.Min(min,amount);max=Math.Max(max,amount);
                signature.Append((char)amount);
            }
            if(min<0||max>900||min==max||!signatures.Add(signature.ToString()))
                throw new Exception("Flat, duplicate or uncapped effect "+id);
        }
        if(signatures.Count!=44||Relics.Boost(900,true,3)!=1400||Relics.Boost(0,false,0)!=0||Relics.Ward(1,false,0)!=200||Relics.Ward(2,false,0)!=400||
           Relics.Ward(1,true,0)!=500||Relics.Ward(1,true,15)!=875)throw new Exception("set budget");
        for(int slot=0;slot<5;slot++){
            for(int suit=3230400;suit<=3231400;suit+=200)
                if(Relics.Suit(suit+slot*40+16,slot,suit+slot*40)!=suit)throw new Exception("relic family");
            if(Relics.Suit(55000+5000*slot,slot,55000+5000*slot)!=55000||
                Relics.Suit(3048416+40*slot,slot,3048400+40*slot)!=3000210||
                Relics.Suit(180071+slot,slot,180071+slot)!=180071)throw new Exception("set family");
        }
    }
}
"""
