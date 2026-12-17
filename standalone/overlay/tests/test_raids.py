"""Two-player guild raids with original 251 spawner UID and encrypted BMNet checks."""
from unittest.mock import patch

from test_server import EncryptedBMNet


class MotRaid(EncryptedBMNet):
    boss = dict(boss_index=750000, boss_level=1)

    def setUp(self):
        super().setUp()
        clock = patch("WorldUtilities.guilds.time.time", return_value=1780000000)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.master = self.create("m", "Tess")
        self.member = self.create("a", "Alex")
        self.ms = self.profile(self.master)["character_sn"]
        self.sn = self.profile(self.member)["character_sn"]
        self.send(self.master, 84105, guild_name="Team", emblem=1)
        guild = self.send(self.master, 84103)["guild_sn"]
        self.send(self.member, 84107, guild_sn=guild)
        self.send(self.master, 84111, target_character_sn=self.sn, proc_type=0)
        with self.db.packet():
            self.db.get_player("m")["character_exp"] = 38444
            self.db.set_currency("m", gold=100000)

    def summon(self):
        self.send(self.master, 84117, give_coin=5, trade_type=0)
        self.assertEqual(self.send(self.master, 84183, **self.boss)["remain_guild_coin"], 4)

    def test_permissions_costs_cooldown_and_failure(self):
        self.assertEqual(self.send(self.master, 84181)["raid_type"], 0)
        self.assert_rejected(self.member, 84183, 1110, **self.boss)
        self.assert_rejected(self.master, 84183, 1109, **self.boss)
        self.summon()
        self.assert_rejected(self.master, 84183, 1051, **self.boss)
        self.assert_rejected(self.master, 84185, 1058, **self.boss)
        self.assert_rejected(self.member, 84195, 1056, **self.boss)
        self.assertEqual(self.send(self.member, 84181)["raid_type"], 1)
        self.clock.return_value += 86400
        self.assertEqual(self.send(self.master, 84181)["raid_type"], 3)
        self.assert_rejected(self.member, 84191, 1057, **self.boss)
        self.send(self.master, 84185, **self.boss)
        self.assertEqual(self.send(self.master, 84181)["boss_spawn"][0]["remain_sec"], 3600)
        self.assert_rejected(self.master, 84183, 1051, **self.boss)
        self.clock.return_value += 3600
        self.assertEqual(self.send(self.master, 84183, **self.boss)["remain_guild_coin"], 3)

    def test_two_players_shared_damage_and_one_reward_per_participant(self):
        self.summon()
        roster = self.send(self.master, 84187)["mem_list"]
        self.assertEqual([r["character_sn"] for r in roster], [self.sn])
        self.assert_rejected(self.master, 84191, 1122, friends=[self.sn, self.sn], **self.boss)
        start = self.send(self.master, 84191, friends=[self.sn], **self.boss)
        self.assertEqual([(b["uid"], b["index"], b["spawner_type"]) for b in start["boss_data"]], [
            ("b1b7980f-f738-4733-a474-c6e18b901a67", 179900, 2),
            ("ea5852a0-b088-4238-aff2-dbb59e28f787", 179903, 2)])
        self.assertEqual(start["comrade_data"][0]["comrade_data"]["character_sn"], self.sn)
        self.assertEqual(start["comrade_data"][0]["spawner_type"], 4)
        self.assert_rejected(self.master, 84191, 1051, friends=[], **self.boss)
        self.assert_rejected(self.master, 84193, 9999, attack_damage=15,
                             helper=[dict(character_sn=self.sn, attack_damage=20)])
        self.assert_rejected(self.master, 84193, 9999, attack_damage=20,
                             items_drop=[dict(item_index=160040, item_count=2)])
        drop = next(i for b in start["boss_data"] for i in b["drop_items"])
        self.assertIn(drop["item_index"], (97370, 97371, 97372))
        receipt = self.send(self.master, 84193, attack_damage=50000,
                            helper=[dict(character_sn=self.sn, attack_damage=3000)],
                            items_drop=[drop])
        self.assertEqual(receipt["total_damage"], 50000)
        self.assertEqual(receipt["total_remain_items"][0]["item_index"], drop["item_index"])
        self.assert_rejected(self.master, 84193, 1057, attack_damage=50000)
        self.db._load()
        self.assertEqual(self.send(self.master, 84181)["minus_boss_hp"], 50000)
        self.assertEqual(self.send(self.member, 84181)["help_point"], 3000)
        self.assertEqual(len(self.send(self.member, 84189)["mem_list"]), 2)
        self.send(self.member, 84191, boss_index=750000, boss_level=2, friends=[])
        self.send(self.member, 84193, attack_damage=50000)
        self.assertEqual(self.send(self.master, 84181)["raid_type"], 2)
        self.assert_rejected(self.master, 84185, 1058, **self.boss)
        prize = self.send(self.master, 84195, **self.boss)["reward_item"]
        self.assertEqual((prize["item_index"], prize["get_item_count"]), (160040, 4))
        self.assert_rejected(self.master, 84195, 1056, **self.boss)
        self.send(self.master, 84185, **self.boss)
        self.assertEqual(self.send(self.master, 84181)["raid_type"], 0)
        self.assertEqual(self.send(self.member, 84181)["raid_type"], 2)
        self.send(self.member, 84195, **self.boss)
        self.send(self.member, 84185, **self.boss)
        self.assertEqual(self.send(self.master, 84103)["fame"], 95)
        self.assertEqual(self.send(self.master, 84181)["raid_type"], 0)

    def test_attempts_new_grade_and_disconnected_battle(self):
        self.summon()
        for grade in (1, 2, 3):
            with patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count", return_value=grade) as draw:
                stage = self.send(self.master, 84191, boss_index=750000, boss_level=grade, friends=[])
                draw.assert_called_once_with(world_or_rift=False)
            self.assertEqual([b["index"] for b in stage["boss_data"]], [179899 + grade, 179902 + grade])
            mounted, fallen = stage["boss_data"]
            self.assertEqual(len(mounted["drop_items"]) + len(fallen["drop_items"]), grade)
            self.assertTrue(all(i["item_index"] in (97370, 97372) for i in mounted["drop_items"]))
            self.assertTrue(all(i["item_index"] == 97371 for i in fallen["drop_items"]))
            self.assertEqual([fallen[f"parts{n}_item"]["item_index"] for n in range(1, 4)],
                             [97370, 97371, 97372])
            if grade == 1:
                self.clock.return_value += 301
                self.assert_rejected(self.master, 84193, 1057, attack_damage=5000)
            else:
                self.send(self.master, 84193, attack_damage=0)
        self.assert_rejected(self.master, 84191, 1053, **self.boss)
        self.assertEqual(self.send(self.master, 84181)["play_count"], 3)

    def test_previous_month_gems_and_master_coin_post_are_claimed_once(self):
        self.send(self.master, 84117, give_coin=2, trade_type=0)
        self.send(self.member, 84139)
        self.assertEqual(self.send(self.member, 84135)["list"], [])
        self.clock.return_value += self.send(self.master, 84133)["remain_sec"]
        ranks = self.send(self.member, 84135)
        self.assertEqual(ranks["rank_no"], 1)
        self.assertEqual(sum(p["reward_gem"] for p in ranks["list"]), 500)
        prize = next(p for p in ranks["list"] if p["character_sn"] == self.sn)
        self.assertEqual(prize["reward_gem"], 45)
        before = self.profile(self.member)["character_gem"]
        self.assertEqual(self.send(self.member, 84137)["remain_gem"], before + 45)
        self.assert_rejected(self.member, 84137, 1121)
        self.db._load()
        post = self.send(self.master, 84103)["post"][0]
        self.assertEqual((post["post_type"], post["reward_type"], post["reward_count"]), (103, 101, 100))
        self.assertEqual(self.send(self.member, 84103)["post"], [])
        self.assert_rejected(self.member, 84141, 1110, post_sn=post["post_sn"])
        self.send(self.master, 84141, post_sn=post["post_sn"])
        self.assert_rejected(self.master, 84141, 9999, post_sn=post["post_sn"])
        self.assertEqual(self.send(self.master, 84103)["coin"], 102)
        # WebController.cs case 84120 actually decodes the empty request class.
        with patch.dict(self.names, {84120: "Req_GuildExtendMember"}):
            self.send(self.master, 84119)
        state = self.send(self.master, 84103)
        self.assertEqual((state["limit_count"], state["coin"]), (10, 77))
