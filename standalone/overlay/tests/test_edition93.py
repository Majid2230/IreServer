"""Exercise the real local Supply endpoint, Guild packets and inventory on temporary saves."""
from collections import Counter
from copy import deepcopy
from unittest.mock import patch
import os
from test_server import EncryptedBMNet
from test_solo_dungeons import table


class Supply93(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gem=1000)
        self.send(self.c, 84105, guild_name="Solstice", emblem=1)
        self.starts = [int(r["Start_Exp"]) for r in table("Player")]

    @property
    def p(self):
        return self.db.get_player("guest-A")

    @property
    def guild(self):
        return self.db.data["guilds"][str(self.p["guild_sn"])]

    def at(self, level):
        with self.db.packet():
            self.p["character_exp"] = self.starts[level-1]

    def items(self):
        items = Counter()
        for r in self.p["inventory"]:
            items[r["item_index"]] += r["item_count"]
        return items

    def call(self, action=0, rev=0, error=False, **extra):
        req = dict(profile="guest-A", character=self.p["character_sn"], action=action, revision=rev)
        req.update(extra)
        res = self.c.post("/patch/", json={"pid":91550, "packet":req})
        reply = res.get_data(as_text=True).split("|")
        self.assertEqual((res.status_code, reply[0]), (200, "E" if error else "G"), reply[:3])
        if not error:
            self.assertEqual(len(reply), 40)
        return reply

    def test_all_150_old_and_15_new_rewards_once(self):
        self.at(150)
        before, old = self.items(), dict(self.p["currency"])
        view = self.call()
        self.assertEqual(view[19:23], ["20500000", "18500", "3411", "11325"])
        self.assertEqual(before, self.items())
        self.assertEqual(self.call(1)[10:12], ["151", "150"])
        self.assertEqual(self.p["currency"]["gold"]-old["gold"], 20500000)
        self.assertEqual(self.p["currency"]["gem"]-old["gem"], 18500)
        extra = Counter({97201:10, 97400:10, 97202:70, 97203:9, 97751:440, 97752:420,
                         97753:170, 97754:50, 163025:20, 163125:16, 163226:10, 163326:19})
        for row in table("Player"):
            extra[int(row["GuildMember_LevelupGoldSupport"])+int(row["GuildMember_LevelupExpSupport"])] += 1
        self.assertEqual(self.items()-before, extra)
        self.db._load()
        self.call(1, error=True)
        self.call(1, 1, error=True)
        self.send(self.c, 84139, error=1120)
        self.assertEqual(self.items()-before, extra)
        self.assertEqual(self.send(self.c, 84103)["guild_lev"], 6)

    def test_migration_preserves_old_cursor_and_old_loot(self):
        self.at(149)
        with self.db.packet():
            self.p.update(guild_reward_level=150, guild_supply_at=self.clock.return_value+75000)
        before = self.items()
        self.assertEqual(self.call(1)[19:23], ["0"]*4)
        self.assertEqual((self.items()-before)[163025], 10)
        self.assertEqual(self.guild["coin"], 0)
        self.at(150)
        self.assertEqual(self.call()[19:21], ["10000000", "10000"])
        before = self.items()
        self.call(1, 1)
        self.assertEqual(self.items()-before, Counter({163025:10, 163125:10, 163226:10, 163326:10,
                                                      97751:300, 97752:200, 97753:100, 97754:50, 96529:1}))
        self.assertEqual(self.call()[19:21], ["0", "0"])

    def test_every_level_and_every_interval(self):
        from expansion.guild_supply import daily
        base = [(1,15000,97200,5,0), (30,37500,97200,10,4), (50,75000,97201,3,6),
                (70,112500,97201,5,10), (90,150000,97202,1,12), (110,187500,97202,2,16),
                (120,225000,97202,3,20), (130,300000,97202,4,24), (140,375000,97202,5,30),
                (150,450000,97202,6,40)]
        for level in range(1,151):
            _,gold,idx,n,shards = max(r for r in base if r[0]<=level)
            keys = sum(level>=i for i in (90,110,120,150))
            items = +Counter({idx:n, 96200:shards, 97400:keys})
            for rank, percent in enumerate((0,2,4,6,8,10,13,16,20,25), 1):
                self.assertEqual(daily(level, rank), (gold, gold*percent//100, items))

    def test_daily_independent_restored_and_no_stacking(self):
        self.at(150)
        before = self.items()
        gold = self.p["currency"]["gold"]
        v = self.call(2)
        self.assertEqual(v[9],"86400")
        self.assertEqual(self.items()-before, {97400:4, 97202:6, 96200:40})
        self.assertEqual(self.p["currency"]["gold"]-gold,450000)
        self.assertEqual(self.guild["coin"],3)
        self.db._load()
        self.call(2, 1, error=True)
        self.call(1, 1)
        self.clock.return_value += 86399
        self.assertEqual(self.call()[9], "1")
        self.call(2, 2, error=True)
        self.clock.return_value += 1
        self.call(2, 0, error=True)
        self.call(2, 2)
        self.clock.return_value += 8*86400
        self.call(2, 3)
        self.call(2, 4, error=True)
        self.assertEqual((self.items()-before)[96200],120)
        self.assertEqual(self.p["character_exp"], self.starts[-1])

    def test_lifetime_tribute_and_gold_only(self):
        with self.db.packet():
            self.p["character_exp"] = self.starts[129]-1
            next(iter(self.guild["members"].values()))["contribution"] = 40000
            self.guild["coin"] = 9999
        self.assertEqual(self.call()[3:7], ["10","40000","0","25"])
        self.clock.return_value += 40*86400
        self.assertEqual(self.call()[3:7], ["10","40000","0","25"])
        self.assertEqual(self.call()[8], "0")
        before = deepcopy(self.p)
        self.assertEqual(self.call(2)[2], "129")
        self.assertEqual(self.p["character_exp"], before["character_exp"])
        self.assertEqual(self.p["currency"]["gold"]-before["currency"]["gold"], 281250)
        self.assertEqual(self.p["currency"]["gem"], before["currency"]["gem"])
        self.assertEqual(self.guild["coin"],10000)
        self.assertEqual(self.guild["supply_reserve"],2)
        self.assertEqual(self.call()[4], "40000")
        self.assertEqual(self.call()[19], "7800000")

    def test_no_inventory_space_no_payment_and_no_partial_claim(self):
        self.at(150)
        with self.db.packet():
            for _ in range(self.p["inven_index"] - len(self.p["inventory"])):
                self.db.add_item("guest-A", 163025, 999, whole_stack=True)
            self.assertEqual(len(self.p["inventory"]), self.p["inven_index"])
        before = deepcopy(self.p)
        for action in (1, 2):
            self.assertIn("inventory",self.call(action, error=True)[1])
            self.assertEqual(self.p,before)
        with self.db.packet():
            self.p["inven_index"] = 500
            self.p["currency"]["gold"] = 2147483647
        self.assertIn("Spend", self.call(1, error=True)[1])
        self.assertEqual(self.p["inventory"],before["inventory"])

    def test_invalid_packets_and_disband(self):
        self.at(100)
        before = deepcopy(self.p)
        for extra in (dict(character=99999),dict(amount=100),dict(gold=-10)):
            self.call(1,error=True,**extra)
        for a in (True, -1, 3, "1", 1.5):
            self.call(a, error=True)
        self.assertEqual(before,self.p)
        self.call(1)
        self.call(2,1)
        self.send(self.c,84115)
        self.call(error=True)
        self.clock.return_value+=86400
        self.send(self.c,84105,guild_name="Winter",emblem=1)
        self.call(1,2,error=True)
        self.assertEqual(self.call()[19:21],["0","0"])

    def test_all_guild_boxes_normal_s_plus(self):
        from WorldUtilities.item_handler import ITEM_CSV
        from WorldUtilities.item_handler_boxes import pools
        boxes,_ = pools(ITEM_CSV)
        items = {int(r["Index"]):r for r in table("Item")}
        for box,cat,n in ((163025,"Weapon",50),(163125,"Armor",75),
                          (163226,"Accessory",39),(163326,"Shard",39)):
            candidates = [items[i] for _,pool in boxes[box] for i in pool]
            self.assertEqual(len(candidates),n)
            for row in candidates:
                self.assertEqual((row["Rarity"],row["Category"]),("Normal",cat))
                self.assertIn(int(row["Grade"]),range(26,31))
        for box in (163225,163325):
            self.assertIn("OtherWorldly",{items[i]["Rarity"] for _,pool in boxes[box] for i in pool})

    def test_full_track_one_level_at_a_time(self):
        self.at(1)
        before = dict(self.p["currency"])
        for lv in range(1, 151):
            self.at(lv)
            was = dict(self.p["currency"])
            self.call(1, lv-1)
            self.assertEqual(self.p["currency"]["gold"]-was["gold"],
                             (10_000_000 if lv==150 else lv*10000) if lv%10==0 else 0)
            gems = {40:1500,50:1000,100:1000,110:1100,120:1200,130:1300,140:1400,150:10000}
            self.assertEqual(self.p["currency"]["gem"]-was["gem"], gems.get(lv,0))
            self.assertEqual(self.p["guild_milestone"], lv//10*10)
        self.assertEqual(self.p["currency"]["gold"]-before["gold"], 20500000)
        self.assertEqual(self.p["currency"]["gem"]-before["gem"], 18500)

    def test_write_failure_restores_all_items_and_both_cursors(self):
        self.at(150)
        snapshot = deepcopy(self.db.data)
        with patch("player_db._AtomicFile.write", side_effect=OSError("simulated full disk")), \
                self.assertLogs(self.server.app.logger, level="ERROR"):
            self.call(1, error=True)
        self.assertEqual(snapshot, self.db.data)
        self.db._load()
        self.assertEqual(self.call()[19], "20500000")
        self.call(1)
        self.assertEqual(self.call()[19], "0")

    def test_simultaneous_daily_taps_pay_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        self.at(150)
        wait = Barrier(2)
        packet = dict(profile="guest-A", character=self.p["character_sn"], action=2, revision=0)
        gold = self.p["currency"]["gold"]
        def tap():
            with self.server.app.test_client() as client:
                wait.wait(timeout=5)
                return client.post("/patch/",json={"pid":91550,"packet":packet}).get_data(as_text=True)[0]
        with ThreadPoolExecutor(max_workers=2) as threads:
            results = [threads.submit(tap) for _ in range(2)]
            self.assertEqual(sorted(r.result(timeout=10) for r in results),["E","G"])
        self.db._load()
        self.assertEqual(self.p["currency"]["gold"]-gold,450000)
        self.assertEqual(self.p["guild_supply_revision"],1)

    def test_old_fully_claimed_account_and_trusted_clock(self):
        self.at(150)
        with self.db.packet():
            self.p["guild_reward_level"] = 151
        with patch("expansion.shop_clock.now", return_value=1780000000):
            self.assertEqual(self.call()[19:23], ["20500000", "18500", "0", "0"])
            self.call(1)
            self.assertEqual(self.guild["coin"], 0)
            self.call(2,1)
            self.clock.return_value += 180*86400
            self.call(2,2,error=True)
            self.assertEqual(self.call()[9], "86400")

    def test_first_key_label_and_actual_delivery(self):
        self.at(90)
        stock = self.items()
        self.assertEqual(self.call()[18], "1 Greater Amber, 1 Expansion Key, 12 Rift Shards")
        self.call(2)
        self.assertEqual(self.items()-stock, {97202:1, 97400:1, 96200:12})
        self.at(110)
        self.assertIn("2 Expansion Keys", self.call()[18])

    def test_guild_thresholds_and_bank_overflow(self):
        from expansion.guild_supply import tier
        self.at(150)
        member = next(iter(self.guild["members"].values()))
        for n, threshold in enumerate((500,1500,3000,5000,8000,12000,18000,25000,40000),2):
            member["contribution"] = threshold-1
            self.assertEqual(tier(self.guild), n-1)
            member["contribution"] = threshold
            self.assertEqual(tier(self.guild), n)
        with self.db.packet():
            self.guild["coin"] = 10000
        self.call(2)
        self.assertEqual((self.guild["coin"],self.guild["supply_reserve"]), (10000,3))
        from WorldUtilities import guilds
        with self.db.packet():
            self.assertEqual(guilds.handle(84119, {}, "guest-A"), {"error_code":0})
        self.clock.return_value += 86400
        self.call(2,1)
        self.assertEqual((self.guild["coin"],self.guild["supply_reserve"]), (9981,0))

    def preview(self, step=0, **extra):
        packet = dict(step=step, action=0, profile="guest-A", character=self.p["character_sn"])
        packet.update(extra)
        return self.c.post("/patch/", json={"pid":91551,"packet":packet}).get_data(as_text=True)

    def summon_mot(self):
        with self.db.packet():
            self.guild["coin"] = 10
        self.send(self.c, 84183, boss_index=750000, boss_level=1)

    def fight_mot(self, level, damage, roll=99):
        self.send(self.c, 84191, boss_index=750000, boss_level=level, friends=[])
        with patch("WorldUtilities.raids.random") as rnd:
            rnd.randrange.return_value = roll
            rnd.choice.return_value = 160021
            self.send(self.c, 84193, attack_damage=damage, helper=[], items_drop=[])
        self.db._load()

    def mot_mail(self):
        return [p for p in self.send(self.c,80701)["post_list"]
                if p["target_character_name"] in ("Mot Guild Raid","Mot Deathly Set")]

    def test_mot_preview_is_read_only_and_bound_to_character(self):
        self.summon_mot()
        before = deepcopy(self.guild)
        self.assertEqual([self.preview(i) for i in range(4)],
                         ["N", "P|1|5|50|0", "P|2|8|100|10", "P|3|15|200|25"])
        for extra in (dict(character=-1), dict(action=1), dict(step=True), dict(mot_earned=3)):
            self.assertTrue(self.preview(**extra).startswith("E|"))
        self.assertEqual(self.guild, before)

    def test_mot_every_roll_and_cross_step_thresholds(self):
        from WorldUtilities.raids import _record_mot
        for level, odds in enumerate((0,10,25), 1):
            for roll in range(100):
                with patch("WorldUtilities.raids.random") as rnd:
                    rnd.randrange.return_value = roll
                    rnd.choice.return_value = 160020
                    record = {}
                    for damage in [0,50000]:
                        _record_mot({"damage":damage},{"mot_step":level},record,
                                    {"TotalHealthPoint":100000},50000)
                        if not damage:
                            self.assertNotIn("mot_earned",record)
                            rnd.randrange.assert_not_called()
                    self.assertEqual(record,dict(mot_earned=level,
                                       mot_damage=[100000 if i==level else 0 for i in (1,2,3)],
                                       mot_bonus=160020 if roll < odds else 0))
                    self.assertEqual(rnd.randrange.call_count, int(odds>0))

    def test_mot_last_hit_overkill_cannot_steal_step_and_legacy_progress(self):
        self.summon_mot()
        self.fight_mot(1,50000)
        self.fight_mot(1,1)
        self.assertEqual(self.preview(),"N")
        self.assertEqual(self.mot_mail(),[])
        self.fight_mot(3,800000,0)
        self.assertEqual(self.preview(),"R|1|5|50|0")
        self.assertEqual(self.send(self.c,84195,boss_index=750000,boss_level=3)["reward_item"]["get_item_count"],5)
        self.clock.return_value += 28800
        self.summon_mot()
        self.fight_mot(1,50000)
        with self.db.packet():
            next(iter(self.guild["raid"]["players"].values())).pop("mot_damage")
        self.fight_mot(3,50000,25)
        self.assertEqual(self.preview(),"R|3|15|200|0")

    def test_mot_step_two_mixed_clear_expiry_mail_exactly_once(self):
        self.summon_mot()
        self.fight_mot(1,50000)
        self.fight_mot(2,1)
        self.fight_mot(3,800000,9)
        self.assertEqual(self.preview(),"R|2|8|100|160021")
        self.clock.return_value += 28800
        for _ in range(2):
            self.send(self.c,84181)
            self.db._load()
            self.assertEqual(sorted((p["attach_item_index"],p["attach_item_count"]) for p in self.mot_mail()),
                             [(160021,1),(160040,8)])
            self.assertEqual(self.send(self.c,84103)["fame"],100)
        self.send(self.c,84195,error=1056,boss_index=750000,boss_level=1)

    def test_mot_step_three_full_inventory_retry_claim_step_one_packet(self):
        self.summon_mot()
        self.fight_mot(3,800000,24)
        claim = dict(boss_index=750000,boss_level=1)
        with self.db.packet():
            for _ in range(self.p["inven_index"] - len(self.p["inventory"])):
                self.db.add_item("guest-A",163025,999,whole_stack=True)
        self.send(self.c,84195,error=324,**claim)
        self.assertEqual(self.mot_mail(),[])
        self.assertEqual(self.send(self.c,84103)["fame"],0)
        self.db._load()
        self.assertEqual(self.preview(),"R|3|15|200|160021")
        with self.db.packet():
            self.p["inven_index"] = 500
        self.assertEqual(self.send(self.c,84195,**claim)["reward_item"]["get_item_count"],15)
        self.db._load()
        self.send(self.c,84195,error=1056,**claim)
        self.assertEqual(self.send(self.c,84103)["fame"],200)
        post, = self.mot_mail()
        self.assertEqual((post["attach_item_index"],post["attach_item_count"]),(160021,1))
        self.send(self.c,80703,post_sn=post["post_sn"])
        self.assertEqual(self.send(self.c,80703,post_sn=post["post_sn"])["item_list"],[])
        self.clock.return_value += 28800
        self.send(self.c,84181)
        self.assertEqual(self.mot_mail(),[])
        self.assertEqual((self.items()[160040],self.items()[160021]),(15,1))
