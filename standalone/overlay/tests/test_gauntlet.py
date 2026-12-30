"""Encrypted native battle starts and outcomes, disposable local profiles."""
from copy import deepcopy
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class Gauntlet(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        from QuestsHandlers.quests_handler import quests
        from expansion import gauntlet
        self.g = gauntlet
        if not quests.get_exact(20055,6):
            self.skipTest("requires the solo campaign bake")
        self.client = self.create()
        profile = patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1")
        profile.start()
        self.addCleanup(profile.stop)
        p = self.db.get_player("guest-A")
        p["quests"]["cleared_map"] = {f"{i}:1":True for i in range(20000,20064)}
        self.story = deepcopy(p["quests"])
        self.db._save()

    def board(self,mode,tap=0):
        with self.db.packet():
            player = self.db.get_player("guest-A")
            seq = player.get("gauntlet",{}).get("seq",0)
            return self.g.request_board(player,dict(mode=mode,tap=tap,seq=seq),0).split("|")

    def enter(self,card):
        return self.send(self.client,80407,quest_index=int(card[9]),quest_level=41+int(card[1]))

    def flags(self,card,hp=500):
        value = int(card[0])+(hp<<31)
        return [False]*5 + [bool(value & (1<<i)) for i in range(41)]

    def win(self,card,hp=500,used=0):
        # Simulated clears must include the full survival window.
        if int(card[22])&32:
            with self.db.packet():
                self.db.get_player("guest-A")["quests"]["active"]["survive_until"]=self.g.shop_clock.elapsed()
        result = self.send(self.client,80403,quest=self.flags(card,hp),recovery_use_count=used)
        if card[28]=="1" and int(card[7])<=15:
            self.assertTrue(result["total_remain_items"])
        elif card[28]=="0":
            self.assertEqual(result["total_remain_items"],[])
            self.assertEqual(result["get_quest_Items"],[])
            self.assertEqual(int(card[27]),0)
            self.assertEqual(result["reward_gold"],int(card[25]))
        self.assertGreater(result["reward_exp"],0)
        self.assertEqual(self.db.get_player("guest-A")["quests"],self.story)
        return result

    def test_sixty_clears(self):
        from expansion import challenge_cards as c
        from collections import Counter
        for mode in range(4):
            card=self.board(mode,1)
            totals=Counter()
            for f in range(1,16):
                with self.subTest(mode=mode,floor=f):
                    self.assertEqual(len(card),42)
                    self.assertEqual(int(card[7]),f)
                    p=self.db.get_player('guest-A')
                    before=deepcopy(p['currency'])
                    self.assertEqual(int(card[2]),1,card)
                    out=self.enter(card)
                    self.assertTrue(out['monster_data'])
                    self.assertEqual(out,self.enter(card))
                    self.assertEqual(self.board(mode)[17],card[17])
                    prize=p["quests"]["active"]["prize"]
                    items={int(j):amount for j,amount in prize["items"].items()}
                    v=self.win(card,900)
                    self.assertEqual(items,{i['item_index']:i['item_count'] for i in v['get_quest_Items']})
                    self.assertEqual(v['reward_gold'],int(card[25]))
                    self.assertEqual(v['reward_exp'],int(card[26]))
                    self.assertEqual(int(card[27]),c.GEMS.get(f,0))
                    current=self.db.get_player('guest-A')['currency']
                    self.assertEqual(current["gem"]-before["gem"],int(card[27]))
                    self.assertEqual(current["gold"]-before["gold"],int(card[25]))
                    totals.update(gem=int(card[27]),gold=int(card[25]),xp=int(card[26]))
                    self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
                    card=self.board(mode)
            self.assertEqual(totals,dict(gem=1250,gold=1275000,xp=850000))
            self.assertEqual(card[7],"16" if mode==1 else "0")
            self.assertEqual(int(card[37]),(1<<15)-1)
        self.assertEqual(self.board(0)[40],"5000")


    def test_switch_resume_and_story_isolation(self):
        rush = self.board(0,1)
        start = self.enter(rush)
        self.board(2,1)
        self.db._load()
        resumed = self.board(0)
        self.assertNotEqual(rush[0],resumed[0])
        self.assertEqual(self.enter(resumed),start)
        self.assert_rejected(self.client,80403,9997,quest=self.flags(rush))
        self.win(resumed)
        self.assertEqual(self.board(2)[7],"1")
        self.send(self.client,80407,quest_index=20032,quest_level=1)
        self.assert_rejected(self.client,80403,9997,quest=self.flags(resumed))
        self.send(self.client,80405)
        self.assertEqual(self.board(0)[7],"2")

    def test_locked_no_draw_and_no_forged_reward(self):
        self.assert_rejected(self.client,80407,403,quest_index=20032,quest_level=41)
        p = self.db.get_player("guest-A")
        p["quests"]["cleared_map"].pop("20063:1")
        self.db._save()
        card = self.board(0,1)
        self.assertEqual(card[2],"0")
        self.assertEqual(card[7],"0")
        self.assert_rejected(self.client,80407,403,quest_index=20032,quest_level=41)

    def test_material_bonuses_and_checkpoint_retirement(self):
        card = self.board(3,1)
        self.enter(card)
        self.assert_rejected(self.client,80403,9999,quest=self.flags(card),items_drop=[dict(item_index=97400,item_count=1)])
        self.assert_rejected(self.client,80403,9999,quest=self.flags(card),add_reward_gold=101)
        flags = self.flags(card)
        result = self.send(self.client,80403,quest=flags,isdamage=False,recovery_use_count=0,add_reward_gold=100)
        self.assertEqual(result["clear_rank"],1)
        self.assertEqual(result["get_gold"],result["reward_gold"]*3//10)
        self.assertEqual(self.board(3,2)[7],"0")
        self.assertEqual(self.board(3)[4],"1")

    def test_late_death_clears_each_attempt_once(self):
        import time
        for mode in range(4):
            card = self.board(mode,1)
            self.enter(card)
            self.win(card)
            card = self.board(mode)
            self.assertEqual(card[7],"2")
            self.enter(card)
            self.assert_rejected(self.client,80221,9997,use_type=305,trade_type=1)
            self.assert_rejected(self.client,80221,9997,use_type=307,trade_type=2)
            before = deepcopy(self.db.get_player("guest-A")["currency"])
            with patch("time.time",return_value=time.time()+int(card[16])+45):
                self.send(self.client,80405)
                self.assert_rejected(self.client,80405,9997)
                self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
            self.assertEqual(before,self.db.get_player("guest-A")["currency"])
            self.db._load()
            self.assertEqual(self.board(mode)[7],"2" if mode==3 else "0")
            retry = self.board(mode,0 if mode==3 else 1)
            self.assertEqual(retry[7],"2" if mode==3 else "1")
            self.enter(retry)
            self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
            self.win(retry)

    def test_expiration_reenters_the_saved_draw(self):
        import time
        card = self.board(2,1)
        initial = self.enter(card)
        with patch("time.time",return_value=time.time()+9000):
            self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
            self.assertEqual(card[:21],self.board(2)[:21])
            self.assertEqual(self.enter(card)["monster_data"],initial["monster_data"])
            self.win(card)
            self.assertEqual(self.board(2)[7],"2")

    def test_camp_handshake_and_duplicate_draw(self):
        payload = dict(pid=91541,packet=dict(profile="guest-A",mode=2,tap=1,seq=0))
        def fetch():
            response = self.client.post("/patch/",json=payload)
            self.assertEqual(response.status_code,200)
            return response.get_data(as_text=True).split("|")
        card = fetch()
        self.assertEqual(len(card),42)
        self.assertEqual(card[7],"1")
        self.assertEqual(fetch(),card)
        self.enter(card)
        self.win(card)
        self.assertEqual(fetch()[7],"2")

    def state(self):
        return self.db.get_player('guest-A')['gauntlet']

    def set_floor(self,mode,floor,seed='shores',miss=0):
        self.board(mode)
        with self.db.packet():
            s=self.state()
            s['seed']=seed
            s[str(mode)].update(run=self.g._run(s,mode,floor),paid=floor-1,miss=miss,claims=(1<<min(15,floor-1))-1)
        return self.board(mode)

    def test_checkpoint_and_replay(self):
        card=self.board(0,1)
        self.enter(card)
        self.win(card,300,2)
        card=self.board(0)
        self.assertEqual(card[14:16],['450','1'])
        for f in range(2,6):
            self.enter(card)
            self.win(card,450)
            card=self.board(0)
        self.assertEqual(card[14:16],['1000','3'])
        self.enter(card)
        self.win(card)
        self.enter(self.board(0))
        self.send(self.client,80405)
        retry=self.board(0,1)
        self.assertEqual(retry[7],'6')
        self.assertEqual(retry[25:29],['15000','10000','0','0'])
        self.enter(retry)
        self.win(retry)
        self.assertEqual(self.board(0)[28],'1')
        self.board(0,2)
        fresh=self.board(0,1)
        self.assertEqual(fresh[25:29],['6000','4000','0','0'])
        self.assertFalse(fresh[17])

    def test_boundary_and_clock(self):
        with patch.object(self.g.shop_clock,'elapsed',return_value=100):
            card=self.set_floor(2,5)
            self.enter(card)
        self.db._load()
        with patch.object(self.g.shop_clock,'elapsed',return_value=100+72*3600):
            self.assertEqual(self.board(2)[21],"0")
            self.assertEqual(self.board(1)[2],"0")
            self.win(card)
            after=self.board(2)
            self.assertEqual(after[7],"0")
            self.assertEqual(after[37],"0")
            self.assertEqual(after[4],"5")
            self.assertEqual(self.state()['cycle'],1)
            self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
        with patch.object(self.g.shop_clock,'elapsed',return_value=1):
            self.board(2)
            self.assertEqual(self.state()['cycle'],1)
        with patch.object(self.g.shop_clock,'elapsed',return_value=100+10*72*3600):
            self.board(2)
            self.assertEqual(self.state()['cycle'],10)

    def test_four_exclusives_and_dry_streak(self):
        from expansion import challenge_cards as c
        for mode,idx in enumerate(c.UNIQUE):
            card=self.set_floor(mode,15,miss=9)
            self.assertIn(c.TITLES[mode],card[17])
            self.enter(card)
            self.win(card)
            self.db._load()
            p=self.db.get_player('guest-A')
            slot,=[r for r in p['inventory'] if r['item_index']==idx]
            self.assertEqual(len(slot['items_socket']),6)
            self.assertIn(len(slot['items_skill']),range(1,4))
            self.assertEqual(self.state()[str(mode)]['miss'],0)
            self.assertEqual(self.board(mode)[39],"0")
        card=self.set_floor(0,15)
        for i in range(50):
            if c.TITLES[0] not in card[17]:break
            card=self.set_floor(0,15,str(i))
        self.enter(card)
        self.win(card)
        self.assertEqual(self.state()['0']['miss'],1)
        replay=self.board(0,1)
        self.assertEqual(replay[28],'0')

    def test_courier_and_forged_pickups(self):
        from expansion import challenge_cards as c
        for i in range(100):
            s=dict(seed=str(i),cycle=0)
            if c.draw(s,3,6)['mask']&c.bit(19):break
        card=self.set_floor(3,6,str(i))
        self.enter(card)
        flags=self.flags(card)
        flags[35]=True
        out=self.send(self.client,80403,quest=flags)
        self.assertTrue(any(r['item_index']==97203 and r['item_count']>=2 for r in out['get_quest_Items']))
        self.assert_rejected(self.client,80403,9997,quest=flags)
        card=self.board(0,1)
        self.enter(card)
        flags=self.flags(card)
        flags[35]=True
        self.assert_rejected(self.client,80403,9997,quest=flags)
        self.assert_rejected(self.client,80403,9999,quest=self.flags(card),items_drop=[dict(item_index=3090600,item_count=1)])
        self.assert_rejected(self.client,80403,9999,quest=self.flags(card),recovery_use_count=4)
        self.win(card)

    def test_endless_beyond_15_and_auras(self):
        card=self.set_floor(1,16)
        for f in range(16,22):
            self.assertEqual(int(card[7]),f)
            self.assertEqual(int(card[27]),0)
            self.assertEqual(bool(card[17]),f==20)
            self.enter(card)
            out=self.win(card)
            self.assertEqual(bool(out['get_quest_Items']),f==20)
            card=self.board(1)
        card=self.board(3,1)
        for i in range(1,16):
            self.enter(card)
            self.win(card)
            card=self.board(3)
            self.assertEqual(int(card[20]),min(i//4,3))
        for i in (1,2,3,0):
            self.assertEqual(int(self.board(2,3)[18]),i)

    def test_saved_draw_and_retirement(self):
        card=self.board(2,1)
        self.db._load()
        self.assertEqual(card[22:36],self.board(2)[22:36])
        self.board(2,2)
        self.assertEqual(card[22:36],self.board(2,1)[22:36])
        for mode in (0,1,2,3):
            v=self.set_floor(mode,15)
            self.assertEqual(v[27],"700")
            self.enter(v)
            self.assertEqual(self.enter(v)["monster_data"],self.enter(v)["monster_data"])
            self.assertEqual(self.board(mode)[27],"700")
            self.win(v)
            self.assertEqual(self.board(mode)[27],"0")

    def test_upgrade_in_progress(self):
        card=self.board(0,1)
        self.enter(card)
        with self.db.packet():
            p=self.db.get_player('guest-A')
            p['gauntlet']=dict(seq=int(card[0]),selected=0,aura=2)
            p['gauntlet']['3']=dict(best=12,wins=4)
            p['gauntlet']['0']=dict(best=5,wins=2,run=dict(floor=5,hp=625,flasks=1,
                stage=dict(scene=20032,leaders=[182482,182592],name='The blood oath',patrol=0,mod=0,offset=2,extra=0)))
            a=p['quests']['active']
            a["quest_index"]=20032
            a['stats']=dict(life=126,power=110,seconds=420,hp=625,flasks=1,aura=2)
            for k in ['prize','cycle','floor']:a.pop(k)
            for x,idx in zip(a['start']['monster_data'],[182482,182592]):x['index']=idx
        self.db._load()
        v=self.board(0)
        self.assertEqual(v[41],'1')
        self.assertEqual(v[20],'3')
        self.assertEqual(v[25],'20000')
        self.assertEqual(v[27],'0')
        self.enter(v)
        self.win(v)
        self.assertEqual(self.board(3)[4:6],['12','4'])

    def test_full_bag_reservation(self):
        from expansion import challenge_cards as c
        card=self.set_floor(3,15,miss=9)
        p=self.db.get_player("guest-A")
        with self.db.packet():
            for _ in range(p["inven_index"]-len(p["inventory"])):
                self.db.add_item("guest-A",c.UNIQUE[0])
        self.assertEqual(self.board(3)[2],"0")
        self.assert_rejected(self.client,80407,403,quest_index=int(card[9]),quest_level=44)
        self.assertEqual(self.state()['3']['paid'],14)

    def test_all_pool_weights_and_layouts(self):
        from expansion import challenge_cards as c
        from collections import Counter
        for pool in c.POOLS:
            self.assertEqual(Counter(c.roll(pool,n) for n in range(100)),
                {(item,qty):w for w,item,qty in pool})
        for cycle in range(32):
            for mode in range(4):
                s=dict(seed='rotation',cycle=cycle)
                pairs=set()
                seen=set()
                for floor in range(1,16):
                    stage=c.draw(s,mode,floor)
                    self.assertEqual(stage,c.draw(s,mode,floor))
                    masks=stage["mask"]
                    if mode==2 or masks&(c.bit(5)|c.bit(11)|c.bit(15)|c.bit(17)|c.bit(20)):
                        self.assertEqual(stage["scene"],20055)
                    if mode==0:
                        pair=tuple(sorted(stage["leaders"]))
                        self.assertNotIn(pair,pairs)
                        pairs.add(pair)
                    if mode==2:
                        self.assertEqual(masks.bit_count(),1+(floor-1)//5)
                        self.assertLessEqual((masks&sum(c.bit(x) for x in (0,1,2,3,6,7,12,14))).bit_count(),1)
                        self.assertFalse(masks&c.bit(5) and masks&c.bit(11))
                    if mode==3:
                        self.assertNotIn(stage["scene"],seen)
                        self.assertNotIn(stage["extra"],stage["leaders"])
                        self.assertEqual(len(stage["leaders"]),sum(key for _,key in c.layout(stage["scene"])))
                    seen.add(stage["scene"])
                    entities=c.actors(stage)
                    self.assertEqual(len(set(a["uid"] for a in entities)),len(entities))
                    self.assertTrue(all(a["index"] for a in entities))
                    self.assertTrue(all(c.describe(stage)))

    def test_old_inactive_runs_keep_unclaimed_gems(self):
        s=dict(seq=17)
        with self.db.packet():
            p=self.db.get_player("guest-A")
            for mode,floor in enumerate([5,16,4,10]):
                s[str(mode)]=dict(best=floor-1,wins=1,run=dict(floor=floor,hp=750,flasks=1))
            p['gauntlet']=s
        for mode,floor in enumerate([5,16,4,10]):
            v=self.board(mode)
            self.assertEqual(v[7],str(floor))
            self.assertEqual(v[40],'0')
            self.assertEqual(v[37],'0')
        card=self.board(3)
        self.enter(card)
        self.win(card)
        self.assertEqual(self.board(3)[40],'350')
        self.board(3,2)
        v=self.board(3,1)
        for i in range(1,11):
            self.assertEqual(v[27],'200' if i==5 else '0')
            self.assertEqual(v[28],'0' if i==10 else '1')
            self.enter(v)
            self.win(v)
            v=self.board(3)
        self.assertEqual(v[40],'550')

    def test_survival_requires_90_seconds_even_after_resume(self):
        with patch.object(self.g.shop_clock,'elapsed',return_value=1000):
            card=self.set_floor(2,1,'18')
            self.assertEqual(int(card[22]),32)
            self.enter(card)
        self.db._load()
        with patch.object(self.g.shop_clock,'elapsed',return_value=1089):
            self.enter(card)
            self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
        with patch.object(self.g.shop_clock,'elapsed',return_value=1090):
            self.send(self.client,80403,quest=self.flags(card))
            self.assertEqual(self.board(2)[7],'2')
