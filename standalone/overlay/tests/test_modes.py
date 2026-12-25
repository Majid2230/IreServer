"""Recoverability, calendar boundaries and cooperative actions through the wire API."""
from datetime import datetime, timezone
from unittest.mock import patch

from test_server import EncryptedBMNet

MONDAY = int(datetime(2026, 12, 14, 12, tzinfo=timezone.utc).timestamp())


class Modes(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        timer = patch("time.time", return_value=MONDAY)
        self.clock = timer.start()
        self.addCleanup(timer.stop)
        plunder = patch("QuestsHandlers.plunder.time", self.clock)
        plunder.start()
        self.addCleanup(plunder.stop)
        self.c = self.create()

    def friend(self):
        other = self.create("guest-B", "Ash")
        sn = self.profile(other)["character_sn"]
        self.send(self.c, 80607, character_sn_res=sn)
        self.send(other, 80609, request_sn=self.profile(self.c)["character_sn"], is_accept=True)
        return other, sn

    def unlock(self, client):
        self.send(client, 80407, quest_index=20001, quest_level=1)
        self.send(client, 80403)

    def test_cooperative_rift_reload_timeout_shared_capacity_and_reward(self):
        c = self.c
        other, friend = self.friend()
        self.unlock(c)
        self.unlock(other)
        self.db.adjust_currency("guest-A", gem=1000)
        self.send(c, 82005, crack_index=175000, is_gem=True)
        self.send(other, 82007, crack_index=175000)
        req = dict(crack_index=175000, friends=[friend])
        start = self.send(c, 82009, **req)
        self.db._load()
        self.assertEqual(self.send(c, 82009, **req), start)
        self.assertEqual(self.send(c, 80605)["friends_data"][0]["summon_date"], "2026-12-15T12:00:00Z")
        self.assert_rejected(c, 80611, 707, character_sn_friend=friend)
        self.clock.return_value += 600
        self.assert_rejected(c, 82015, 9997)
        self.assertEqual(self.send(c, 82003)["cracks_data"][0]["play_end_sec"], 3000)
        self.assert_rejected(c, 82009, 704, **req)
        self.send(c, 82009, crack_index=175000)
        self.send(c, 82015)
        self.send(other, 82009, crack_index=175000)
        self.send(other, 82015)
        self.assert_rejected(other, 82015, 9997)
        self.assertEqual(sum(m["post_type"] == 13 for m in self.send(c, 80701)["post_list"]), 1)
        self.db.set_currency("guest-A", gem=29)
        self.assert_rejected(c, 80615, 302)
        self.db.set_currency("guest-A", gem=30)
        reset = self.send(c, 80615)
        self.assertEqual(reset["remain_gem"], 0)
        self.assertEqual(reset["friends_data"][0]["summon_date"], "1970-01-01T00:00:00Z")
        self.assert_rejected(c, 80615, 1010)

    def test_world_boss_timer_bonus_mail_grade_and_guild(self):
        c = self.c
        self.send(c, 84105, guild_name="Fir", emblem=1)
        self.db.set_currency("guest-A", bone=2000, gem=100)
        boss = dict(boss_index=176000)
        timers = {b["index"]: b["remain_sec"] for b in self.send(c, 82501)["boss"]}
        self.assertEqual(timers, {176000: 43200, 176010: 0, 176020: 0, 176030: 0, 176040: 0})
        for grade in [1, 2]:
            for _ in range(3):
                start = self.send(c, 82704, boss_grade=grade, **boss)
                self.assertEqual(self.send(c, 82704, boss_grade=grade, **boss), start)
                result = self.send(c, 82710)
            self.assertEqual(result["level_up_type"], 2)
        self.assertEqual(self.send(c, 84103)["fame"], 3*3 + 3*5)
        self.assertEqual(self.profile(c)["character_gem"], 100)
        posts = [p for p in self.send(c, 80701)["post_list"] if p["post_type"] == 150]
        self.assertEqual([p["attach_item_count"] for p in posts], [200, 200])
        self.assertEqual([p["day_count"] for p in posts], [16, 22])
        self.assertEqual(self.send(c, 80703, post_sn=posts[0]["post_sn"])["remain_gem"], 300)
        self.assertEqual(self.send(c, 80703, post_sn=posts[0]["post_sn"])["remain_gem"], 300)
        first = self.send(c, 82702, **boss)
        self.assertEqual((first["boss_grade"], first["remain_free_grade_down_sec"], first["remain_gem"]), (2, 86400, 300))
        self.db.set_currency("guest-A", gem=29)
        self.assert_rejected(c, 82702, 302, **boss)
        self.db.set_currency("guest-A", gem=30)
        self.assertEqual(self.send(c, 82702, **boss)["remain_gem"], 0)
        for _ in range(3):
            self.send(c, 82704, boss_grade=1, **boss)
            result = self.send(c, 82710)
        self.assertEqual(result["level_up_type"], 1)
        self.assertEqual(len([p for p in self.send(c, 80701)["post_list"] if p["post_type"] == 150]), 1)
        self.clock.return_value += 86400
        self.assertEqual(self.send(c, 82700, **boss)["remain_free_level_down_sec"], 0)
        self.assertEqual(self.send(c, 82501)["boss"][1]["remain_sec"], 43200)

    def test_boon_payment_and_superseded_run(self):
        c = self.c
        self.friend()
        self.db.set_currency("guest-A", bone=100)
        self.send(c, 80407, quest_index=20001, quest_level=1)
        stage = self.send(c, 82704, boss_index=176000, boss_grade=1)
        self.assertTrue(stage["comrade_data"])
        serial = stage["comrade_data"][0]["comrade_data"]["character_sn"]
        self.assert_rejected(c, 82710, 1010, summonedCompanions=[serial])
        self.assert_rejected(c, 80403, 9997)
        self.assertEqual(self.send(c, 80221, use_type=307, trade_type=2)["remain_count"], 88)
        self.assert_rejected(c, 80221, 1010, use_type=307, trade_type=2)
        self.assert_rejected(c, 82710, 1010, summonedCompanions=[serial, serial])
        self.send(c, 82710, summonedCompanions=[serial])
        self.assertFalse(self.send(c, 82704, boss_index=176000, boss_grade=1)["comrade_data"])
        self.clock.return_value += 300
        self.assert_rejected(c, 82710, 9997)
        self.assert_rejected(c, 80221, 9997, use_type=305, trade_type=1)
        self.clock.return_value = MONDAY + 86400
        self.assertTrue(self.send(c, 82704, boss_index=176000, boss_grade=1)["comrade_data"])

    def test_despair_tickets_summon_revive_and_daily_reset(self):
        c = self.c
        self.friend()
        req = dict(despair_index=270001, despair_lev=1)
        self.db.set_currency("guest-A", gem=119, bone=5)
        self.send(c, 83103, **req)
        self.assertEqual(self.send(c, 83113, use_type=307, trade_type=2)["remain_count"], 0)
        self.assert_rejected(c, 83113, 1010, use_type=307, trade_type=2)
        self.assert_rejected(c, 83113, 302, use_type=305, trade_type=1)
        self.db.set_currency("guest-A", gem=120)
        self.assertEqual(self.send(c, 83113, use_type=305, trade_type=1)["remain_gem"], 0)
        self.assert_rejected(c, 83113, 502, use_type=305, trade_type=1)
        self.send(c, 83107)
        for _ in range(4):
            self.send(c, 83103, **req)
            self.send(c, 83107)
        self.assert_rejected(c, 83103, 1017, **req)
        self.send(c, 83111)
        self.assert_rejected(c, 83111, 1018)
        self.send(c, 83103, **req)
        self.clock.return_value += 120
        self.assert_rejected(c, 83105, 9997, despair_index=270001, despair_level=1)
        self.clock.return_value += 86400
        state = self.send(c, 83101)
        self.assertEqual((state["try_count"], state["reset_count"]), (0, 0))
        self.send(c, 83103, **req)
        self.send(c, 83105, despair_index=270001, despair_level=1)
        self.assert_rejected(c, 83103, 1018, **req)

    def test_echo_price_duration_and_marked_legacy_timers(self):
        c = self.c
        with self.db.packet():
            p = self.db.get_player("guest-A")
            p["exped_state"] = dict(buffs=dict(infinite=True, eco_end_ts=MONDAY+50*365*86400,
                                                temple_end_ts=MONDAY+50*365*86400))
        self.assertEqual(self.send(c, 82507)["character_buff"], [])
        self.assert_rejected(c, 82217, 851)
        self.send(c, 82205, index=185040)
        self.assertEqual(self.send(c, 82501)["eco_expedition"], 0)
        self.db.set_currency("guest-A", gem=700)
        self.assertEqual(self.send(c, 82217)["remain_gem"], 500)
        self.db._load()
        second = self.send(c, 82217)
        self.assertEqual(second["remain_gem"], 0)
        self.assertEqual(second["character_buff"], dict(type=101, remain_sec=21600))
        self.assertEqual(self.send(c, 82501)["eco_expedition"], 2)
        self.assert_rejected(c, 82217, 302)
        self.clock.return_value += 43200
        self.assertEqual(self.send(c, 82501)["eco_expedition"], 0)
        self.assertEqual(self.send(c, 82507)["character_buff"], [])

    def test_daily_leaderboards_and_player_results_reset(self):
        c = self.c
        _, sn = self.friend()
        req = dict(target_character_sn=sn, quest_index=29700, quest_level=1, use_bone=5)
        self.send(c, 80555, **req)
        self.send(c, 80559)
        self.assert_rejected(c, 80555, 653, **req)
        self.send(c, 82101, bm_index=177002)
        self.send(c, 82107, play_time_sec=15.25)
        self.assertEqual(len(self.send(c, 82109, bm_index=177002)["ranks"]), 1)
        self.clock.return_value += 86400
        self.assertEqual(self.send(c, 82109, bm_index=177002)["ranks"], [])
        self.assertFalse(self.send(c, 80551)["salvation_data"][0]["isplay"])
        self.send(c, 80555, **req)
        self.send(c, 80561)

    def test_legacy_orphaned_attempts_cannot_pay_out(self):
        c = self.c
        self.unlock(c)
        self.send(c, 82005, crack_index=175000, is_gem=True)
        self.send(c, 82009, crack_index=175000)
        before = self.profile(c)
        with self.db.packet():
            p = self.db.get_player("guest-A")
            del p["battle"]
            p["world_bosses"] = {"176000": dict(index=176000, grade=1, active=True,
                                               top=1, tries=1, last_open=MONDAY, clear_count=0)}
            p["quests"]["active"] = dict(quest_index=20001, quest_level=1)
        self.db._load()
        c, _ = self.login("guest-A")
        for pid in (82710, 80403, 82015):
            self.assert_rejected(c, pid, 9997)
        self.assertEqual(self.profile(c), before)
        self.send(c, 82009, crack_index=175000)
        self.send(c, 82015)
        self.assert_rejected(c, 82015, 9997)

    def test_plunder_retry_and_timeout_release_the_defender(self):
        owner = self.create("guest-B", "Elm")
        c = self.c
        self.send(c, 82603, expedition_index=185010)
        req = dict(expedition_index=185010, target_character_sn=self.profile(owner)["character_sn"])
        start = self.send(c, 82605, **req)
        self.db._load()
        self.assertEqual(start, self.send(c, 82605, **req))
        self.assert_rejected(owner, 82205, 1013, index=185010)
        self.clock.return_value += 300
        self.assert_rejected(c, 82609, 9997)
        self.assertEqual(self.send(owner, 82205, index=185010)["get_gold"], 8000)
        self.assert_rejected(owner, 82205, 1007, index=185010)
