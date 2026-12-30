"""Grade twelve, manual rewards, Echo and the save transaction."""
from collections import Counter
from copy import deepcopy
from unittest.mock import patch
import test_edition84
from replay import ROOT

CARD = 176080


class Hunter(test_edition84.EncryptedBMNet):
    # Share the same high-level account and Echo client as the replay tests.
    player = test_edition84.EchoReplay.player
    items = test_edition84.EchoReplay.items
    packet = test_edition84.EchoReplay.packet
    post = test_edition84.EchoReplay.post
    view = test_edition84.EchoReplay.view
    order = test_edition84.EchoReplay.order
    play = test_edition84.EchoReplay.play

    def setUp(self):
        super().setUp()
        import os
        self.enterContext(patch.dict(os.environ, IRE_SOLO='1',IRE_EDITION_SOLO='1',IRE_FESTIVALS='0'))
        self.c=self.create()
        from expansion import echo
        self.e=echo
        with self.db.packet():
            p=self.player()
            self.sn=p['character_sn']
            p['quests']['cleared_map']={f'{i}:{l}':True for i in range(20000,20064) for l in range(1,7)}
            p['currency'].update(gem=5000,bone=10000)
            p['inven_index']=500
            p['world_bosses']={str(CARD):dict(index=CARD,grade=12,top=12,clear_count=0,
                tries=0,active=False,last_open=0,cleared=list(range(1,12)))}
        self.enterContext(patch.object(echo.work,'_eco_now',return_value=20500*86400+43200))

    def start(self,grade=12):
        return self.send(self.c,82704,boss_index=CARD,boss_grade=grade)

    def prize(self):
        return [p for p in self.player().get('posts',[]) if p['title']=='The First Hunter']

    def state(self):
        return self.player()['world_bosses'][str(CARD)]

    def win(self):
        response=self.send(self.c,82710,items_drop=[])
        self.assertEqual((response['reward_gold'],response['reward_exp']),(500000,150000))
        items=Counter()
        for r in response['get_quest_Items']:
            items[r['item_index']]+=r['item_count']
        self.assertEqual([items[i] for i in (97203,97755,97756)],[5,10,5])
        self.assertGreaterEqual(items[96200],30)

    def test_loss_resume_double_report_and_mail(self):
        self.start()
        self.send(self.c,82708)
        self.assertFalse(self.prize())
        first=self.start()
        self.db._load()
        self.assertEqual(first['boss_data'],self.start()['boss_data'])
        self.assert_rejected(self.c,82710,306,items_drop=[dict(item_index=97756,item_count=300)])
        self.win()
        self.assert_rejected(self.c,82710,9997,items_drop=[])
        self.db._load()
        self.assertTrue(self.state()['hunter_trophy'])
        self.assertEqual(len(self.prize()),2)
        cards={v['post_sn']:v for v in self.send(self.c,80701)['post_list']}
        ids=[r['post_sn'] for r in self.prize()]
        self.assertEqual([(cards[x]['attach_type'],cards[x]['attach_item_count']) for x in ids],[(2,1000),(4,50)])
        self.assertEqual(cards[ids[1]]['attach_item_index'],97756)
        before=self.player()['currency']['gem']
        for _ in range(2):
            self.send(self.c,80703,post_sn_list=ids)
            self.db._load()
            self.assertEqual(self.player()['currency']['gem'],before+1000)
            self.assertEqual(self.items(97756),55)
        self.start()
        self.win()
        self.assertEqual(self.items(97756),60)
        self.assertEqual(len(self.prize()),2)

    def test_cleared_save_echo_and_demotion(self):
        # Old grade-12 victories allow Echo but cannot mint a trophy.
        with self.db.packet():
            self.state()['cleared'].append(12)
        self.play()
        before=self.player()['currency']['gold']
        req=self.order(3,CARD,12,n=2)
        result=self.post(req)
        self.assertEqual(result[0:1],['R'],result)
        self.assertEqual(self.post(req)[:14],result[:14])
        self.assertGreaterEqual(self.player()['currency']['gold']-before,1000000)
        self.assertEqual(self.items(97756),10)
        self.assertEqual(self.items(97755),20)
        self.assertEqual(self.items(97203),10)
        self.assertFalse(self.prize())
        self.start()
        self.win()
        self.assertEqual(len(self.prize()),2)
        self.assert_rejected(self.c,82704,403,boss_index=CARD,boss_grade=12)
        self.send(self.c,82702,boss_index=CARD)
        self.start(11)
        r=self.send(self.c,82710,items_drop=[])
        self.assertEqual(r['reward_gold'],204000)
        self.assertEqual(self.items(97756),15)
        self.start()
        self.win()
        self.assertEqual(len(self.prize()),2)
        self.assertEqual(self.items(97756),20)

    def test_full_echo_inventory_and_stacked_materials(self):
        self.play()
        with self.db.packet():
            self.state()['cleared'].append(12)
            self.db.add_item('guest-A',97756,998)
            self.player()['inven_index']=60
            while len(self.player()['inventory'])<60:
                self.db.add_item('guest-A',45005)
        req=self.order(3,CARD,12)
        before=deepcopy(self.state())
        funds=self.player()['currency'].copy()
        test_edition84.EchoReplay.reject(self,req)
        self.assertEqual(self.state(),before)
        self.assertEqual(self.player()['currency'],funds)
        self.assertEqual(self.items(97756),998)
        with self.db.packet():self.player()['inven_index']=500
        self.start()
        self.win()
        self.assertEqual(self.items(97756),1003)
        self.assertTrue(all(r['item_count']<=999 for r in self.player()['inventory'] if r['item_index']==97756))

    def test_fixed_boss_peak_and_codex(self):
        from expansion import gauntlet,balance87
        from test_exp_balance import rows
        mobs={int(m['Index']):m for m in rows('Monster')}
        boss=mobs[182912]
        hp,power,weak,strong,meter,status=gauntlet.CURVE[-1]
        self.assertEqual([int(boss[k]) for k in ('MaxHP','Level','Stability','GroggyResist')],[6250000,216,104000,3750000])
        self.assertEqual([int(boss[k]) for k in balance87.CHANNELS],[71000,71000,71000,27000,32000])
        self.assertLess(hp,int(boss['MaxHP']))
        self.assertLess(meter,int(boss['Stability']))
        self.assertLess(status,int(boss['ExplosionResist']))
        self.assertLess(strong,int(boss['DefensePower']))
        self.assertLess(weak,int(boss['ElectronicResist']))
        self.assertGreater(90000,power)
        for q in rows('Quest'):
            key=int(q['Index'])
            if q['QuestType'] not in ('WorldBoss','TimeSpaceCrack'):continue
            if key==CARD and q['QuestLevel']=='12':
                self.assertEqual(int(q['LimitTime']),720)
                continue
            self.assertLess(int(q['Gold'])*(8 if key<176000 else 4),500000)
            self.assertLess(int(q['EXP'])*(4 if key<176000 else 2),150000)
            other=mobs[int(q['Monsters'].split(',')[0])]
            self.assertLess(int(other['AttackPower'])+int(other['ElementPower']),90000)
        self.assertEqual(int(boss['AttackPower'])+int(boss['ElementPower']),90000)
        guide=(ROOT/'expansion/FieldNotes.cs').read_text()
        self.assertIn('500,000 gold and 150,000 XP',guide)
        self.assertIn('1,000 gems and 50 Memory VII',guide)
