"""Daily draws, simultaneous milestones and paid fights that span an event change."""
import json
import os
from itertools import combinations
from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from expansion import festival as f
from test_server import EncryptedBMNet


class Rotation(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,IRE_FESTIVALS='1'))
        self.t=self.enterContext(patch.object(f.shop_clock,'elapsed',return_value=0))

    def test_six_card_decks_sparse_visits_reopen_and_rate(self):
        count=sum(f.double_day(str(seed),day) for seed in range(100) for day in range(1000))
        self.assertTrue(19500<count<20500,count)
        self.assertTrue(any(f.double_day('s',i) and f.double_day('s',i+1) for i in range(300)))
        def fresh():
            return {'character_sn':1,f.KEY:dict(seed='schedule',start=0,period=86400,cycle=-1)}
        p,sparse=fresh(),fresh()
        cards=[]
        previous=set()
        pairs=set()
        for day in range(1000):
            double=f.double_day('schedule',day)
            for second in (0,43199,43200,86399):
                self.t.return_value=day*86400+second
                left=f.sync(p)
                state=p[f.KEY]
                self.assertEqual((left,state['other']>=0),(86400-second,double))
                self.assertEqual(state['bonus'],f.pick('schedule',day,14))
                current=[state['theme']]+([state['other']] if double else [])
                if second==0:
                    self.assertEqual(len(current),len(set(current)))
                    self.assertTrue(previous.isdisjoint(current))
                    previous=set(current)
                    if double:pairs.add(tuple(sorted(current)))
                    cards+=current
                self.assertEqual(state['drawn'],len(cards))
                self.assertEqual(current,cards[-len(current):])
                if day%13==0 and second==(0 if day%2 else 86399):
                    self.assertEqual(f.sync(sparse),left)
                    self.assertEqual(p,sparse)
                    sparse=json.loads(json.dumps(sparse))
                    self.assertEqual(f.sync(sparse),left)
                    self.assertEqual(p,sparse)
        self.assertEqual(len(pairs),15)
        for n in range(0,len(cards)-5,6):
            self.assertEqual(sorted(cards[n:n+6]),list(range(6)))

    def test_upgrade_keeps_live_day_and_legacy_fight(self):
        with patch.object(f,'double_day',return_value=True):
            self.t.return_value=86399
            p={'character_sn':1,f.KEY:dict(seed='old',start=0,period=86400,cycle=0,
                theme=0,bonus=0,wins=9,spent=1700)}
            self.assertEqual(f.sync(p),1)
            self.assertEqual(p[f.KEY]['other'],-1)
            self.assertEqual(f.victory(p,dict(cycle=0,theme=0,bonus=0,wins=9)),[(98791,10)])
            self.assertEqual((p[f.KEY]['wins'],p[f.KEY]['spent'],len(p['posts'])),(10,1700,1))
            self.t.return_value+=1
            self.assertEqual(f.sync(p),86400)
            self.assertGreaterEqual(p[f.KEY]['other'],0)
            self.assertEqual((p[f.KEY]['wins'],p[f.KEY]['spent']),(0,0))

    def test_no_midday_reset_or_double_rebate(self):
        with patch.object(f,'double_day',return_value=True):
            p={'character_sn':1}
            self.assertEqual(f.sync(p),86400)
            p[f.KEY].update(bonus=0,wins=7)
            f.debit(p,1900)
            self.t.return_value=43200
            self.assertEqual(f.sync(p),43200)
            state=p[f.KEY]
            self.assertEqual((state['wins'],state['bonus'],state['spent']),(7,0,1900))
            f.debit(p,100)
            self.t.return_value=86399
            f.sync(p)
            self.assertEqual((state['wins'],state['spent']),(7,2000))
            f.debit(p,2000)
            self.assertEqual([post['gem'] for post in p['posts']],[600])


class CombinedBattle(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_FESTIVALS='1',IRE_SOLO='1',IRE_EDITION_SOLO='1'))
        self.clock=self.enterContext(patch.object(f.shop_clock,'elapsed',return_value=1800000000))
        self.enterContext(patch.object(f,'double_day',return_value=True))
        self.c=self.create()
        self.db.set_currency('guest-A',bone=20000,gem=50000)
        with self.db.packet():
            self.db.get_player('guest-A')['quests']['cleared_map'].update({'20001:1':True,'20014:1':True,'20032:1':True,'20051:1':True,'20063:6':True})
        first=self.send(self.c,82507)
        self.assertGreaterEqual(first['ire_other'],0)
        self.assertEqual(first['event_remind_sec'],86400)
        self.assertNotEqual(first['ire_theme'],first['ire_other'])

    def test_all_pairs_pay_once_without_multiplying_promotion(self):
        with self.db.packet():
            p=self.db.get_player('guest-A')
            for pair in combinations(range(6),2):
                p['posts']=[]
                p[f.KEY].update(theme=pair[0],other=pair[1],bonus=2,wins=0)
                for n in range(1,16):
                    p['battle']={'mode':'boss'}
                    f.snapshot(p)
                    reward=f.victory(p,f.run(p),dict(index=176000,boss_level=1))
                    self.assertEqual(p[f.KEY]['wins'],n)
                    self.assertEqual(reward.count((164001,1)),1)
                    self.assertEqual(reward.count((98791,10)),int(0 in pair))
                    self.assertEqual(reward.count((98790,10)),int(1 in pair))
                    self.assertEqual(sum(item in (97600,97601,97602) for item,_ in reward),
                                     int(2 in pair and n%5==0))
                    expected=Counter({f.THEMES[i]:len(f.GIFTS[i]) for i in pair if n>=(10 if i in (0,2) else 5)})
                    self.assertEqual(Counter(x['title'] for x in p['posts']),expected)
            p.pop('battle',None)

    def test_reload_paid_world_boss_across_double_day(self):
        c=self.c
        with self.db.packet():
            self.db.get_player('guest-A')[f.KEY].update(theme=0,other=2,bonus=2,wins=9)
        self.clock.return_value+=86399
        self.assertEqual(self.send(c,82507)['event_remind_sec'],1)
        self.send(c,82704,boss_index=176000,boss_grade=1)
        self.db._load()
        c,_=self.login('guest-A')
        self.clock.return_value+=1
        second=self.send(c,82507)
        self.assertEqual((second['event_remind_sec'],second['ire_wins']),(86400,0))
        items=self.send(c,82710)['get_quest_Items']
        self.assertIn((98791,10),[(x['item_index'],x['item_count']) for x in items])
        self.assertEqual(sum(x['item_count'] for x in items if x['item_index']==164001),1)
        self.assert_rejected(c,82710,9997)
        self.assertEqual(self.send(c,82507)['ire_wins'],0)
        self.assertCountEqual([m['title'] for m in self.db.get_player('guest-A')['posts']
                               if m['title'] in f.THEMES],['Halloween','Christmas'])

    def test_two_active_rift_rewards_share_one_win(self):
        with self.db.packet():
            self.db.get_player('guest-A')[f.KEY].update(theme=1,other=0,bonus=9,wins=9)
        camp=self.send(self.c,82507)
        self.assertEqual((camp['ire_theme'],camp['ire_other'],camp['ire_wins']),(1,0,9))
        self.send(self.c,82005,crack_index=175000,is_gem=True)
        self.send(self.c,82009,crack_index=175000,crack_level=1)
        result=self.send(self.c,82015)
        items=[(i['item_index'],i['item_count']) for i in result['get_quest_Items']]
        self.assertEqual(items.count((98791,10)),1)
        self.assertEqual(items.count((98790,10)),1)
        self.assert_rejected(self.c,82015,9997)
        self.assertEqual(self.send(self.c,82507)['ire_wins'],10)
