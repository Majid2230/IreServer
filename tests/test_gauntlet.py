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
        result = self.send(self.client,80403,quest=self.flags(card,hp),recovery_use_count=used)
        self.assertTrue(result["total_remain_items"])
        self.assertGreater(result["reward_exp"],0)
        self.assertEqual(self.db.get_player("guest-A")["quests"],self.story)
        return result

    def test_boss_rush_carry_restart_and_replay(self):
        card = self.board(0,1)
        out = self.enter(card)
        self.assertEqual(len(out["monster_data"]),2)
        self.assertEqual(self.enter(card),out)
        self.assert_rejected(self.client,80403,9999,quest=self.flags(card),recovery_use_count=3)
        self.win(card,450,2)
        self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
        self.db._load()
        for i in range(2,6):
            new = self.board(0)
            self.assertEqual(new[7],str(i))
            if i==2: self.assertEqual(new[14:16],["550","0"])
            self.assertEqual(len(self.enter(new)["monster_data"]),2)
            self.assert_rejected(self.client,80403,9997,quest=self.flags(card))
            self.win(new)
        self.assertEqual(self.board(0)[4:6],["5","1"])

    def test_abyss_scaling_boss_floors_and_death(self):
        card = self.board(1,1)
        prev = (0,0)
        for i in range(1,12):
            self.assertEqual(int(card[7]),i)
            actors = self.enter(card)["monster_data"]
            from QuestsHandlers.quests_handler import monsters
            for actor in actors:
                resource = monsters.get(actor["index"])["resource"]
                self.assertTrue(resource.startswith("Boss/" if i%5==0 else "Normal/"),resource)
            mult = tuple(map(int,card[12:14]))
            self.assertTrue(all(m>n for m,n in zip(mult,prev)))
            prev = mult
            self.win(card)
            card = self.board(1)
        self.enter(card)
        self.send(self.client,80405)
        self.assertEqual(self.board(1)[4:6],["11","2"])
        self.assertEqual(self.board(1)[7],"0")

    def test_nightmare_without_replacement(self):
        card = self.board(2,1)
        maps,mods = set(),set()
        for _ in range(4):
            self.assertEqual(card,self.board(2))
            maps.add(card[9]); mods.add(card[11])
            self.enter(card)
            self.win(card)
            card = self.board(2)
        self.assertEqual((len(maps),len(mods)),(4,4))
        self.assertEqual(card[4:6],["4","1"])

    def test_march_ambush_checkpoint_and_aura_unlocks(self):
        card = self.board(3,1)
        self.enter(card)
        self.send(self.client,80405)
        self.assertEqual(self.board(3)[7],"1")
        for i,row in enumerate(self.g.MARCH,1):
            card = self.board(3)
            actors = self.enter(card)["monster_data"]
            if row[4]:self.assertIn(row[4],{a["index"] for a in actors})
            self.win(card)
            self.assertEqual(self.board(3)[20],str(i//4))
        self.assertEqual(self.board(3)[4:6],["12","1"])
        self.assertEqual(self.board(1,3)[18],"1")
        self.assertEqual(self.board(0,3)[18],"2")
        self.assertEqual(self.board(3,3)[18],"3")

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

    def test_all_routes_use_complete_scenes(self):
        from QuestsHandlers.quests_handler import spawner_index, monsters
        g = self.g
        seen = set()
        for mode, length in ((0,5),(1,25),(3,12)):
            for floor in range(1,length+1):
                stage = g._draw(mode,floor,{})
                actors = g._actors(stage)
                ids = [a["uid"] for a in actors]
                expected = [s["guid"] for s in spawner_index.find_spawners_for_quest(stage["scene"],("Monster",))]
                self.assertCountEqual(ids,expected)
                self.assertEqual(len(ids),len(set(ids)))
                self.assertTrue(all(monsters.get(a["index"]) for a in actors))
                if mode == 1 and floor%5: seen.add(stage["scene"])
                if mode == 0 or mode == 1 and floor%5 == 0:
                    self.assertEqual(len(ids),2)
                    self.assertTrue(all(monsters.get(a["index"])["resource"].startswith("Boss/") for a in actors))
        self.assertEqual(seen,set(g.MAPS))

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
            self.assertEqual(card,self.board(2))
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
        self.assertEqual(len(card),21)
        self.assertEqual(card[7],"1")
        self.assertEqual(fetch(),card)
        self.enter(card)
        self.win(card)
        self.assertEqual(fetch()[7],"2")
