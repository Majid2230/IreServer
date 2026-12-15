"""Edition 30. Exercise the shop, client prices, catalog and bonus packets."""
import csv, json, os, unittest
from unittest.mock import patch
from expansion import workshop as w
from replay import ROOT
from test_server import EncryptedBMNet
from test_exp_returns import GATES

class Workshop(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        cls.data = ROOT/'DB_Data'
        cls.recipes = [r for r in json.loads((cls.data/'SystemData_Recipe.json').read_text())
                       if 3750000 <= r['Index'] < 3750100]
        if not cls.recipes:
            raise unittest.SkipTest("Generate workshop catalogs first")
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_SOLO="1"))
        self.c=self.create()
        self.db.set_currency("guest-A",gold=2_000_000,gem=1000000)
        with self.db.packet():
            p=self.db.get_player("guest-A")
            p['inven_index']=1050
            p['quests']['cleared_map'].update({v:True for v in GATES.values()})

    def test_prices_received_and_charged(self):
        with (self.data/'SystemData_Crack.csv').open(encoding='utf-8-sig') as f:
            cards=[(int(r['Index']),int(r['SummonGem'])) for r in csv.DictReader(f)
                   if 175300<=int(r['Index'])<175600]
        self.assertEqual([v for _,v in cards],list(range(340,881,20)))
        balance=1000000
        for index,cost in cards:
            with self.db.packet():
                self.db.get_player("guest-A")['cracks']={}
            result=self.send(self.c,82005,crack_index=index,is_gem=True)
            balance-=cost
            self.assertEqual(result['remain_gem'],balance)
            self.assertEqual(self.db.get_player("guest-A")['currency']['gem'],balance)

    def test_all_shard_conversions(self):
        self.assertEqual(len(self.recipes),39)
        for n,row in enumerate(self.recipes,1):
            stone=self.db.add_item("guest-A",row["Materials"][0]["Index"],3)
            made=self.send(self.c,82325,compose_main=dict(stone,item_count=1),
                           compose_material=[dict(stone,item_count=2)])
            self.assertEqual(made["remain_gold"],2000000-30000*n)
            item=made['compose_result']
            self.assertEqual((item['item_index'],item['item_count']),(row['ResultIndex'],1))
        self.assertFalse(any(s["item_index"]==w.TACHI for s in self.inventory(self.c).values()))

    def test_ten_bonus_upgrades_and_legacy_roll(self):
        from WorldUtilities.item_handler import _bonus_upgrade_entry
        for start in (1,5,40):
            sn=self.db.add_item("guest-A",45015)["inven_sn"]
            with self.db.packet():
                inv=self.db.get_player("guest-A")["inventory"]
                next(x for x in inv if x["inven_sn"]==sn)["items_skill"]=[dict(skill_index=4,skill_point=start)]
            item=self.inventory(self.c)[sn]
            for current in range(start,51,5):
                recipe=_bonus_upgrade_entry(current)
                mats=[dict(self.db.add_item("guest-A",idx,qty),item_count=qty) for idx,qty in recipe["Materials"]]
                item=self.send(self.c,80413,type=4,item_main=item,item_material=mats)["item_result"]
                self.assertEqual(item["items_skill"][0]["skill_point"],min(51,current+5))
            self.assert_rejected(self.c,80413,306,type=4,item_main=item,item_material=[])
            self.assertEqual(self.inventory(self.c)[sn]["items_skill"][0]["skill_point"],51)

    def test_return_book(self):
        book=json.loads((self.data/'SystemData_Collection.json').read_text())
        new=[r for r in book if w.BOOK <= r['Index'] < 740000]
        self.assertEqual(len(new),85)
        self.assertEqual(len({r['Index'] for r in new}),22)
        self.assertEqual([r['GemAmount'] for r in new],[40,50,60,70]*21+[60])
        # D-starting pages advance by 10, including D MAX on seven-step pages.
        for r in book:
            first=next(a['InfoGrade'] for a in book if a['Index']==r['Index'])
            expected={1:10,5:10,16:40,30:60}[first]+10*(r['Grade']-1)
            self.assertEqual(r['GemAmount'],expected,(r['Index'],r['Grade']))
            for k,start in zip(('Normal','OtherWorldly','Hero','Legendary','Mythical','Chaos'),(10,20,30,40,50,50)):
                self.assertEqual(r['GemAmount']+w.PREMIUM[k],expected-10+start)
        self.assertFalse(any(w.TACHI in r['CollectItemGroup'] for r in book))

    def test_training_katana_has_fixed_skills_even_when_unlocked(self):
        sn=self.db.add_item("guest-A",w.TACHI)["inven_sn"]
        with self.db.packet():
            gear=self.db.get_player("guest-A")["inventory"]
            trial=next(s for s in gear if s["inven_sn"]==sn)
            trial["items_skill"]=[dict(skill_index=i,skill_point=51) for i in (4,6,7,18)]
        before=self.inventory(self.c)[sn]
        gems=self.profile(self.c)["character_gem"]
        for locked in (True,False):
            self.send(self.c,80257,inven_sn=sn,islock=locked)
            self.assert_rejected(self.c,80237,307,inven_sn=sn)
        self.db._load()
        self.assertEqual(self.inventory(self.c)[sn],before)
        self.assertEqual(self.profile(self.c)["character_gem"],gems)

    def test_sold_item_cleared_in_each_preset_without_changing_other_fields(self):
        extra=self.db.add_item("guest-A",45015)["inven_sn"]
        self.send(self.c,80241,presetslot_count=1)
        for i in (0,1):
            self.send(self.c,80259,itemdata=dict(set_num=i,weapon=extra,head=2,set_name="Set "+str(i)))
        sets=self.send(self.c,80203)["itemset_list"]
        self.send(self.c,80257,inven_sn=extra,islock=True)
        self.assert_rejected(self.c,80213,306,items=[self.inventory(self.c)[extra]])
        self.assertEqual(self.send(self.c,80203)["itemset_list"],sets)
        self.send(self.c,80257,inven_sn=extra,islock=False)
        self.send(self.c,80213,items=[self.inventory(self.c)[extra]])
        self.db._load()
        self.assertEqual(self.send(self.c,80203)["itemset_list"],[dict(p,weapon=0) for p in sets])
        self.send(self.c,80259,itemdata=dict(set_num=0,weapon=1,head=2,set_name="Restored"))

    def test_complete_set_pays_for_best_per_group_and_lowest_across_groups(self):
        with (self.data/"SystemData_Item.csv").open(encoding="utf-8-sig") as f:
            pieces={(r['Group'],r['Rarity']):int(r['Index']) for r in csv.DictReader(f) if r['Grade']=='30'}
        rows=json.loads((self.data/'SystemData_Collection.json').read_text())
        page=[r for r in rows if r['Index']==700000]
        groups=page[0]['CollectItemGroup']
        gems=self.profile(self.c)['character_gem']
        for n,rarity in enumerate(('Normal','OtherWorldly','Hero')):
            for g in groups:
                self.db.add_item('guest-A',pieces[g,rarity])
            if n==0:self.db.add_item('guest-A',pieces[groups[0],'Hero'])
            claim=dict(collection_index=700000,collection_type=2,collection_grade=n+1)
            actual=self.send(self.c,80247,**claim)
            gems+=page[n]['GemAmount']+10*n
            self.assertEqual(actual['remain_gem'],gems)
            self.assert_rejected(self.c,80247,9999,**claim)
        self.db._load()
        self.assertEqual(self.profile(self.c)['character_gem'],gems)

    def test_partial_bonus_pricing(self):
        from WorldUtilities.item_handler import _bonus_upgrade_entry
        for point in range(1,51):
            data=_bonus_upgrade_entry(point)
            steps=min(5,51-point)
            self.assertEqual(data['Gem'],10*point*steps)
            self.assertEqual(data['Materials'],[(97200,(3*point*steps+4)//5)])
        self.assertIsNone(_bonus_upgrade_entry(51))

    def test_codex_nine_is_permanent_and_stops_at_nine(self):
        from WorldUtilities.item_handler_part3 import _collection_buff
        for points in [449,450,451,468,500]:
            self.assertEqual(_collection_buff(points),dict(type=307 if points==449 else 308,remain_sec=-1))
