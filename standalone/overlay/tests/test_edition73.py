"""Exercise the exact equipment distributions and the real inventory protocol."""
from collections import Counter
from random import Random
from unittest.mock import patch
from test_exp_plus import catalog
from test_server import EncryptedBMNet


class Pick(Random):
    def __init__(self,*numbers,target=None):
        super().__init__(73)
        self.rolls=iter(numbers)
        self.target=target

    def randrange(self,n,*args):
        if n==1000 and not args:
            return next(self.rolls)
        return super().randrange(n,*args)

    def choice(self,seq):
        if self.target in seq:
            return self.target
        return seq[0]


class Relics73(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rows=catalog()
        from WorldUtilities.item_handler import ITEM_CSV
        from WorldUtilities.item_handler_boxes import pools
        cls.path=ITEM_CSV
        cls.boxes,cls.shop=pools(ITEM_CSV)

    def setUp(self):
        super().setUp()
        self.c=self.create()
        with self.db.packet():
            self.db.get_player('guest-A')['exp_depths']={'5':1,'6':1}

    def test_exact_outcomes_and_conditional_ranks(self):
        from WorldUtilities.item_handler_boxes import draw
        for box,want in [(97764,dict(Legendary=750,Mythical=200,Chaos=50)),
                         (97765,dict(Mythical=900,Chaos=50,split=50)),
                         (97766,dict(Chaos=800,split=200))]:
            actual=Counter()
            ranks=Counter()
            for n in range(1000):
                idx,count=draw(self.path,box,Pick(n,0))
                if idx==box:
                    self.assertEqual(count,2)
                    actual['split']+=1
                else:
                    self.assertEqual(count,1)
                    actual[self.rows[idx]['Rarity']]+=1
                item,num=draw(self.path,box,Pick(0,n))
                self.assertEqual(num,1)
                ranks[int(self.rows[item]['Grade'])]+=1
            self.assertEqual(actual,want)
            self.assertEqual(ranks,{26:1000} if box==97766 else {16:600,21:300,26:100})

    def test_full_pools_and_missing_priority(self):
        from expansion import salvage
        from WorldUtilities.item_handler_boxes import draw
        pools=salvage._catalog(self.rows)
        self.assertEqual({t:len(v) for t,v in pools.items()},
                         {'Legendary':339,'Mythical':61,'Chaos':46})
        for box,roll,tier in ((97764,0,'Legendary'),(97764,750,'Mythical'),(97764,950,'Chaos'),
                              (97765,0,'Mythical'),(97765,900,'Chaos'),(97766,0,'Chaos')):
            pool=pools[tier]
            self.assertEqual(next(p for _,p in self.boxes[box] if p[0]==pool[0]),pool)
            for item in pool:
                self.assertIn(self.rows[item]['Category'],('Weapon','Armor'))
            owned=[dict(item_index=root+i%15,item_count=1,item_state=i%2)
                   for i,root in enumerate(pool)]
            last=owned.pop()
            off=10 if box==97766 else 0
            self.assertEqual(draw(self.path,box,Pick(roll,0),inventory=owned),(pool[-1]+off,1))
            self.assertEqual(draw(self.path,box,Pick(roll,0),inventory=owned+[last]),(pool[0]+off,1))
        new=set(range(3230000,3231600))
        for table in [self.boxes,self.shop]:
            for key,tiers in table.items():
                if table is self.boxes and key in salvage.RELICS:
                    continue
                for _,pool in tiers:
                    self.assertFalse(new.intersection(pool),key)

    def open_box(self,item):
        return self.send(self.c,80239,item_index=item["item_index"],inven_sn=item["inven_sn"])

    def test_every_new_piece_via_inventory(self):
        # Exercise both grades and both rarities through the encrypted packet.
        stack=self.db.add_item('guest-A',97764,40)
        seen=set()
        for n,root in enumerate(range(3230000,3231600,40)):
            roll=750 if root<3230240 or 3230400<=root<3230800 else 950
            with patch('WorldUtilities.item_handler._RNG',Pick(roll,(0,600,900)[n%3],target=root+16)):
                packet=self.open_box(stack)
            got=packet['get_item']
            self.assertEqual((got['item_index'],got['item_count']),(root+(16,21,26)[n%3],1))
            self.assertEqual(packet['remain_item']['item_count'],39-n)
            seen.add(got['inven_sn'])
        self.db._load()
        self.assertEqual(len(seen),40)
        self.assertTrue(seen.issubset(self.inventory(self.c)))
        self.assert_rejected(self.c,80239,306,item_index=97764,inven_sn=stack['inven_sn'])

    def test_split_reload_reopen_and_full_stack(self):
        for box,total in ((97765,1),(97766,999)):
            source=self.db.add_item('guest-A',box,total)
            for i in range(2):
                with patch('WorldUtilities.item_handler._RNG',Pick(999)):
                    packet=self.open_box(source)
                self.assertEqual(packet['get_item']['get_item_count'],2)
                self.assertEqual(packet['get_item']['item_index'],box)
                self.assertEqual(packet['remain_item']['item_count'],source['item_count']-1)
                self.db._load()
                items=[r for r in self.inventory(self.c).values() if r['item_index']==box]
                self.assertEqual(sum(r['item_count'] for r in items),total+i+1)
                self.assertLessEqual(max(r['item_count'] for r in items),999)
                source=next(r for r in items if r['inven_sn']==packet['get_item']['inven_sn'])
            with patch('WorldUtilities.item_handler._RNG',Pick(0,0)):
                gear=self.open_box(source)['get_item']
            self.assertEqual(self.rows[gear['item_index']]['Rarity'],'Mythical' if box==97765 else 'Chaos')
            self.assertEqual(sum(r['item_count'] for r in self.inventory(self.c).values()
                                 if r['item_index']==box),total+1)

    def test_full_bag_rejects_before_roll(self):
        src=self.db.add_item('guest-A',97766,3)
        with self.db.packet():
            p=self.db.get_player('guest-A')
            # Capacities below the default are normalized on load.
            for _ in range(p['inven_index']-len(p['inventory'])):
                self.db.add_item('guest-A',35015,1)
            self.assertEqual(len(p['inventory']),p['inven_index'])
        with patch('WorldUtilities.item_handler._RNG',Pick()):
            self.assert_rejected(self.c,80239,324,item_index=97766,inven_sn=src['inven_sn'])
        self.assertEqual(self.inventory(self.c)[src['inven_sn']]['item_count'],3)

    def test_all_40_tracks_from_a_to_splus_max_and_memory(self):
        from WorldUtilities.item_handler import _upgrade_cost
        self.db.set_currency("guest-A",gold=500_000_000)
        for root in range(3230000,3231600,40):
            with self.subTest(family=root):
                main=self.db.add_item('guest-A',root+16)
                sn=main['inven_sn']
                for grade in (16,21,26):
                    xp=sum(_upgrade_cost(root+g) for g in range(grade,grade+4))
                    count=(xp+122879)//122880
                    shard=97027 if root<3230400 else 97127
                    stones=self.db.add_item('guest-A',shard,count)
                    maxed=self.send(self.c,80211,inven_sn=sn,item_index=root+grade,
                                    level_point=0,ugr_stone=[dict(stones,item_count=count)])['upgrade_item']
                    self.assertEqual((maxed['inven_sn'],maxed['item_index']),(sn,root+grade+4))
                    if grade==26:
                        memory=97755 if self.rows[root+30]['Rarity']=='Mythical' else 97756
                        before=sum(x['item_count'] for x in self.inventory(self.c).values() if x['item_index']==memory)
                        self.send(self.c,82321,items=[maxed])
                        after=sum(x['item_count'] for x in self.inventory(self.c).values() if x['item_index']==memory)
                        self.assertEqual(after-before,20)
                        continue
                    spare=self.db.add_item('guest-A',root+grade+4)
                    tier = {'Mythical':4, 'Chaos':5}[self.rows[root+grade]['Rarity']]
                    recipe=((97202,6*tier),(98762,tier)) if grade==16 else ((97203,3*tier),(98763,tier))
                    materials=[dict(self.db.add_item('guest-A',j,k),item_count=k) for j,k in recipe]
                    made=self.send(self.c,82325,compose_main=maxed,compose_sub=[spare],
                                   compose_material=materials)['compose_result']
                    self.assertEqual((made['inven_sn'],made['item_index']),(sn,root+grade+5))

    def test_serialized_weapon_channels_and_complete_sets(self):
        from expansion import arsenal,gear
        from test_exp_plus import unity_rows
        items={i['Index']:i for i in unity_rows('defaultdata.10birds','Item')
               if 3230000<=i['Index']<3231600}
        self.assertEqual(len(items),600)
        for n,(kind,primary,secondary,first,second) in enumerate([
            (0,-1,-1,1,2),(1,0,-1,3,2),(3,-1,-1,0,2),(3,1,-1,1,2),(5,2,-1,0,2),
            (6,1,-1,1,2),(6,0,2,0,1),(6,1,2,3,0),(5,0,2,3,2),(2,0,2,0,2)]):
            for grade in range(16,31):
                idx=3230000+40*n+grade
                w=items[idx]
                a=w['Ability']
                self.assertEqual((w['Type'],a['ElementType'],a['AbnormalType']),(kind,primary,first))
                self.assertEqual(arsenal.profile(idx),(primary,secondary,first,second))
                self.assertGreater(gear._raw(w)['AbnormalPower'],0)
                self.assertEqual(gear._raw(w)['AttackPower']>0,primary==-1 or secondary!=-1)
                self.assertEqual(gear._raw(w)['ElementPower']>0,primary!=-1)
        targets=[(18200,8400,30000,24300,6800,11500),(16400,8000,6400,26900,30700,9800),
                 (20700,9400,33700,27300,7600,12800),(26800,10600,30200,6900,27900,8500),
                 (12900,8800,31800,11700,8600,34400),(18500,9000,7200,30100,34300,10900)]
        for n,expected in enumerate(targets):
            base=3230400+200*n
            for grade in range(16,31):
                suit=[items[base+40*slot+grade] for slot in range(5)]
                self.assertEqual([x['Type'] for x in suit],list(range(100,105)))
                for w in suit:
                    if grade>16:
                        previous=gear._raw(items[w['Index']-1])
                        for field in gear._FIELDS:
                            self.assertGreaterEqual(gear._raw(w)[field],previous[field])
            self.assertEqual(tuple(sum(gear._raw(w)[k] for w in suit) for k in gear._FIELDS),expected)
        self.assertFalse(any(w['DropQuestIndex'] for w in items.values()))
