"""Exercise the offline calendar and real reward handlers on disposable saves."""
import csv
import os
import unittest
from unittest.mock import patch
from test_server import EncryptedBMNet
from expansion import festival as f
from replay import ROOT


class Rotation(unittest.TestCase):
    def test_many_decks_including_boundaries_and_long_gaps(self):
        for size in (6,14):
            for seed in range(16):
                series=[f.pick(seed,n,size) for n in range(size*12)]
                for i in range(0,len(series),size):
                    self.assertEqual(sorted(series[i:i+size]),list(range(size)))
                self.assertTrue(all(a!=b for a,b in zip(series,series[1:])))
        with patch.object(f,'double_day',return_value=False),patch.dict(os.environ,IRE_FESTIVALS='1'),patch.object(f.shop_clock,'elapsed') as t:
            p={'character_sn':101}
            for sec in (0,1,59,f.PERIOD-1,f.PERIOD,f.PERIOD+1,f.PERIOD*99999+2):
                t.return_value=sec
                self.assertEqual(f.sync(p),f.PERIOD-sec%f.PERIOD)
                self.assertEqual(p[f.KEY]['cycle'],sec//f.PERIOD)
            t.return_value=1
            f.sync(p)
            self.assertEqual(p[f.KEY]['cycle'],99999)

    def test_all_rows(self):
        with patch.dict(os.environ,IRE_FESTIVALS='1'):
            with (ROOT/'DB_Data/SystemData_Quest.csv').open(encoding='utf-8-sig') as src:
                count=0
                for r in csv.DictReader(src):
                    kinds=['Normal','WorldBoss','TimeSpaceCrack','Dungeon']
                    if r['QuestType'] not in kinds:continue
                    n=kinds.index(r['QuestType'])
                    row={k:int(r[v]) for k,v in zip(('exp','gold','event_exp','event_gold'),('EXP','Gold','EventExp','EventGold'))}
                    for b in range(14):
                        actual=f.rewards({'battle':{'mode':f.MODES[n],f.KEY:{'bonus':b}}},row)
                        self.assertEqual(actual['exp'],row['event_exp' if b==3+n else 'exp'])
                        self.assertEqual(actual['gold'],row['event_gold' if b==7+n else 'gold'])
                    count+=1
                self.assertEqual(count,819+27)
            with (ROOT/'DB_Data/SystemData_WorldBoss.csv').open(encoding='utf-8-sig') as src:
                for r in csv.DictReader(src):
                    row={'start_price':int(r['StartPrice']),'event_start_price':int(r['EventStartPrice'])}
                    self.assertEqual(f.fee({f.KEY:{'bonus':1}},row),(row['start_price']+1)//2)
            with (ROOT/'DB_Data/SystemData_PremiumShop.csv').open(encoding='utf-8-sig') as src:
                for r in csv.DictReader(src):
                    if r['Category'] not in f.SALES:continue
                    b,pct=f.SALES[r['Category']]
                    base=round(float(r['BuyPrice']))
                    row=dict(category=r['Category'],price=base,final_price=base,currency=r['BuyType'].lower())
                    actual=f.quote({f.KEY:{'bonus':b}},row)
                    if r['BuyType']=='Pay':
                        self.assertIs(actual,row)
                    else:
                        self.assertEqual(actual['final_price'],int(float(r['EventBuyPrice'])))
                        self.assertEqual(actual['final_price'],(base*pct+50)//100)


class Calendar(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(f,'double_day',return_value=False))
        self.enterContext(patch.dict(os.environ,IRE_FESTIVALS='1',IRE_SOLO='1',IRE_EDITION_SOLO='1'))
        self.clock=self.enterContext(patch.object(f.shop_clock,'elapsed',return_value=1800000000))
        self.c=self.create()
        self.db.set_currency('guest-A',gold=9999999,gem=50000,bone=20000,mileage=100000)
        with self.db.packet():
            self.p()['quests']['cleared_map'].update({'20001:1':True,'20014:1':True,'20032:1':True,'20051:1':True,'20063:6':True})
        self.send(self.c,82507)

    def p(self):
        return self.db.get_player('guest-A')

    def set(self,theme,bonus,wins=0):
        with self.db.packet():
            self.p()[f.KEY].update(theme=theme,bonus=bonus,wins=wins,spent=0)
        camp=self.send(self.c,82507)
        self.assertEqual((camp['event_status'],camp['ire_theme'],camp['event_type'],camp['ire_wins']),(1,theme,bonus,wins))

    def start(self):
        return self.send(self.c,82704,boss_index=176000,boss_grade=1)

    def rift(self):
        self.send(self.c,82005,crack_index=175000,is_gem=True)
        self.send(self.c,82009,crack_index=175000,crack_level=1)
        return self.send(self.c,82015)

    def test_reload_boundary_and_saved_attempt(self):
        self.set(0,1,9)
        start=self.send(self.c,82507)
        self.assertEqual(start['event_remind_sec'],86400)
        self.db._load()
        self.c,_=self.login('guest-A')
        self.clock.return_value+=86399
        self.assertEqual(self.send(self.c,82507)['event_remind_sec'],1)
        self.assertEqual(self.start()['remain_bone'],19996)
        self.clock.return_value+=1
        result=self.send(self.c,82710)
        self.assertIn((98791,10),[(i['item_index'],i['item_count']) for i in result['get_quest_Items']])
        self.assertEqual(self.p()[f.KEY]['wins'],0)
        camp=self.send(self.c,82507)
        self.assertEqual(camp['event_remind_sec'],86400)
        self.assertEqual(len([m for m in self.p()['posts'] if m['title']=='Halloween']),1)
        self.assert_rejected(self.c,82710,9997)
        self.assertEqual(self.send(self.c,82501)['event_type'],camp['event_type'])

    def test_tokens_compose_and_appraise(self):
        for theme,token,box in ((0,98791,160101),(1,98790,160100)):
            self.set(theme,2)
            self.start()
            win=self.send(self.c,82710)
            counts={r['item_index']:r['item_count'] for r in win['get_quest_Items']}
            self.assertEqual((counts[token],counts[164001]),(10,1))
            res=self.rift()
            self.assertTrue(any(i['item_index']==token and i['item_count']==10 for i in res['get_quest_Items']))
            self.assert_rejected(self.c,82015,9997)
            stack=self.db.add_item('guest-A',token,80)
            self.assertEqual(stack['item_count'],100)
            made=self.send(self.c,82325,compose_main=dict(stack,item_count=1),compose_sub=[],
                           compose_material=[dict(stack,item_count=99)])['compose_result']
            self.assertEqual(made['item_index'],box)
            self.assertGreater(self.send(self.c,80239,inven_sn=made['inven_sn'],item_index=box)['get_item']['item_index'],0)

    def test_seasonal_milestones_and_claim(self):
        for theme in (2,3,4,5):
            target=10 if theme==2 else 5
            self.set(theme,3,target-1)
            win=self.rift()
            if theme==2:
                self.assertTrue(any(i['item_index'] in (97600,97601,97602) for i in win['get_quest_Items']))
            self.rift()
            posts=[i for i in self.send(self.c,80701)['post_list'] if i['target_character_name']==f.THEMES[theme]]
            self.assertEqual(sorted((i['attach_item_index'],i['attach_item_count']) for i in posts),sorted(f.GIFTS[theme]))
            for post in posts:
                self.send(self.c,80703,post_sn=post['post_sn'])
                self.assertEqual(self.send(self.c,80703,post_sn=post['post_sn'])['item_list'],[])

    def test_rebate_direct_debit_rollback_and_no_double_credit(self):
        self.set(1,0)
        self.send(self.c,80235,inven_sn=1)
        self.assertEqual(self.p()[f.KEY]['spent'],30)
        self.send(self.c,80803,index=125610)
        self.assertEqual(self.p()[f.KEY]['spent'],530)
        with self.assertRaises(ValueError):
            with self.db.packet():
                self.db.adjust_currency("guest-A",gem=-2000)
                raise ValueError("rejected purchase")
        self.assertEqual(self.p()[f.KEY]['spent'],530)
        self.assertFalse(any(m['title']=='Gem rebate' for m in self.p()['posts']))
        with self.db.packet():
            self.db.adjust_currency('guest-A',gem=-1470)
            self.db.adjust_currency('guest-A',gem=2300)
        self.assertEqual(self.p()[f.KEY]['spent'],2000)
        self.assertEqual(len([m for m in self.p()['posts'] if m['title']=='Gem rebate']),1)

    def test_shop_rebate_and_stale_quote(self):
        self.set(1,0)
        for i in range(5):
            self.send(self.c,80803,index=125610)
        camp=self.send(self.c,82507)
        self.assertEqual(camp['ire_spent'],2000)
        posts=[i for i in self.send(self.c,80701)['post_list'] if i['target_character_name']=='Gem rebate']
        self.assertEqual([i['attach_item_count'] for i in posts],[600])
        old=self.db.get_currency('guest-A')['gem']
        self.send(self.c,80703,post_sn=posts[0]['post_sn'])
        self.assertEqual(self.db.get_currency('guest-A')['gem'],old+600)
        for b,item,cur,price in ((13,129061,'mileage',7500),(12,126320,'gem',1400),(11,125610,'gem',400)):
            self.set(4,b)
            before=self.db.get_currency('guest-A')[cur]
            self.send(self.c,80803,index=item)
            self.assertEqual(before-self.db.get_currency('guest-A')[cur],price)
        with self.db.packet():self.p()[f.KEY]['bonus']=4
        self.assert_rejected(self.c,80803,9995,index=125610)

    def test_no_loss_or_bridge_replay_credit(self):
        self.set(0,4)
        self.start()
        self.send(self.c,82708)
        self.assertEqual(self.p()[f.KEY]['wins'],0)
        self.send(self.c,83101)
        level=self.p()['despair']['league']
        self.send(self.c,83103,despair_index=270001,despair_lev=level)
        self.send(self.c,83105,despair_index=270001,despair_level=level,clear_rank=1)
        self.assertEqual(self.p()[f.KEY]['wins'],1)
        self.assertEqual(sum(i['item_count'] for i in self.inventory(self.c).values() if i['item_index']==98791),10)
        self.assert_rejected(self.c,83105,9997,despair_index=270001,despair_level=level,clear_rank=1)

    def test_world_and_rift_event_settlement(self):
        from QuestsHandlers.quests_handler import quests
        for b in (4,8,5,9):
            self.set(1,b)
            if b in (4,8):
                self.start()
                win=self.send(self.c,82710)
                q=quests.get_exact(176000,1)
            else:
                win=self.rift()
                q=quests.get_exact(175000,1)
            self.assertEqual(win['reward_exp'],2*q['event_exp' if b<7 else 'exp'])
            self.assertEqual(win['reward_gold'],4*q['event_gold' if b>=7 else 'gold'])

    def test_campaign_and_lost_corridor(self):
        from QuestsHandlers.quests_handler import quests
        from QuestsHandlers.otherquests_handler import dungeons
        from QuestsHandlers.encounters import level_rewards
        for b in (3,7,6,10):
            self.set(1,b)
            if b in (3,7):
                self.send(self.c,80407,quest_index=20001,quest_level=1)
                row=quests.get_exact(20001,1)
                clear=(80403,dict(quest=[True]*3))
            else:
                grade=(self.p()['character_level']-1)//6+1
                self.send(self.c,82812,dungeon_index=215001,dungeon_lev=grade,buy_type='Gem')
                row=quests.get_exact(dungeons.get(215001)['quest_indices'][0],grade)
                clear=(82814,dict(dungeon_index=215001,dungeon_level=grade))
            p=self.p()
            expected=level_rewards({'character_level':p['character_level']},
                dict(row,exp=row['event_exp' if b<7 else 'exp'],gold=row['event_gold' if b>=7 else 'gold']))
            win=self.send(self.c,clear[0],**clear[1])
            self.assertEqual((win['reward_exp'],win['reward_gold']),(expected[0]*2,expected[1]*4))
            self.assertEqual(self.p()[f.KEY]['wins'],0)
