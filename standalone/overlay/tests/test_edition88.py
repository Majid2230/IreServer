"""Exercise the event pages and the four sealed stacks through real local packets."""
import csv
import os
import json
from hashlib import sha256
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from test_server import EncryptedBMNet
from replay import ROOT
from expansion import festival as f, campaign_repair, field_parcel


class EventPanel(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_EDITION_SOLO='1',IRE_SOLO='1',IRE_FESTIVALS='1'))
        self.tick=self.enterContext(patch.object(f.shop_clock,'elapsed',return_value=1800000000))
        self.c=self.create()
        self.send(self.c,82507)
        self.db.set_currency('guest-A',bone=20000)

    def p(self):
        return self.db.get_player('guest-A')

    def test_live_rotation_and_gifts(self):
        self.enterContext(patch('expansion.rifts.klaus_bonus',return_value=None))
        with self.db.packet():
            p=self.p()
            p['quests']['cleared_map'].update({'20001:1':True,'20063:5':True})
            p[f.KEY].update(theme=2,other=0,bonus=0,wins=4)
            self.db.add_item('guest-A',98791,80)
            self.db.add_item('guest-A',98790,120)
            self.db.adjust_currency('guest-A',gem=-90)
        for n,expected in [(4,97600),(9,97601),(14,97602),(19,97600)]:
            with self.db.packet():
                self.p()[f.KEY]['wins']=n
            page=self.send(self.c,82507)
            self.assertEqual((page['ire_theme'],page['ire_other'],page['ire_wins'],page['ire_spent']),(2,0,n,90))
            self.assertEqual((page['ire_klaus'],page['ire_klaus_unlocked']),(expected,3))
            self.assertEqual(page['ire_pouches'],120)
            grade=self.send(self.c,82700,boss_index=176000)['boss_grade']
            self.send(self.c,82704,boss_index=176000,boss_grade=grade)
            win=self.send(self.c,82710)
            drops=[i['item_index'] for i in win['get_quest_Items']]
            self.assertIn(expected,drops)
            self.assertIn(98791,drops)
            self.db._load()
            after=self.send(self.c,82507)
            self.assertEqual(after['ire_pumpkins'],page['ire_pumpkins']+10)
            self.assertEqual(after['ire_wins'],n+1)
            self.assertEqual(after['ire_klaus'],97600+((n+1)//5)%3)
            self.assertEqual(self.send(self.c,82507)['ire_wins'],n+1)
        self.assertCountEqual([m['title'] for m in self.p()['posts'] if m['title'] in f.THEMES],
                              ['Christmas','Halloween'])
        self.tick.return_value+=86400
        new=self.send(self.c,82507)
        self.assertEqual((new['ire_wins'],new['ire_spent'],new['ire_pumpkins'],new['ire_pouches']),(0,0,120,120))

    def test_before_unlock_and_partially_unlocked(self):
        for level,count in ((0,0),(1,1),(3,2),(5,3)):
            for n in (0,4,5,9,10,15,20,74):
                with self.db.packet():
                    p=self.p()
                    p[f.KEY].update(theme=4,other=2,bonus=9,wins=n)
                    if level:p['quests']['cleared_map']['20063:'+str(level)]=True
                page=self.send(self.c,82507)
                self.assertEqual((page['ire_klaus_unlocked'],page['ire_klaus']),(count,97600+(n//5)%max(1,count)))
        with self.db.packet():
            self.p()[f.KEY].update(theme=3,other=-1,bonus=13)
        self.assertNotIn('ire_klaus',self.send(self.c,82507))

    def test_board_and_all_chest_tiers(self):
        from WorldUtilities.item_handler_boxes import pools
        with (ROOT/'DB_Data/SystemData_Localize_EN.csv').open(encoding='utf-8-sig') as s:
            texts={r['Keyword']:r for r in csv.DictReader(s)}
        self.assertEqual(texts['COMMUNITY']['Name'],'Events')
        src=ROOT/'DB_Data/SystemData_Item.csv'
        with src.open(encoding='utf-8-sig') as s:
            rows={int(r['Index']):r for r in csv.DictReader(s)}
        boxes=pools(str(src))[0]
        for slot,rank in enumerate('CBAS'):
            key=98850+5*slot
            (weight,pool),=boxes[key]
            self.assertEqual(weight,1000)
            self.assertIn('Normal '+rank+'-rank',texts[str(key)]['Contents'])
            self.assertEqual(Counter(rows[i]['Category'] for i in pool),{'Weapon':50,'Armor':75})
            self.assertEqual({(rows[i]['Rarity'],int(rows[i]['Grade'])) for i in pool},{('Normal',6+5*slot)})
        for slot,odds in enumerate(((950,50,0),(800,190,10),(500,470,30),(200,730,70))):
            for tier,(w,pool) in enumerate(boxes[3220025+slot]):
                self.assertEqual(w,odds[tier])
                self.assertEqual({(rows[i]['Rarity'],int(rows[i]['Grade'])) for i in pool},
                                 {('OtherWorldly',30) if tier==0 else ('Hero',21) if tier==1 else ('Legendary',16)})


class WinterDelivery(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_EDITION_SOLO='1',IRE_SOLO='1'))
        self.c=self.create()
        self.proof=sha256(os.urandom(32)).hexdigest()
        digest=sha256(b'ire/offline/verify/1/'+self.proof.encode()).hexdigest()
        self.enterContext(patch.object(field_parcel,'_WINTER_VERIFIER',digest))
        self.sn=self.db.get_player('guest-A')['character_sn']
        self.receipt=campaign_repair.receipt_path(self.db,'guest-A')

    def submit(self,**args):
        req=dict(profile='guest-A',character=self.sn,proof=self.proof)
        req.update(args)
        r=self.server.app.test_client().post('/patch/',json=dict(pid=91548,packet=req))
        self.assertEqual(r.status_code,200)
        return r.get_data(as_text=True).strip()

    def tally(self):
        p=self.db.get_player('guest-A')
        stats=Counter(p['currency'])
        for r in p['inventory']:
            stats[r['item_index']]+=r['item_count']
        return stats

    def test_claim_once_with_mixed_goods_and_restore(self):
        self.assertEqual(self.submit(character=self.sn+1),'0')
        self.assertEqual(self.submit(amount=99),'0')
        self.assertEqual(self.submit(proof='a'*64),'0')
        with self.db.packet():
            self.db.add_item('guest-A',163025,997,whole_stack=True)
            self.db.add_item('guest-A',163125,1)
        before=self.tally()
        save=self.save.read_bytes()
        after=before+Counter({163025:6,163125:6,98860:5,98865:5,'gem':3000,'gold':1000000})
        suffix='|'+str(after['gem'])+'|'+str(after['gold'])
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertCountEqual(list(pool.map(lambda _:self.submit(),range(6))),['8|1'+suffix]+['8|0'+suffix]*5)
        self.db._load()
        self.assertEqual(self.tally(),after)
        self.assertTrue(json.loads(self.receipt.read_text())[field_parcel.WINTER_STAMP])
        self.assertNotIn(self.proof.encode(),self.save.read_bytes())
        self.assertTrue(all(i['item_count']<=999 for i in self.db.get_player('guest-A')['inventory']))
        self.save.write_bytes(save)
        self.db._load()
        self.login('replacement-android')
        self.assertTrue(self.submit(profile='replacement-android').startswith('8|0|'))
        self.assertEqual(self.tally(),before)

    def test_full_bag_retry_and_open_all_22(self):
        with self.db.packet():
            p=self.db.get_player('guest-A')
            while len(p['inventory'])<p['inven_index']-3:
                self.db.add_item('guest-A',35015)
        before=self.tally()
        self.assertEqual(self.submit(),'3')
        self.assertEqual(self.tally(),before)
        self.assertNotIn(field_parcel.WINTER_STAMP,json.loads(self.receipt.read_text()))
        with self.db.packet():
            for _ in range(23):
                self.db.consume_item('guest-A',35015,1)
        self.assertTrue(self.submit().startswith('8|1|'))
        with (ROOT/'DB_Data/SystemData_Item.csv').open(encoding='utf-8-sig') as stream:
            rows={int(r['Index']):r for r in csv.DictReader(stream)}
        for key,count,grade,category in [(163025,6,26,'Weapon'),(163125,6,26,'Armor'),(98860,5,16,None),(98865,5,21,None)]:
            for _ in range(count):
                stack=next(i for i in self.inventory(self.c).values() if i['item_index']==key)
                item=self.send(self.c,80239,inven_sn=stack['inven_sn'],item_index=key)['get_item']
                result=rows[item['item_index']]
                self.assertEqual((result['Rarity'],int(result['Grade'])),('Normal',grade))
                self.assertIn(result['Category'],[category] if category else ['Weapon','Armor'])
            self.assertEqual(self.tally()[key],before[key])
        self.assertTrue(self.submit().startswith('8|0|'))

    def test_wallet_overflow_can_retry(self):
        self.db.set_currency('guest-A',gold=2147483647)
        before=self.tally()
        self.assertEqual(self.submit(),'9')
        self.assertEqual(before,self.tally())
        self.db.set_currency('guest-A',gold=0)
        self.assertTrue(self.submit().startswith('8|1|'))
