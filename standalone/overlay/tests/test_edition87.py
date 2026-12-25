"""Edition 87 claims, Echo loot boundaries, and the new hunt ladder."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
import unittest
from unittest.mock import patch
from test_server import EncryptedBMNet
from replay import ROOT


class AmberDelivery(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_EDITION_SOLO='1',IRE_SOLO='1'))
        from expansion import field_parcel, campaign_repair
        self.receipt = campaign_repair.receipt_path(self.db,'guest-A')
        self.parcel = field_parcel
        self.c = self.create()
        self.proof = sha256(os.urandom(32)).hexdigest()
        verifier = sha256(b'ire/offline/verify/1/'+self.proof.encode()).hexdigest()
        self.enterContext(patch.object(field_parcel,'_AMBER_VERIFIER',verifier))
        self.sn = self.db.get_player('guest-A')['character_sn']

    def submit(self,**kw):
        packet = dict(profile='guest-A',character=self.sn,proof=self.proof)
        packet.update(kw)
        r = self.server.app.test_client().post('/patch/',json=dict(pid=91548,packet=packet))
        self.assertEqual(r.status_code,200)
        return r.get_data(as_text=True).strip()

    def counts(self):
        result=Counter()
        for row in self.db.get_player('guest-A')['inventory']:
            result[row['item_index']] += row['item_count']
        return result

    def test_correct_amounts_concurrent_duplicate_and_restored_save(self):
        self.assertEqual(self.submit(proof='0'*64),'0')
        self.assertEqual(self.submit(character=self.sn+1),'0')
        self.assertEqual(self.submit(amount=1),'0')
        with self.db.packet():
            for idx in range(97200,97204):
                self.db.add_item('guest-A',idx,998,whole_stack=True)
        before = self.counts()
        currency = self.db.get_player('guest-A')['currency'].copy()
        save = self.save.read_bytes()
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertCountEqual(list(pool.map(lambda _:self.submit(),range(8))),['7']+['2']*7)
        self.db._load()
        self.assertEqual(self.counts(),before+Counter({97200:999,97201:700,97202:500,97203:200}))
        self.assertEqual(self.db.get_player('guest-A')['currency'],currency)
        self.assertTrue(json.loads(self.receipt.read_text())[self.parcel.AMBER_STAMP])
        self.assertNotIn(self.proof.encode(),self.save.read_bytes())
        self.assertTrue(all(s['item_count']<=999 for s in self.db.get_player('guest-A')['inventory']
                            if s['item_index'] in self.parcel.AMBER_ITEMS))
        self.save.write_bytes(save)
        self.db._load()
        self.c,_ = self.login('replacement-android')
        self.assertEqual(self.submit(profile='replacement-android'),'2')
        self.assertEqual(self.counts(),before)

    def test_bag_full_defers_whole_parcel(self):
        with self.db.packet():
            p=self.db.get_player('guest-A')
            while len(p['inventory'])<p['inven_index']:
                self.db.add_item('guest-A',35015)
        before=self.counts()
        self.assertEqual(self.submit(),'3')
        self.assertEqual(before,self.counts())
        self.assertNotIn(self.parcel.AMBER_STAMP,json.loads(self.receipt.read_text()))
        with self.db.packet():
            for _ in range(4):
                self.db.consume_item('guest-A',35015,1)
        self.assertEqual(self.submit(),'7')
        self.assertEqual(self.submit(),'2')


def drop(i,count=1):
    return dict(item_index=i,item_count=count)


class ReplayRolls(unittest.TestCase):
    def test_chest_boss_shards_materials_and_equipment(self):
        from expansion import echo
        actors=[dict(uid='ordinary',drop_items=[drop(i,100) for i in (97202,97002,97102,97353)]+[drop(35015)]),
                dict(uid='boss',drop_items=[drop(97200,11)])]
        start=dict(monster_data=actors,item_data=[dict(drop_items=[drop(97201,6)])],
                   boss_data=[dict(drop_items=[drop(97203,4)])])
        with patch.object(echo.random,'randrange',side_effect=list(range(100))*4) as draws:
            result=echo._collect(start,{'ordinary'})
            self.assertEqual(draws.call_count,400)
            self.assertTrue(all(a.args==(100,) for a in draws.call_args_list))
        self.assertEqual({d['item_index']:d['item_count'] for d in result},
                         {97202:85,97002:85,97102:85,97353:85,35015:1,97200:11,97201:6,97203:4})

    def test_one_break_draw_per_eligible_boss(self):
        from expansion import echo
        actor=dict(parts1_item=drop(97351),parts2_item=drop(97351),parts3_item=drop(97351),
                   drop_items=[drop(97200)])
        start=dict(dungeonData=[dict(boss_data=[actor]*50),dict(boss_data=[actor]*50),
                                dict(boss_data=[dict(parts1_item=drop(0))])])
        with patch.object(echo.random,'randrange',side_effect=list(range(4))*25) as draws:
            result=echo._collect(start)
            self.assertEqual(draws.call_count,100)
            self.assertTrue(all(a.args==(4,) for a in draws.call_args_list))
        self.assertEqual({d['item_index']:d['item_count'] for d in result},{97200:100,97351:25})

    def test_readiness_and_server_hunts_match(self):
        from expansion import balance87
        display=(ROOT/'expansion/Readiness.cs').read_text()
        self.assertIn('{'+','.join(map(str,balance87.TARGET))+'}',display)
        self.assertEqual([balance87.bounty_supply(g) for g in range(1,13)],
                         [(97200+i,n) for i,b in enumerate(((2,3,4),(3,4,5),(2,3,4),(1,2,3))) for n in b])
        for invalid in (0,13):
            with self.assertRaises(ValueError):
                balance87.bounty_supply(invalid)
