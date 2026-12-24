"""Atomic mixed inventory and virtual credit deliveries to a local account."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class Delivery80(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_EDITION_SOLO='1',IRE_SOLO='1'))
        self.clock=self.enterContext(patch('expansion.shop_clock.elapsed',return_value=2000000))
        self.c=self.create()
        from expansion import campaign_repair, field_parcel
        self.field=field_parcel
        self.receipt=campaign_repair.receipt_path(self.db,'guest-A')
        self.sn=self.player()['character_sn']
        self.proof,self.old,self.credit=(sha256(os.urandom(32)).hexdigest() for _ in range(3))
        for attr,proof in [('_BUNDLE_VERIFIER',self.proof),('_VERIFIER',self.old),('_CREDIT_VERIFIER',self.credit)]:
            verifier=sha256(b'ire/offline/verify/1/'+proof.encode('ascii')).hexdigest()
            self.enterContext(patch.object(self.field,attr,verifier))
        self.items=Counter({160040:5,160101:5,98801:5})

    def player(self):
        return self.db.get_player('guest-A')

    def submit(self,**changes):
        packet=dict(profile='guest-A',character=self.sn,proof=self.proof)
        packet.update(changes)
        r=self.server.app.test_client().post('/patch/',json=dict(pid=91548,packet=packet))
        self.assertEqual(r.status_code,200)
        return r.get_data(as_text=True).strip()

    def counts(self):
        totals=Counter()
        for item in self.inventory(self.c).values():
            totals[item['item_index']]+=item['item_count']
        return totals

    def test_redeem_appraise_all_and_keep_daily_tick(self):
        from Shop_Handler.budget import balance
        from WorldUtilities.item_handler_boxes import pools
        from WorldUtilities.item_handler import ITEM_CSV
        with self.db.packet():
            self.player()['virtual_shop']=dict(balance_cents=3456,next_credit=self.clock.return_value+9)
        before=self.counts()
        events=deepcopy(self.player().get('festival76'))
        self.assertEqual(self.submit(),'5|$100.00|$134.56')
        self.db._load()
        self.assertEqual(self.player().get('festival76'),events)
        self.assertEqual(self.counts(),before+self.items)
        self.assertEqual(self.submit(),'2')
        self.assertTrue(json.loads(self.receipt.read_bytes())[self.field.BUNDLE_STAMP])
        self.assertNotIn(self.proof.encode('ascii'),self.save.read_bytes())
        self.assertEqual(balance(self.player())['seconds_left'],9)
        self.clock.return_value+=9
        self.assertEqual(balance(self.player())['remaining_cents'],17456)
        boxes=pools(ITEM_CSV)[0]
        for box,qty in self.items.items():
            expected={item for _,pool in boxes[box] for item in pool}
            for _ in range(qty):
                slot=next(i for i in self.inventory(self.c).values() if i['item_index']==box)
                result=self.send(self.c,80239,item_index=box,inven_sn=slot['inven_sn'])['get_item']
                self.assertIn(result['item_index'],expected)
            self.assertEqual(self.counts()[box],before[box])
        self.assertEqual(self.submit(),'2')

    def test_concurrent_sends_and_independent_receipts(self):
        self.assertEqual(self.submit(proof=self.old),'1')
        held=deepcopy(self.player()[self.field.STAMP])
        before=self.counts()
        with ThreadPoolExecutor(max_workers=6) as pool:
            got=Counter(pool.map(lambda _:self.submit(),range(12)))
        self.assertEqual(got,{'5|$100.00|$140.00':1,'2':11})
        self.assertEqual(self.submit(proof=self.credit),'4|$500.00|$640.00')
        self.db._load()
        self.assertEqual(self.counts(),before+self.items)
        self.assertEqual(self.player()[self.field.STAMP],held)
        for code in self.old,self.credit,self.proof:
            self.assertEqual(self.submit(proof=code),'2')
        receipt=json.loads(self.receipt.read_bytes())
        for key in self.field.STAMP,self.field.CREDIT_STAMP,self.field.BUNDLE_STAMP:
            self.assertIs(receipt[key],True)

    def test_locked_partial_and_full_bag_retry(self):
        with self.db.packet():
            p=self.player()
            self.db.add_item('guest-A',160040,96)
            self.db.add_item('guest-A',160101,1)
            p['inventory'][-1]['is_lock']=True
            while len(p['inventory'])<p['inven_index']-2:
                last=self.db.add_item('guest-A',35015,1)
        before=self.save.read_bytes(),self.receipt.read_bytes()
        self.assertEqual(self.submit(),'3')
        self.assertEqual(before,(self.save.read_bytes(),self.receipt.read_bytes()))
        with self.db.packet():
            self.db.consume_inventory_slot('guest-A',last['inven_sn'],1)
        counts=self.counts()
        self.assertEqual(self.submit(),'5|$100.00|$140.00')
        self.assertEqual(self.counts(),counts+self.items)
        self.assertEqual(sorted(i['item_count'] for i in self.player()['inventory']
                                if i['item_index']==160040),[5,96])
        self.assertEqual([i['item_count'] for i in self.player()['inventory']
                          if i['item_index']==160101 and i.get('is_lock')],[1])

    def test_replacement_owner_rollback_and_independent_player(self):
        with patch.dict(os.environ,IRE_SOLO='0'):
            self.create('guest-B','Robin')
        with self.db.packet():
            self.db.data['paired_devices']={'paired-A':'guest-A'}
        sn=self.db.get_player('guest-B')['character_sn']
        old=self.save.read_bytes()
        self.assertEqual(self.submit(profile='paired-A'),'5|$100.00|$140.00')
        self.assertEqual(self.submit(),'2')
        self.assertNotIn(self.field.BUNDLE_STAMP,self.db.get_player('guest-B'))
        self.assertEqual(self.submit(profile='guest-B',character=sn),'5|$100.00|$140.00')
        self.save.write_bytes(old)
        self.db._load()
        self.assertEqual(self.submit(),'2')
        self.assertEqual(self.submit(proof=self.credit),'4|$500.00|$540.00')
        self.login('guest-A')
        self.assertEqual(self.submit(),'2')
        self.assertIs(self.player()[self.field.BUNDLE_STAMP],True)

    def test_bad_requests_and_partial_failure_do_not_grant_anything(self):
        from player_db import _AtomicFile
        old=self.save.read_bytes(),self.receipt.read_bytes()
        for changes in [dict(character=self.sn+1),dict(proof='0'*64),dict(amount=200),dict(items=[160040])]:
            self.assertEqual(self.submit(**changes),'0')
        for failure,exc in [(patch('Shop_Handler.budget.credit',side_effect=ValueError('wallet')),ValueError),
                            (patch.object(_AtomicFile,'write',side_effect=OSError('save')),OSError)]:
            with failure,self.assertRaises(exc),self.db.packet():
                packet=dict(profile='guest-A',character=self.sn,proof=self.proof)
                self.field.deliver(self.db,'guest-A',self.player(),packet)
            self.assertEqual((self.save.read_bytes(),self.receipt.read_bytes()),old)
            self.assertNotIn(self.field.BUNDLE_STAMP,self.player())
        self.assertEqual(self.submit(),'5|$100.00|$140.00')
