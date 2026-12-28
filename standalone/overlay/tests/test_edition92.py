"""Level cap, production, raids and paid room receipts on disposable profiles."""
from collections import Counter
from unittest.mock import patch
import os
from test_server import EncryptedBMNet
from test_solo_dungeons import table


class Endgame92(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_SOLO="1",IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock=self.enterContext(patch("time.time",return_value=1780000000))
        self.enterContext(patch("QuestsHandlers.plunder.time",self.clock))
        self.c=self.create()
        self.xp={int(r["Level"]):int(r["Start_Exp"]) for r in table("Player")}
        with self.db.packet():
            p=self.player()
            p["quests"]["cleared_map"].update({"20047:1":True,"20051:1":True})
            p["currency"].update(gold=500000000,bone=50000,gem=500000)
            p["inven_index"]=2000
        self.send(self.c,82501)

    def player(self):
        return self.db.get_player("guest-A")

    def level(self,lv):
        with self.db.packet():
            self.player()["character_exp"]=self.xp[lv]

    def test_thresholds_stats_and_penalty(self):
        from expansion.progression import dungeon_grade
        from QuestsHandlers import encounters,quests_handler as q
        self.assertEqual([self.xp[i] for i in (120,130,140,150)],[6545821,14545821,34545821,84545821])
        levels=table("Player")
        self.assertEqual(len(levels),150)
        last=levels[119]
        for i in range(121,151):
            row=levels[i-1]
            self.assertEqual(int(row["Max_HP"]),12400+20*(i-120))
            self.assertEqual(int(levels[i-2]["End_Exp"])+1,self.xp[i])
            for k in ("Max_ST","Max_ST_Recover","StunResist","WeakResist","PoisonResist","ExplosionResist"):
                self.assertEqual(row[k],last[k])
            self.assertEqual(dungeon_grade(i),21+(i-121)//10)
            self.level(i)
            self.assertEqual(self.player()["character_level"],i)
        for cycle in range(1,7):
            for scene in range(20001,20064):
                row=q.quests.get_exact(scene,cycle)
                self.assertEqual(encounters.level_rewards(self.player(),row),
                    encounters.level_rewards(dict(self.player(),character_level=120),row))

    def test_preview_labels_and_rank_lists(self):
        names={r["Keyword"]:r["Name"] for r in table("Localize_EN")}
        mob={r["Index"]:r for r in table("Monster")}
        items={r["Index"]:r for r in table("Item")}
        seen=set()
        for row in table("Quest"):
            g=int(row["QuestLevel"])
            if row["QuestType"]!="Dungeon" or g<21:continue
            for m in row["Monsters"].split(","):
                if m=="0":continue
                seen.add(m)
                self.assertTrue(names[m])
                self.assertEqual(names[m],names[mob[m]["Localize"]])
            prizes=[items[i] for i in row["DropItems"].split(",")]
            for category in ("Weapon","Armor"):
                ranks={int(i["Grade"]) for i in prizes if i["Category"]==category}
                self.assertEqual(ranks,{21:{11,16,21},22:{11,16,21,26},23:{16,21,26}}[g])
        self.assertEqual(len(seen),30)

    def test_prices_level_gates_and_raid_timers(self):
        fac={(int(r['Index']),int(r['Grade'])):r for r in table("Expedition")}
        for ix,last,kind,statue,maxp,seconds in ((185010,20,'2',19919,1000000,21600),
                (185020,19,'3',19948,500,28800),(185030,17,'4',19976,100,36000)):
            for pay in [0,1]:
                with self.db.packet():
                    self.player()["exped_state"]["levels"][kind]=last
                for step in range(1,7):
                    lv=120+5*step
                    cur="gold" if not pay else "gem"
                    args=dict(expedition_index=ix,pay_type=pay)
                    self.level(lv-1)
                    self.assert_rejected(self.c,82209,310,**args)
                    before=self.player()['currency'][cur]
                    self.level(lv)
                    price=int(fac[ix,last+step-1]['Upgrade'+cur.title()])
                    self.assertGreater(price,0)
                    r=self.send(self.c,82209,**args)
                    self.assertEqual(r['remain_'+cur],before-price)
                self.assert_rejected(self.c,82209,1011,**args)
            for step in range(1,7):
                with self.db.packet():
                    self.player()["exped_state"]["levels"][kind]=last+step
                row=fac[ix,last+step]
                amount,wait=int(row["RewardAmount"]),int(row["PlayTime"])
                if step==6:self.assertEqual((amount,wait),(maxp,seconds))
                target=self.send(self.c,82603,expedition_index=ix)["target_list"][0]
                scene=self.send(self.c,82605,expedition_index=ix,target_character_sn=target["character_sn"])
                self.assertEqual(scene["object_data"][0]["index"],statue+step)
                self.assertEqual(self.send(self.c,82609)["get_count"],amount)
                self.assert_rejected(self.c,82609,9997)
                self.clock.return_value+=wait-1
                self.assert_rejected(self.c,82615,1007,expedition_index=ix)
                self.clock.return_value+=1
                self.db._load()
                self.assertEqual(self.send(self.c,82615,expedition_index=ix)["get_count"],amount)
                self.assert_rejected(self.c,82615,1015,expedition_index=ix)

    def test_gear_shards_and_promotion_thresholds(self):
        from QuestsHandlers import scavenging as s
        for grade,eq,sh,bonus in [(21,(60,39,1,0),(60,38,2,0),(1,0)),
                      (22,(10,85,4,1),(25,70,5,0),(5,0)),(23,(0,87,10,3),(0,90,8,2),(5,3))]:
            for arr,want in [(s.EQUIPMENT[grade],eq),(s.SHARDS[grade],sh)]:
                with patch.object(s._dungeon,"randrange",side_effect=range(100)):
                    counts=Counter(s._rank(arr,s._dungeon) for _ in range(100))
                    self.assertEqual(tuple(counts[i] for i in range(4)),want)
            self.assertEqual(s.BONUS[grade],bonus)
            with patch.object(s._dungeon,"randrange",side_effect=range(100)):
                self.assertEqual(sum(s.refined_amber(grade) for _ in range(100)),2*grade-41)
            for n,k in [(50,5),(34,4)]:
                a,b,d=s._promotion_weights(grade,n,k)
                for p,v in [(0,3 if b else 2),(b,2),(a+b-1,2),(a+b,0),(d-1,0)]:
                    with patch.object(s._dungeon,'randrange',return_value=p):
                        self.assertEqual(s.promotion(grade,n,k),v)

    def test_saved_routes_persist_and_never_award_twice(self):
        from QuestsHandlers import scavenging
        self.db.add_item("guest-A",97400,12)
        for g in range(21,24):
            for ix in (215000,215010,215020):
                args=dict(dungeon_index=ix,dungeon_lev=g,buy_type="Item")
                self.level(120+10*(g-21))
                self.assert_rejected(self.c,82812,401,**args)
                self.level(121+10*(g-21))
                self.assert_rejected(self.c,82812,401,**dict(args,dungeon_index=ix+1))
                with patch.object(scavenging,"refined_amber",return_value=True) as rolled:
                    start=self.send(self.c,82812,**args)
                    self.db._load()
                    self.c,_=self.login("guest-A")
                    self.assertEqual(start,self.send(self.c,82812,**args))
                    rolled.assert_called_once_with(g)
                for room in start["dungeonData"]:
                    for actor in room["boss_data"]+room["monster_data"]:
                        self.assertEqual((actor["index"]-221000)//10,g-21)
                payload=dict(dungeon_index=ix,dungeon_level=g,quest=[True]*3)
                request=dict(inven_sn=0,item_type=300,item_index=97203,item_count=1)
                self.assert_rejected(self.c,82814,306,**payload,items_drop=[request])
                win=self.send(self.c,82814,**payload,items_drop=[])
                self.assertEqual(sum(slot["get_item_count"] for slot in win["get_items_drop"]
                                     if slot["item_index"]==97203),1)
                self.assert_rejected(self.c,82814,9997,**payload)

    def test_room_transition_misses_and_merged_counts(self):
        from QuestsHandlers import otherquests_handler as work
        def item(k,v):return dict(item_index=k,item_count=v)
        def counts(roll):
            c=Counter()
            for d in roll:c[d['item_index']]+=d['item_count']
            return c
        rooms=[dict(monster_data=[dict(drop_items=[item(97200,10),item(97201,10),item(97117,5),item(97122,1),item(97017,1)])]),
               dict(monster_data=[dict(drop_items=[item(97200,11),item(97201,3),item(97117,8),item(97202,6),item(97017,1)])]),
               dict(monster_data=[dict(drop_items=[item(97202,2)]),dict(drop_items=[item(56520,1)])],
                    item_data=[dict(drop_items=[item(96503,1)])],
                    boss_data=[dict(drop_items=[item(97353,1)],parts1_item=item(97353,1),parts2_item=item(97200,1),parts3_item=item(97201,1))])]
        for room in rooms:
            room.setdefault("boss_data",[])
            room.setdefault("item_data",[])
        session=dict(active_index=215020,dungeon_level=23,start={'dungeonData':rooms},loot=work._dungeon_loot(rooms))
        saved={97200:21,97201:13,97202:8,97117:13,97122:1,97017:2,97353:1}
        paid=[item(k,v) for k,v in saved.items()]
        partial=[item(k,v) for k,v in {97200:17,97201:11,97202:8,97117:11,97122:1,97017:2}.items()]
        for drops in ([],partial,paid,partial[:2], [item(97200,7),item(97200,8)]):
            result=work._recover_boss_roll(session,drops)
            self.assertEqual(counts(result),saved)
            self.assertEqual(work._recover_boss_roll(session,result),result)
        self.assertEqual(counts(work._recover_boss_roll(session,paid+[item(97200,1)]))[97200],22)
        self.assertEqual(counts(work._recover_boss_roll(dict(session,dungeon_level=20),[])),{97353:1})
        self.assertEqual(counts(work._recover_boss_roll(dict(session,active_index=215021),[])),{97353:1})

    def test_patrol_payout_even_after_room_transfer(self):
        from QuestsHandlers import scavenging
        self.db.add_item('guest-A',97400,20)
        for grade in (21,22,23):
            for route in (215000,215010,215020):
                self.level(121+(grade-21)*10)
                args=dict(dungeon_index=route,dungeon_lev=grade,buy_type='Item')
                with patch.object(scavenging,'refined_amber',return_value=False):
                    start=self.send(self.c,82812,**args)
                totals=Counter()
                for r in start['dungeonData']:
                    for m in r['monster_data']:
                        for d in m['drop_items']:
                            if 97000<=d['item_index']<97203:totals[d['item_index']]+=d['item_count']
                    for m in r['boss_data']:
                        for d in m['drop_items']:totals[d['item_index']]+=d['item_count']
                self.assertGreaterEqual(sum(totals[i] for i in (97200,97201,97202)),30+(grade-21)*5)
                self.assertIn(sum(n for i,n in totals.items() if 97000<=i<97200),range(10+(grade-21)*2,15+(grade-21)*2))
                packet=dict(dungeon_index=route,dungeon_level=grade,quest=[True]*3)
                self.assert_rejected(self.c,82814,306,**packet,items_drop=[dict(item_index=97200,item_count=200)])
                won=self.send(self.c,82814,**packet,items_drop=[])
                counted=Counter()
                for v in won['get_items_drop']:counted[v['item_index']]+=v['get_item_count']
                self.assertEqual(counted,totals)
                self.assert_rejected(self.c,82814,9997,**packet)
