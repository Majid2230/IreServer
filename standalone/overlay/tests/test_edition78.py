"""Daily rotation, live save upgrades and the two revised seasonal rewards."""
import csv
from copy import deepcopy
import os
import unittest
from unittest.mock import patch

from expansion import festival as f
from replay import ROOT
from test_server import EncryptedBMNet


class DailyRotation(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(f,'double_day',return_value=False))

    def test_calendar_upgrade_keeps_progress_and_never_extends(self):
        self.assertEqual((len(f.THEMES),len(f.BONUSES),f.PERIOD),(6,14,86400))
        now=1800000000
        with patch.dict(os.environ, IRE_FESTIVALS='1'),patch.object(f.shop_clock,'elapsed') as clock:
            for old_cycle in (0,1,5,6,14,83):
                for left in (1,99,80000,86400,86401,319999,345600):
                    clock.return_value=now
                    state=dict(seed='actual',cycle=old_cycle,theme=f.pick('actual',old_cycle,6),
                               bonus=f.pick('actual',old_cycle,14),wins=9,spent=1800,view=0,
                               start=now+left-345600*(old_cycle+1))
                    p={'character_sn':1,f.KEY:deepcopy(state),'battle':{f.KEY:dict(cycle=old_cycle,theme=state['theme'],bonus=state['bonus'],wins=8)}}
                    paid=deepcopy(p['battle'])
                    expected=min(86400,left)
                    self.assertEqual(f.sync(p),expected)
                    self.assertEqual(f.sync(p),expected)
                    for k in ('cycle','theme','bonus','wins','spent','view','seed'):
                        self.assertEqual(p[f.KEY][k],state[k])
                    clock.return_value=now+expected-1
                    self.assertEqual(f.sync(p),1)
                    clock.return_value+=1
                    self.assertEqual(f.sync(p),86400)
                    self.assertEqual(p[f.KEY]['cycle'],old_cycle+1)
                    self.assertNotEqual(p[f.KEY]['theme'],state['theme'])
                    self.assertNotEqual(p[f.KEY]['bonus'],state['bonus'])
                    self.assertEqual((p[f.KEY]['wins'],p[f.KEY]['spent']),(0,0))
                    self.assertEqual(p['battle'],paid)

    def test_expired_old_calendar_and_long_gaps(self):
        with patch.dict(os.environ, IRE_FESTIVALS='1'),patch.object(f.shop_clock,'elapsed') as clock:
            p={'character_sn':1,f.KEY:dict(seed='old',cycle=0,start=0,theme=2,bonus=0,wins=9,spent=1950)}
            clock.return_value=3*345600+100
            self.assertEqual(f.sync(p),86400)
            self.assertEqual((p[f.KEY]['cycle'],p[f.KEY]['wins'],p[f.KEY]['spent']),(3,0,0))
            clock.return_value+=130*86400+10
            self.assertEqual(f.sync(p),86390)
            self.assertEqual(p[f.KEY]['cycle'],133)
            self.assertNotIn('posts',p)


class DailyGifts(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(f,'double_day',return_value=False))
        self.enterContext(patch.dict(os.environ,IRE_FESTIVALS='1',IRE_SOLO='1',IRE_EDITION_SOLO='1'))
        self.clock=self.enterContext(patch.object(f.shop_clock,'elapsed',return_value=1800000000))
        self.c=self.create()
        self.db.set_currency('guest-A',gold=5000000,gem=50000,bone=20000)
        with self.db.packet():
            self.player()['quests']['cleared_map'].update({'20001:1':True,'20014:1':True,'20032:1':True,'20051:1':True,'20063:6':True})
        self.send(self.c,82507)

    def player(self):
        return self.db.get_player("guest-A")

    def select(self,theme,wins):
        with self.db.packet():
            self.player()[f.KEY].update(theme=theme,bonus=3,wins=wins)
        info=self.send(self.c,82507)
        self.assertEqual((info['ire_theme'],info['ire_wins'],info['event_remind_sec']),(theme,wins,86400))

    def win(self):
        grade=self.send(self.c,82700,boss_index=176000)['boss_grade']
        self.send(self.c,82704,boss_index=176000,boss_grade=grade)
        return self.send(self.c,82710)['get_quest_Items']

    def posts(self,theme):
        return [m for m in self.send(self.c,80701)['post_list'] if m['target_character_name']==f.THEMES[theme]]

    def items(self):
        with (ROOT/'DB_Data/SystemData_Item.csv').open(encoding='utf-8-sig') as stream:
            return {int(row['Index']):row for row in csv.DictReader(stream)}

    def test_new_year_300k_and_one_normal_box_survive_rotation(self):
        self.select(3,3)
        self.win()
        self.assertEqual(self.posts(3),[])
        self.win()
        self.win()
        self.db._load()
        self.clock.return_value+=86400
        self.send(self.c,82507)
        gifts=self.posts(3)
        self.assertCountEqual([(m['attach_type'],m['attach_item_index'],m['attach_item_count']) for m in gifts],
                              [(1,0,300000),(4,f.NEW_YEAR_BOX,1)])
        gold=self.player()['currency']['gold']
        gems=self.player()['currency']['gem']
        for m in gifts:
            self.send(self.c,80703,post_sn=m['post_sn'])
            self.assertEqual(self.send(self.c,80703,post_sn=m['post_sn'])['item_list'],[])
        self.assertEqual(self.player()['currency']['gold'],gold+300000)
        self.assertEqual(self.player()['currency']['gem'],gems)
        self.assertEqual(self.posts(3),[])
        slot,=[i for i in self.inventory(self.c).values() if i['item_index']==f.NEW_YEAR_BOX]
        self.assertEqual(slot['item_count'],1)
        reward=self.send(self.c,80239,inven_sn=slot['inven_sn'],item_index=f.NEW_YEAR_BOX)['get_item']
        row=self.items()[reward['item_index']]
        self.assertEqual((row['Rarity'],row['Grade']),('Normal','26'))

    def test_new_year_every_possible_outcome_and_legacy_box(self):
        from WorldUtilities.item_handler_boxes import pools
        from WorldUtilities.item_handler import ITEM_CSV
        boxes,shop=pools(ITEM_CSV)
        rows=self.items()
        self.assertNotIn(f.NEW_YEAR_BOX,shop)
        self.assertEqual([w for w,_ in boxes[164034]],[970,30])
        self.assertEqual([w for w,_ in boxes[f.NEW_YEAR_BOX]],[1000])
        eligible=boxes[f.NEW_YEAR_BOX][0][1]
        self.assertEqual(len(eligible),125)
        self.assertEqual(set(eligible),set(boxes[164034][0][1]))
        self.assertEqual({rows[i]['Category'] for i in eligible},{'Weapon','Armor'})
        self.assertEqual({(rows[i]['Rarity'],rows[i]['Grade']) for i in eligible},{('Normal','26')})
        self.assertEqual({rows[i]['Rarity'] for i in boxes[164034][1][1]},{'Normal','OtherWorldly','Hero'})

    def test_christmas_offerings_and_memory_to_otherworldly(self):
        # Isolate the Christmas guarantee from the independent random Klaus roll.
        self.enterContext(patch('expansion.rifts.klaus_bonus',return_value=None))
        self.select(2,0)
        self.db.add_item('guest-A',97751,40)  # 30 in the update, 30 from Christmas
        received=[]
        for n in range(1,16):
            drops=self.win()
            received.extend([n for r in drops if r['item_index'] in (97600,97601,97602)])
            self.assertEqual(len(self.posts(2)),int(n>=10))
        self.assertEqual(received,[5,10,15])
        post,=self.posts(2)
        self.assertEqual((post['attach_item_index'],post['attach_item_count']),(97751,30))
        self.send(self.c,80703,post_sn=post['post_sn'])
        self.db._load()
        stack,=[r for r in self.inventory(self.c).values() if r['item_index']==97751]
        self.assertEqual(stack['item_count'],100)
        relic=self.send(self.c,82325,compose_main=dict(stack,item_count=1),compose_sub=[],
                        compose_material=[dict(stack,item_count=99)])['compose_result']
        self.assertEqual(relic['item_index'],97761)
        blue=self.send(self.c,80239,inven_sn=relic['inven_sn'],item_index=97761)['get_item']
        self.assertEqual(self.items()[blue['item_index']]['Rarity'],'OtherWorldly')
