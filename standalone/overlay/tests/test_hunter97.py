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

    @staticmethod
    def shard_catalog():
        from test_exp_balance import rows
        return {int(r['Index']):(r['Rarity'],int(r['Grade'])) for r in rows('Item')
                if r['Category']=='Shard'}

    def test_shard_grade_odds_and_every_possible_skill(self):
        from expansion import balance87
        from WorldUtilities import item_handler as inv
        from WorldUtilities.item_handler_boxes import pools
        catalog=self.shard_catalog()
        types=[('Normal',g) for g in (15,20,25,30)]+[('OtherWorldly',30)]
        expected=[(80,20,0,0,0)]*4+[(40,50,10,0,0)]*2+[(0,70,25,5,0),(0,40,45,13,2)]
        guide=(ROOT/'expansion/FieldNotes.cs').read_text()
        self.assertIn('ShardRanks={"B","A","S","S+","OW"}',guide)
        for grade, odds in enumerate(expected,5):
            self.assertIn('new[]{'+','.join(map(str,odds))+'}',guide)
            with self.subTest(grade=grade), patch.object(balance87,'randbelow',side_effect=range(100)) as dice:
                counts=Counter()
                for _ in range(100):
                    awards=balance87.victory({}, {}, grade, True)
                    (idx,n),=[entry for entry in awards if entry[0] in catalog]
                    self.assertEqual(n,1)
                    counts[catalog[idx]]+=1
                self.assertEqual(counts,Counter(dict(zip(types,odds))))
                self.assertEqual(dice.call_count,100)
                self.assertTrue(all(c.args==(100,) for c in dice.call_args_list))
        # Inspect every eligible item, including the separate Normal and OW S+ pools.
        boxes,_=pools(inv.ITEM_CSV)
        for key,kind in zip((163310,163315,163320,163326,3220003),types):
            (weight,ids),=boxes[key]
            self.assertEqual(weight,1000)
            self.assertCountEqual(ids,[i for i,v in catalog.items() if v==kind])
            self.assertTrue(all(inv.item_type_num_for_index(i) in (400,401,402) for i in ids))

    def test_shard_uses_paid_grade_once_after_resume(self):
        from expansion import balance87
        catalog=self.shard_catalog()
        with self.db.packet():
            self.state().update(grade=1,top=1,cleared=[])
        for grade in range(1,13):
            with self.subTest(grade=grade), patch.object(balance87,'randbelow',return_value=99) as dice:
                self.start(grade)
                self.send(self.c,82708)
                self.start(grade)
                self.db._load()
                self.start(grade)
                self.assert_rejected(self.c,82710,306,items_drop=[dict(item_index=99011,item_count=1)])
                dice.assert_not_called()
                before=Counter({i:self.items(i) for i in catalog})
                result=self.send(self.c,82710,items_drop=[])
                self.assert_rejected(self.c,82710,9997,items_drop=[])
                self.db._load()
                shards=[i for i in result['get_quest_Items'] if i['item_index'] in catalog]
                self.assertEqual(len(shards),int(grade>=5))
                if grade>=5:
                    dice.assert_called_once_with(100)
                    shard=shards[0]
                    self.assertIn(shard['item_type'],(400,401,402))
                    self.assertEqual(shard['item_count'],1)
                    kind=('Normal',20) if grade<=8 else ('Normal',25) if grade<=10 else (
                        'Normal' if grade==11 else 'OtherWorldly',30)
                    self.assertEqual(catalog[shard['item_index']],kind)
                    before[shard['item_index']]+=1
                else:
                    dice.assert_not_called()
                self.assertEqual(before,Counter({i:self.items(i) for i in catalog}))

    def test_shard_echo_batch_same_odds_and_no_duplicate_credit(self):
        from expansion import balance87
        catalog=self.shard_catalog()
        self.play()
        with self.db.packet():
            self.state()['cleared'].append(12)
        req=self.order(3,CARD,12,n=3)
        before={i:self.items(i) for i in catalog}
        with patch.object(balance87,'randbelow',side_effect=(39,97,98)) as dice:
            result=self.post(req)
            self.assertEqual(result[0],'R',result)
            self.db._load()
            self.assertEqual(self.post(req)[:14],result[:14])
            self.assertEqual(dice.call_count,3)
        receipt={int(i):int(n) for i,n in (pair.split(':') for pair in result[8].split(','))}
        self.assertEqual(Counter(catalog[i] for i in receipt if i in catalog),
                         Counter([('Normal',20),('Normal',30),('OtherWorldly',30)]))
        for i in catalog:
            self.assertEqual(self.items(i)-before[i],receipt.get(i,0))
        self.assertFalse(self.prize())
        self.assertEqual(self.state()['clear_count'],3)
        self.assert_rejected(self.c,82704,403,boss_index=CARD,boss_grade=12)
