"""Feronia, reforge and S+ feed regression checks on disposable offline profiles."""
import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch

from test_server import EncryptedBMNet
import test_edition74
from test_exp_plus import catalog


class Forge106(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_EDITION_SOLO='1', IRE_SOLO='1'))
        self.c = self.create()
        self.db.set_currency('guest-A', gold=25_000_000, gem=20_000)

    def player(self):
        return self.db.get_player('guest-A')

    def add(self, idx, n=1, **kw):
        with self.db.packet():
            row = self.db.add_item('guest-A', idx, n, whole_stack=True)
            slot = next(s for s in self.player()['inventory'] if s['inven_sn']==row['inven_sn'])
            slot.update(kw)
            return deepcopy(slot)

    def stacks(self, idx):
        return [s['item_count'] for s in self.inventory(self.c).values() if s['item_index']==idx]

    def payment(self, stack, times=1):
        total = {97250:300,97251:700}[stack['item_index']]
        return dict(compose_main=dict(stack,item_count=times), compose_sub=[],
                    compose_material=[dict(stack,item_count=total-1)])

    def test_upgrade_and_appraise_smaller_stack(self):
        a = self.add(97251,500)
        b = self.add(97251,500)
        with self.db.packet():
            slot = self.player()['inventory'][-1]
            slot.update(item_count='500',item_index='97251',is_lock='false',item_state='0')
        for _ in range(2):
            self.db._load()
            self.c,_ = self.login('guest-A')
            self.assertEqual(self.stacks(97251),[999,1])
        self.db.set_currency('guest-A',gold=520)
        result = self.send(self.c,82325,**self.payment(b))
        self.assertEqual(result['remain_gold'],0)
        self.assertEqual({r['inven_sn']:r['item_count'] for r in result['compose_material']},
                         {a['inven_sn']:300,b['inven_sn']:0})
        self.assertEqual(self.stacks(97251),[300])
        box = result['compose_result']
        self.assertEqual((box['item_index'],box['item_count']),(164302,1))
        item = self.send(self.c,80239,inven_sn=box['inven_sn'],item_index=164302)['get_item']
        self.assertIn(item['item_index'],(25004,25011))
        self.assertTrue({s['skill_index'] for s in item['items_skill']} <= {1,2,3,24,32,35,36,38})
        self.db._load()
        self.assertFalse(self.stacks(164302))
        self.assertEqual(self.stacks(item['item_index']),[1])
        self.assert_rejected(self.c,82325,306,**self.payment(b))

    def test_same_session_and_locked(self):
        a = self.add(97251,500)
        b = self.add(97251,500,is_lock=True)
        self.assert_rejected(self.c,82325,839,**self.payment(a))
        self.assert_rejected(self.c,82325,306,**self.payment(b))
        with self.db.packet():
            self.player()['inventory'][-1]['is_lock'] = False
        bad = self.payment(a)
        bad['compose_material'][0]['item_count'] = 299
        self.assert_rejected(self.c,82325,839,**bad)
        self.db.set_currency('guest-A',gold=519)
        self.assert_rejected(self.c,82325,303,**self.payment(a))
        self.db.set_currency('guest-A',gold=520)
        self.send(self.c,82325,**self.payment(a))
        self.assertEqual(self.stacks(97251),[300])
        self.assertEqual(self.stacks(164302),[1])

    def test_splinters_and_locked_stacks(self):
        self.add(97250,850,is_lock=True)
        self.add(97250,500)
        b = self.add(97250,500)
        self.c,_ = self.login('guest-A')
        self.assertEqual(self.stacks(97250),[850,999,1])
        self.send(self.c,82325,**self.payment(b,3))
        self.assertEqual(self.stacks(97250),[850,100])
        self.assertEqual(self.stacks(164300),[3])

    def test_specialization_and_locked_offers(self):
        from WorldUtilities import item_handler as h
        pools = {'Ring':{4,6,7,8,9,10,15,31,37}, 'Bracelet':{6,15,16,17,18,19,33,37},
                 'Necklace':{0,5,11,12,13,14,20,21,22,23,30,38,39},'Cape':{1,2,3,24,32,35,36,38}}
        checked = 0
        for idx,r in catalog().items():
            if r['Category']!='Accessory' or not int(r['MaxSkillCount']):
                continue
            checked += 1
            expected = pools[r['Type']]
            self.assertEqual(set(h._skill_pool_for_info(h._item_master(idx))),expected)
            maximum = int(r['MaxSkillCount'])
            if r['Rarity'] in ('Mythical','Chaos'):
                self.assertEqual(int(r['MinSkillCount']),maximum)
                self.assertEqual(maximum,5 if r['Rarity']=='Chaos' else 4)
            for seed in range(32):
                lines = [s['skill_index'] for s in h._skill_rolls(idx,seed,maximum)]
                self.assertEqual(len(set(lines)),maximum)
                if r['Rarity']=='Chaos':
                    self.assertIn(lines.pop(3),{1,2,3,32,33,35})
                self.assertLessEqual(set(lines),expected)
        self.assertEqual(checked,99)

    def test_saved_skills_upgrades_and_previews(self):
        for idx,last in ((3090264,29),(3090254,39),(3090260,29),(3048430,20)):
            with self.subTest(index=idx):
                old = [1,2,33] if idx==3090264 else [1,2] if idx==3090254 else [4,6,7] if idx==3090260 else [0,5,11]
                old.append(last)
                rolls = [dict(skill_index=s,skill_point=51-i) for i,s in enumerate(old)]
                offer = dict(mask=1,lines=deepcopy(rolls))
                offer['lines'][1]['skill_point']=5
                slot = self.add(idx,items_skill=rolls,forge_offer=offer,forge_revision=6)
                sn=slot['inven_sn']
                saved=deepcopy(slot)
                for _ in range(2):
                    self.db._load()
                    self.c,_=self.login('guest-A')
                    slot=next(s for s in self.player()['inventory'] if s['inven_sn']==sn)
                    self.assertEqual(slot['items_socket'],saved['items_socket'])
                    for before,after in ((saved['items_skill'],slot['items_skill']),
                                         (saved['forge_offer']['lines'],slot['forge_offer']['lines'])):
                        self.assertEqual(after[:-1],before)
                        self.assertEqual(len(set(s['skill_index'] for s in after)),len(old)+1)
                board=dict(profile='guest-A',character=self.player()['character_sn'],serial=sn,action=1,revision=6,mask=1)
                response=self.server.app.test_client().post('/patch/',json=dict(pid=91547,packet=board))
                self.assertEqual(response.status_code,200)
                lines=self.inventory(self.c)[sn]['items_skill']
                self.assertEqual(lines[:-1],saved['forge_offer']['lines'])
                self.assertEqual(response.get_data(as_text=True).split('|')[4],
                                 ','.join(str(s['skill_index'])+':'+str(s['skill_point']) for s in lines))

    def test_old_farming_bonus_stays_until_reforge(self):
        from WorldUtilities import item_handler as h
        slot=self.add(90271,items_skill=[dict(skill_index=27,skill_point=51)])
        other=self.add(90321,items_skill=[])
        sn=other['inven_sn']
        previous=h._skill_rolls(90321,sn,1,legacy_accessory=True)
        self.c,_=self.login('guest-A')
        items=self.inventory(self.c)
        self.assertEqual(items[sn]['items_skill'],previous)
        self.assertEqual(items[slot['inven_sn']]['items_skill'],slot['items_skill'])
        result=self.send(self.c,80237,inven_sn=slot['inven_sn'])['item_info']
        self.assertIn(result['items_skill'][0]['skill_index'],{6,15,16,17,18,19,33,37})


class Parcel106(EncryptedBMNet):
    post = test_edition74.Delivery74.post
    inventory_counts = test_edition74.Delivery74.inventory_counts

    def setUp(self):
        from expansion import field_parcel,campaign_repair
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_EDITION_SOLO="1",IRE_SOLO="1"))
        self.c=self.create()
        self.sn=self.db.get_player('guest-A')['character_sn']
        self.receipt=campaign_repair.receipt_path(self.db,'guest-A')
        self.proof=sha256(os.urandom(32)).hexdigest()
        verifier=sha256(b'ire/offline/verify/1/'+self.proof.encode()).hexdigest()
        self.enterContext(patch.object(field_parcel,'_FORGE_VERIFIER',verifier))
        self.field=field_parcel

    def test_coupon_then_transcend(self):
        self.db.set_currency('guest-A',gold=20_000_000)
        a=self.db.add_item('guest-A',3048030)
        b=self.db.add_item('guest-A',3048430)
        p=self.db.get_player('guest-A')
        with self.db.packet():
            while len(p['inventory']) < p['inven_index'] - 11:
                last = self.db.add_item('guest-A', 35015)
            self.assertEqual(p['inven_index']-len(p['inventory']),11)
        before=self.inventory_counts()
        saved=self.save.read_bytes()
        self.assertEqual(self.post(),'3')
        self.assertEqual(self.save.read_bytes(),saved)
        with self.db.packet():
            self.db.consume_inventory_slot('guest-A', last['inven_sn'], 1)
        before=self.inventory_counts()
        self.assertEqual(self.post(items={39255:10}),'0')
        with ThreadPoolExecutor(max_workers=4) as workers:
            self.assertCountEqual(list(workers.map(lambda _:self.post(),range(6))),['13']+['2']*5)
        self.db._load()
        self.assertEqual(self.inventory_counts(),before+Counter({39255:6,56605:6}))
        self.assertTrue(json.loads(self.receipt.read_bytes())[self.field.FORGE_STAMP])
        for idx,gear in ((39255,a),(56605,b)):
            mats=[s for s in self.inventory(self.c).values() if s['item_index']==idx]
            self.assertEqual(len(mats),6)
            self.assertTrue(all(s['item_count']==1 for s in mats))
            result=self.send(self.c,80249,item_main=gear,item_material=mats)
            entry=result['item_result']
            self.assertGreater(entry['transcendence_level'],0)
            self.assertEqual(len(entry['items_skill']),5)
        self.assertEqual(self.post(),'2')
        self.assertEqual(self.inventory_counts(),before)
        self.save.write_bytes(saved)
        self.db._load()
        self.c,_=self.login('guest-A')
        self.assertEqual(self.post(),'2')
