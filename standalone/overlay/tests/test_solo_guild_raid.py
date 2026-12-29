"""One private guild using the Android GuildRaidTabControl screen sequence."""
import csv
import os
from unittest.mock import patch

from replay import ROOT
from scripts import local_tables
from test_server import EncryptedBMNet


def table(name):
    with (ROOT / f"DB_Data/SystemData_{name}.csv").open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


class GuildCreationFee(EncryptedBMNet):
    create_guild = dict(guild_name="Sunthorn", guild_info="Camp", emblem=1)

    def test_shortage_validation_exact_cost_and_duplicate(self):
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        c = self.create()
        self.db.set_currency("guest-A", gem=199)
        self.assert_rejected(c, 84105, 302, **self.create_guild)
        self.db.set_currency("guest-A", gem=200)
        self.assert_rejected(c, 84105, 1102, **dict(self.create_guild, emblem=0))
        self.assertEqual(self.send(c, 84105, **self.create_guild)["remain_gem"], 0)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assert_rejected(c, 84105, 1106, **self.create_guild)
        self.assertEqual(self.profile(c)["character_gem"], 0)

    def test_free_local_gem_pack_covers_endgame_guild_once(self):
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        c = self.create()
        self.assertEqual(self.send(c, 80803, index=127500, device_type=2)["remain_gem"], 700)
        self.assertEqual(self.send(c, 84105, **self.create_guild)["remain_gem"], 500)
        self.assert_rejected(c, 84105, 1106, **self.create_guild)
        self.assertEqual(self.profile(c)["character_gem"], 500)

    def test_non_solo_creation_keeps_original_balance(self):
        c = self.create()
        self.db.set_currency("guest-A", gem=75)
        self.assertEqual(self.send(c, 84105, **self.create_guild)["remain_gem"], 75)


class SoloGuildRaid(EncryptedBMNet):
    boss = dict(boss_index=750000, boss_level=1)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.levels = {int(row["Level"]): row for row in table("Player")}
        cls.raid = local_tables.guild("GuildRaid")[0]
        cls.health = {int(m["Index"]): int(m["MaxHP"]) for m in table("Monster")}
        cls.chest = int(table("GuildRaidReward")[0]["RewardItemIndex_Group1"])
        cls.intro = next(r["Contents"] for r in table("Localize_EN") if r["Keyword"] == "GUILDINTRO")

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.now = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.assertEqual(self.send(self.c, 84101)["guild_list"], [])
        # GuildInceptionTabControl.Wake uses the two-line GUILDINTRO as its value.
        created = self.send(self.c, 84105, guild_name="Solaria", guild_info=self.intro, emblem=1)
        self.assertEqual(created["channel_url"], "")
        self.assertEqual(created["remain_gem"], 300)

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.db.list_players(), ["guest-A"])

    def summon(self, level=30):
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = int(self.levels[level]["Start_Exp"])
            self.db.set_currency("guest-A", gold=2000)
        self.assertEqual(self.send(self.c, 84117, trade_type=0, give_coin=2)["remain_gold"], 0)
        self.assertEqual(self.send(self.c, 84183, **self.boss)["remain_guild_coin"], 1)
        helpers = self.send(self.c, 84187)["mem_list"]
        self.assertEqual(len(helpers), 2)
        self.assertTrue(all(m["character_name"].startswith("NPC ") and not m["islogin"]
                            and m["spwan_count"] == 0 for m in helpers))

    def win(self):
        # The summon and result screens default to Step 1. Choose Step 2 in combat.
        self.summon()
        fight = self.send(self.c, 84191, friends=[], boss_index=750000, boss_level=2)
        self.assertEqual(fight["comrade_data"], [])
        hp = sum(self.health[actor["index"]] for actor in fight["boss_data"])
        self.assertEqual(hp, 200000)
        self.send(self.c, 84193, helper=[], attack_damage=hp, items_drop=[])
        self.assertEqual(self.send(self.c, 84181)["raid_type"], 2)

    def test_private_creation_supply_and_first_pledge(self):
        self.reload()
        guild = self.send(self.c, 84103)
        self.assertEqual((guild["grade"], guild["member_count"], guild["coin"]), (0, 1, 0))
        self.assertEqual(guild["introduce"], self.intro)
        self.assertEqual(self.profile(self.c)["guild_sn"], guild["guild_sn"])
        self.assertEqual(self.profile(self.c)["character_gem"], 300)
        self.assertFalse(self.send(self.c, 84109)["invate_able"])
        self.assert_rejected(self.c, 84131, 1115, status=True)
        self.assert_rejected(self.c, 84117, 1125, trade_type=0, give_coin=1)
        self.assert_rejected(self.c, 84183, 1109, **self.boss)
        self.assertEqual(self.send(self.c, 84139)["item_list"][0]["item_index"], 96520)
        self.summon()
        self.reload()
        self.assert_rejected(self.c, 84139, 1120)
        self.assert_rejected(self.c, 84191, 1122, friends=[10], **self.boss)
        self.assertEqual(self.send(self.c, 84181)["play_count"], 0)
        self.assertEqual(self.send(self.c, 84103)["fame"], 11)

    def test_multiline_notice_and_intro_keep_non_text_controls_out(self):
        self.send(self.c, 84125, proc_type=0, text_value="Camp\r\nNotice")
        self.send(self.c, 84125, proc_type=1, text_value="Camp\nIntro")
        self.assert_rejected(self.c, 84125, 1103, proc_type=1, text_value="Camp\x00Intro")
        self.assert_rejected(self.c, 84127, 1131, search_name="Camp\nName")
        self.reload()
        guild = self.send(self.c, 84103)
        self.assertEqual((guild["notice"], guild["introduce"]), ("Camp\nNotice", "Camp\nIntro"))

    def test_solo_attendance_adds_to_existing_tribute_once_per_24_hours(self):
        self.send(self.c, 84139)
        before = self.send(self.c, 84103)
        self.assertEqual((before["fame"], before["attend_time"]), (1, 0))
        self.assertEqual(self.send(self.c, 84121), {"error_code": 0, "contribution": 1})
        self.assert_rejected(self.c, 84121, 1114)
        self.reload()
        info = self.send(self.c, 84103)
        self.assertEqual((info["fame"], info["attend_time"], info["coin"]), (2, 86400, before["coin"]))
        self.now.return_value += 86399
        self.assertEqual(self.send(self.c, 84103)["attend_time"], 1)
        self.assert_rejected(self.c, 84121, 1114)
        self.now.return_value += 1
        self.assertEqual(self.send(self.c, 84121)["contribution"], 1)
        self.reload()
        member, = self.send(self.c, 84129)["member"]
        rank, = self.send(self.c, 84133)["list"]
        self.assertEqual((member["contribution"], rank["guild_fame"]), (3, 3))

    def test_end_button_after_defeat_timer_and_next_summon(self):
        self.summon()
        stage = self.send(self.c, 84191, friends=[], **self.boss)
        pickup = stage["boss_data"][1]["parts1_item"]
        # FailQuest and SuccessQuest both call WebController.FinishRaid.
        receipt = self.send(self.c, 84193, attack_damage=8000, helper=[], items_drop=[pickup])
        self.assertEqual(receipt["total_remain_items"][0]["get_item_count"], 1)
        self.reload()
        mine, = self.send(self.c, 84189)["mem_list"]
        self.assertEqual((mine["attack_point"], mine["help_point"]), (8000, 0))
        self.now.return_value += 28799
        result = self.send(self.c, 84181)
        self.assertEqual((result["raid_type"], result["minus_boss_hp"], result["remain_play_sec"]), (1, 8000, 1))
        self.assert_rejected(self.c, 84183, 1051, **self.boss)
        self.now.return_value += 1
        self.assertEqual(self.send(self.c, 84181)["raid_type"], 0)
        self.assert_rejected(self.c, 84195, 1056, **self.boss)
        self.send(self.c, 84183, **self.boss)
        self.assert_rejected(self.c, 84185, 1058, **self.boss)
        self.assertEqual(self.send(self.c, 84181)["minus_boss_hp"], 0)

    def test_optional_raid_helpers_replay_cancel_and_single_credit(self):
        self.summon()
        friends = self.send(self.c, 80605)["friends_data"]
        offered = self.send(self.c, 84187)["mem_list"]
        selected = [m["character_sn"] for m in sorted(offered, key=lambda m: -m["character_level"])]
        self.assertCountEqual(selected, [m["character_sn"] for m in friends])
        for helper in offered:
            card = self.send(self.c, 80107, character_sn=helper["character_sn"])["character_data"]
            self.assertEqual(card["character_name"], helper["character_name"])
            self.assertEqual(int(self.levels[helper["character_level"]]["Start_Exp"]), card["character_exp"])
        self.assert_rejected(self.c, 84191, 1122, friends=selected[:1] * 2, **self.boss)
        self.assert_rejected(self.c, 84191, 9999, friends=selected + [1], **self.boss)
        self.assert_rejected(self.c, 84191, 1122, friends=[True], **self.boss)
        stage = self.send(self.c, 84191, friends=selected, **self.boss)
        self.assertCountEqual([s["uid"] for s in stage["comrade_data"]],
                              ["091567ed-d031-4dc8-97e2-b7df8ae4edc0", "6457bf99-9a31-48a9-87a9-369532da54cf"])
        self.assertEqual([s["comrade_data"]["character_sn"] for s in stage["comrade_data"]], selected)
        self.assertTrue(all(s["spawner_type"] == 4 and len(s["comrade_data"]["wear_item"]) >= 6
                            for s in stage["comrade_data"]))
        self.reload()
        self.assertEqual(self.send(self.c, 84191, friends=selected, **self.boss), stage)
        self.assert_rejected(self.c, 84191, 1051, friends=[], **self.boss)
        self.assertEqual([m["spwan_count"] for m in self.send(self.c, 84187)["mem_list"]], [1, 1])
        reports = [dict(character_sn=sn, attack_damage=8000) for sn in selected]
        self.assert_rejected(self.c, 84193, 9999, attack_damage=15000, helper=reports)
        self.assert_rejected(self.c, 84193, 9999, attack_damage=20000, helper=reports[:1] * 2)
        self.send(self.c, 84193, attack_damage=20000, helper=reports)
        self.assert_rejected(self.c, 84193, 1057, attack_damage=20000, helper=reports)
        self.assertEqual(self.send(self.c, 84181)["minus_boss_hp"], 20000)

        # Deselect one ally, then both. The scene uses exactly the chosen slots.
        one = self.send(self.c, 84191, friends=selected[1:], **self.boss)
        ally, = one["comrade_data"]
        self.assertEqual(ally["comrade_data"]["character_sn"], selected[1])
        self.assert_rejected(self.c, 84193, 9999, attack_damage=30000, helper=reports[:1])
        self.send(self.c, 84193, attack_damage=30000, helper=reports[1:])
        counts = {m["character_sn"]: m["spwan_count"] for m in self.send(self.c, 84187)["mem_list"]}
        self.assertEqual(counts, {selected[0]: 1, selected[1]: 2})
        self.assertEqual(self.send(self.c, 84191, friends=[], **self.boss)["comrade_data"], [])
        self.send(self.c, 84193, attack_damage=50000, helper=[])
        self.reload()
        self.assertEqual(self.send(self.c, 84181)["raid_type"], 2)
        owner, = self.send(self.c, 84129)["member"]
        participant, = self.send(self.c, 84189)["mem_list"]
        self.assertEqual(participant["character_sn"], owner["character_sn"])
        self.assertEqual((participant["attack_point"], participant["help_point"]), (100000, 0))
        self.assertEqual(self.send(self.c, 80605)["friends_data"], friends)
        self.assertEqual(self.send(self.c, 84195, **self.boss)["reward_item"]["get_item_count"], 5)
        self.assert_rejected(self.c, 84195, 1056, **self.boss)

    def test_solo_and_archive_tables_match_each_profile_without_changing_rewards(self):
        from WorldUtilities import raids
        old = local_tables.guild("GuildRaid", solo_raid=False)
        self.assertEqual(len(old), 3)
        self.assertEqual({(r["LimitBattleCount"], r["LimitHelpChance"]) for r in old}, {(3, 5)})
        pooled = [dict(r, LimitBattleCount=15, LimitHelpChance=15, BattleEndTimer=28800,
                       RaidEndTimer=28800, ResummonTimer=28800) for r in old]
        self.assertEqual(local_tables.guild("GuildRaid"), pooled)
        rewards = local_tables.guild("GuildRaidReward")
        for solo, expected in ((True, pooled), (False, old), (True, pooled)):
            rows, prizes = raids.catalog(ROOT / "DB_Data", solo_raid=solo)
            self.assertEqual(list(rows.values()), expected)
            self.assertEqual(list(prizes.values()), rewards)

    def test_partial_damage_from_a_three_attempt_save_can_finish_mot(self):
        from WorldUtilities import raids

        def fight(n):
            start = self.send(self.c, 84191, **attempt)
            self.assertEqual(len(start["comrade_data"]), 2)
            self.now.return_value += 180
            # WebController.FinishRaid includes both helpers in the reported sum.
            result = self.send(self.c, 84193, attack_damage=7454, helper=helpers)
            self.assertEqual(result["total_damage"], 7454 * n)
            status = self.send(self.c, 84181)
            self.assertEqual(status["play_count"], n)
            self.assertEqual(status["attack_point"], 7454 * n)
            self.assertEqual(status["minus_boss_hp"], min(100000, 7454 * n))
            self.assertEqual(status["raid_type"], 1 if n < 14 else 2)
            if n < 14:
                self.assertEqual(status["remain_play_sec"], (86400 - n * 180 if n <= 3 else 28800 - (n - 3) * 180))
                self.assert_rejected(self.c, 84195, 1056, **self.boss)

        # Use the former table with a private NPC roster, then reopen the
        # same spent raid under the new rules without rewriting any counters.
        old = raids.catalog(ROOT / "DB_Data", solo_raid=False)
        with patch.object(raids, "catalog", return_value=old):
            self.summon(level=63)
            selected = [m["character_sn"] for m in self.send(self.c, 84187)["mem_list"]]
            helpers = [dict(character_sn=sn, attack_damage=900) for sn in selected]
            attempt = dict(self.boss, friends=selected)
            for n in range(1, 4):
                fight(n)
            self.assert_rejected(self.c, 84191, 1053, **attempt)
        self.reload()
        self.assertEqual(self.send(self.c, 84181)["minus_boss_hp"], 22362)
        for n in range(4, 15):
            self.assertEqual([m["spwan_count"] for m in self.send(self.c, 84187)["mem_list"]], [n-1]*2)
            fight(n)
        self.reload()
        self.assert_rejected(self.c, 84191, 1057, **attempt)
        self.assert_rejected(self.c, 84193, 1057, attack_damage=7454, helper=helpers)
        remaining = 28800 - 11 * 180
        self.assertEqual(self.send(self.c, 84181)["remain_play_sec"], remaining)
        prize = self.send(self.c, 84195, **self.boss)["reward_item"]
        self.assertEqual((prize["item_index"], prize["get_item_count"]), (160040, 5))
        self.reload()
        self.assert_rejected(self.c, 84195, 1056, **self.boss)
        guild = self.send(self.c, 84103)
        self.assertEqual((guild["coin"], guild["fame"]), (1, 60))
        self.send(self.c, 84185, **self.boss)
        self.now.return_value += remaining - 1
        self.assert_rejected(self.c, 84183, 1051, **self.boss)
        self.now.return_value += 1
        self.assertEqual(self.send(self.c, 84183, **self.boss)["remain_guild_coin"], 0)
        self.assertEqual(self.send(self.c, 84181)["play_count"], 0)
        self.assertEqual([m["spwan_count"] for m in self.send(self.c, 84187)["mem_list"]], [0, 0])

    def before_last_attempt(self):
        self.summon()
        roster = self.send(self.c, 84187)["mem_list"]
        selected = [m["character_sn"] for m in sorted(roster, key=lambda m: m["character_level"])]
        for n in range(1, 15):
            self.send(self.c, 84191, friends=selected, **self.boss)
            self.assertEqual(self.send(self.c, 84181)["play_count"], n)
            self.send(self.c, 84193, attack_damage=6666, helper=[])
        return selected

    def reopen_last_attempt(self):
        # GuildRaidTabControl checks play_count before opening the picker,
        # disables maxed helpers, then auto-selects the highest levels first.
        self.reload()
        self.assertEqual(self.send(self.c, 84181)["play_count"], 14)
        roster = self.send(self.c, 84187)["mem_list"]
        self.assertTrue(all(m["spwan_count"] == 14 for m in roster))
        return [m["character_sn"] for m in sorted(roster, key=lambda m: -m["character_level"])]

    def test_fifteen_attempts_and_helpers_do_not_award_a_near_miss(self):
        selected = self.before_last_attempt()
        stage = self.send(self.c, 84191, friends=selected, **self.boss)
        reselected = self.reopen_last_attempt()
        self.assertEqual(reselected, selected[::-1])
        self.assert_rejected(self.c, 84191, 1051, friends=selected[:1]*2, **self.boss)
        self.assertEqual(self.send(self.c, 84191, friends=reselected, **self.boss), stage)
        guild, = self.db.data["guilds"].values()
        record, = guild["raid"]["players"].values()
        self.assertEqual((record["plays"], list(guild["raid"]["npc_summons"].values())), (15, [15, 15]))
        self.send(self.c, 84193, attack_damage=6666, helper=[])
        self.assert_rejected(self.c, 84193, 1057, attack_damage=10)
        self.reload()
        status = self.send(self.c, 84181)
        self.assertEqual((status["play_count"], status["minus_boss_hp"], status["raid_type"]), (15, 99990, 1))
        self.assertEqual([m["spwan_count"] for m in self.send(self.c, 84187)["mem_list"]], [15, 15])
        self.assert_rejected(self.c, 84191, 1053, friends=[], boss_index=750000, boss_level=2)
        self.assert_rejected(self.c, 84195, 1056, **self.boss)
        self.now.return_value += 28800
        self.assertEqual(self.send(self.c, 84181)["raid_type"], 0)
        self.assert_rejected(self.c, 84195, 1056, **self.boss)

    def test_last_attempt_retries_can_finish_once_without_another_coin_or_chest_claim(self):
        helpers = self.before_last_attempt()
        stage = self.send(self.c, 84191, friends=helpers, **self.boss)
        for _ in range(2):
            resumed = self.reopen_last_attempt()
            self.assertEqual(self.send(self.c, 84191, friends=resumed, **self.boss), stage)
        remaining = 100000 - 14 * 6666
        result = self.send(self.c, 84193, attack_damage=remaining,
                           helper=[dict(character_sn=sn, attack_damage=500) for sn in helpers])
        self.assertEqual(result["total_damage"], 100000)
        self.reload()
        status = self.send(self.c, 84181)
        self.assertEqual((status["raid_type"], status["play_count"], status["attack_point"]), (2, 15, 100000))
        self.assert_rejected(self.c, 84193, 1057, attack_damage=remaining)
        self.assertEqual(self.send(self.c, 84195, **self.boss)["reward_item"]["get_item_count"], 5)
        self.assert_rejected(self.c, 84195, 1056, **self.boss)
        self.assertEqual(self.send(self.c, 84103)["coin"], 1)

    def test_last_attempt_preserves_party_and_refreshes_expired_buffs_without_extending_time(self):
        helpers = self.before_last_attempt()
        echo = self.send(self.c, 82205, index=185040)["get_buff"]
        self.now.return_value += echo["remain_sec"] - 1
        request = dict(self.boss, boss_level=2, friends=helpers[:1])
        stage = self.send(self.c, 84191, **request)
        self.assertEqual(stage["character_buff"], [dict(type=101, remain_sec=1)])
        self.now.return_value += 299
        self.assertEqual(self.reopen_last_attempt(), helpers[:1])
        self.assert_rejected(self.c, 84191, 1051, **dict(request, boss_level=1))
        self.assert_rejected(self.c, 84191, 1051, **dict(request, friends=helpers[1:]))
        self.assertEqual(self.send(self.c, 84191, **request), dict(stage, character_buff=[]))
        self.now.return_value += 1
        self.assertEqual(self.send(self.c, 84181)["play_count"], 15)
        self.assert_rejected(self.c, 84191, 1053, **request)
        self.assert_rejected(self.c, 84193, 1057, attack_damage=100000)
        self.assertEqual(self.send(self.c, 84103)["coin"], 1)

    def test_last_attempt_superseded_before_reopening_raid(self):
        helpers = self.before_last_attempt()
        self.send(self.c, 84191, friends=helpers, **self.boss)
        self.send(self.c, 80407, quest_index=20001, quest_level=1)
        self.reload()
        # 84181 is the first raid packet. No stale session can enable Start.
        self.assertEqual(self.send(self.c, 84181)["play_count"], 15)
        self.assertEqual([m["spwan_count"] for m in self.send(self.c, 84187)["mem_list"]], [15, 15])
        self.assert_rejected(self.c, 84191, 1053, friends=helpers, **self.boss)
        self.assert_rejected(self.c, 84193, 1057, attack_damage=10000)
        self.assertEqual(self.send(self.c, 80403, quest=[True]*3)["quest_index"], 20001)

    def test_last_attempt_without_helpers_stops_at_raid_deadline(self):
        self.before_last_attempt()
        self.now.return_value += 28800 - 5
        stage = self.send(self.c, 84191, friends=[], **self.boss)
        self.assertEqual(self.reopen_last_attempt(), [])
        self.assertEqual(self.send(self.c, 84191, friends=[], **self.boss), stage)
        self.now.return_value += 5
        info = self.send(self.c, 84181)
        self.assertEqual((info["raid_type"], info["play_count"]), (0, 0))
        self.assert_rejected(self.c, 84193, 1057, attack_damage=10000)
        self.assert_rejected(self.c, 84195, 1056, **self.boss)

    def test_raid_summon_limit_matches_the_picker_and_resets_for_next_boss(self):
        self.summon()
        first, second = self.send(self.c, 84187)["mem_list"]
        sn = first["character_sn"]
        limit = local_tables.guild("GuildRaid")[0]["LimitHelpChance"]
        # Restore a spent helper independently to exercise the picker check
        # before the owner's own attempt budget is exhausted.
        with self.db.packet():
            guild, = self.db.data["guilds"].values()
            guild["raid"]["npc_summons"] = {str(sn): limit}
        self.reload()
        self.assertEqual(self.send(self.c, 84187)["mem_list"], [dict(first, spwan_count=limit), second])
        self.assert_rejected(self.c, 84191, 1055, friends=[sn], **self.boss)
        self.send(self.c, 84191, friends=[second["character_sn"]], boss_index=750000, boss_level=2)
        self.send(self.c, 84193, attack_damage=100000, helper=[])
        self.send(self.c, 84195, **self.boss)
        self.now.return_value += int(self.raid["RaidEndTimer"])
        self.send(self.c, 84185, **self.boss)
        self.send(self.c, 84183, **self.boss)
        self.assertEqual(self.send(self.c, 84187)["mem_list"], [first, second])

    def test_success_reward_appraisal_and_end_button_after_timer(self):
        self.win()
        prize = self.send(self.c, 84195, **self.boss)["reward_item"]
        self.assertEqual((prize["item_index"], prize["get_item_count"]), (self.chest, 8))
        self.reload()
        self.assert_rejected(self.c, 84195, 1056, **self.boss)
        opened = self.send(self.c, 80239, inven_sn=prize["inven_sn"], item_index=self.chest)
        self.assertEqual(opened["remain_item"]["item_count"], 7)
        self.assertEqual(opened["get_item"]["get_item_count"], 1)
        info = self.send(self.c, 84181)
        self.assertTrue(info["getrewad"])
        self.now.return_value += info["remain_play_sec"]
        self.send(self.c, 84185, **self.boss)
        self.reload()
        self.assertEqual(self.send(self.c, 84181)["raid_type"], 0)
        self.assertEqual(self.inventory(self.c)[prize["inven_sn"]]["item_count"], 7)
        self.assertEqual(self.send(self.c, 84103)["fame"], 110)

    def test_nearly_full_chests_do_not_split_a_single_slot_receipt(self):
        old = self.db.add_item("guest-A", self.chest, 98)["inven_sn"]
        self.win()
        prize = self.send(self.c, 84195, **self.boss)["reward_item"]
        self.assertNotEqual(prize["inven_sn"], old)
        self.assertEqual((prize["item_count"], prize["get_item_count"]), (8, 8))
        self.reload()
        self.assert_rejected(self.c, 84195, 1056, **self.boss)
        inventory = self.inventory(self.c)
        self.assertEqual(inventory[old]["item_count"], 98)
        self.assertEqual(inventory[prize["inven_sn"]]["item_count"], 8)

    def test_full_inventory_does_not_spend_reward_before_freeing_space(self):
        self.win()
        player = self.db.get_player("guest-A")
        free = player["inven_index"] - len(player["inventory"])
        filler = self.db.add_item("guest-A", 30000, free)
        self.assert_rejected(self.c, 84195, 324, **self.boss)
        self.reload()
        self.assertFalse(self.send(self.c, 84181)["getrewad"])
        self.send(self.c, 80213, items=[dict(inven_sn=filler["inven_sn"], item_index=30000, item_count=1)])
        self.assertEqual(self.send(self.c, 84195, **self.boss)["reward_item"]["item_count"], 8)
        self.assertEqual(self.send(self.c, 84103)["fame"], 110)

    def test_overkill_does_not_give_negative_previous_damage_or_extra_credit(self):
        self.summon()
        previous = 0
        for n, damage in enumerate((52000, 51000), 1):
            self.send(self.c, 84191, friends=[], **self.boss)
            finish = self.send(self.c, 84193, helper=[], attack_damage=damage, items_drop=[])
            # GuildRaidEnd.SetData subtracts the recorder's full hit sum.
            self.assertEqual(finish["total_damage"] - damage, previous)
            previous += damage
            self.reload()
            raid = self.send(self.c, 84181)
            credited = n * int(self.raid["MaxContribution"])
            self.assertEqual((raid["attack_point"], raid["minus_boss_hp"]), (credited, credited))

    def test_mot_last_second_win_unclaimed_goes_to_inbox_once(self):
        self.summon()
        self.assertEqual(self.send(self.c,84181)['remain_play_sec'],28800)
        self.now.return_value+=28798
        self.send(self.c,84191,friends=[],boss_index=750000,boss_level=2)
        self.now.return_value+=1
        self.send(self.c,84193,helper=[],attack_damage=200000,items_drop=[])
        status=self.send(self.c,84181)
        self.assertEqual((status['raid_type'],status['remain_play_sec'],status['boss_spawn'][0]['remain_sec']),(2,1,1))
        self.assert_rejected(self.c,84183,1051,**self.boss)
        self.now.return_value+=1
        self.reload()
        self.assertEqual(self.send(self.c,84183,**self.boss)['remain_guild_coin'],0)
        self.assertEqual(self.send(self.c,84181)['remain_play_sec'],28800)
        self.assertEqual(self.send(self.c,84103)['fame'],110)
        self.assert_rejected(self.c,84195,1056,**self.boss)
        self.reload()
        posts=[m for m in self.send(self.c,80701)['post_list'] if m['target_character_name']=='Mot Guild Raid']
        self.assertEqual([(m['attach_item_index'],m['attach_item_count']) for m in posts],[(self.chest,8)])
        self.send(self.c,80703,post_sn=posts[0]['post_sn'])
        self.assertEqual(self.send(self.c,80703,post_sn=posts[0]['post_sn'])['item_list'],[])
        self.assertEqual(sum(i['item_count'] for i in self.inventory(self.c).values() if i['item_index']==self.chest),8)

    def test_mot_no_duplicate_mail_or_extra_wait_when_claimed(self):
        self.summon()
        self.now.return_value+=7200
        self.send(self.c,84191,friends=[],boss_index=750000,boss_level=2)
        self.send(self.c,84193,helper=[],attack_damage=200000,items_drop=[])
        self.assertEqual(self.send(self.c,84181)['remain_play_sec'],21600)
        self.send(self.c,84195,**self.boss)
        self.now.return_value+=21599
        self.reload()
        self.assert_rejected(self.c,84183,1051,**self.boss)
        self.now.return_value+=1
        self.send(self.c,84185,**self.boss)
        self.send(self.c,84183,**self.boss)
        self.assertEqual(self.send(self.c,84103)['fame'],110)
        self.assertFalse([m for m in self.send(self.c,80701)['post_list'] if m['target_character_name']=='Mot Guild Raid'])

    def test_mot_migrates_old_result_without_resetting_wait_or_chests(self):
        self.win()
        with self.db.packet():
            guild,=self.db.data['guilds'].values()
            guild['raid'].pop('mot_ready_at')
            guild['raid']['expires']=self.now.return_value+86400
            guild['raid_next_at']=self.now.return_value+3600
        self.now.return_value+=28799
        self.reload()
        self.assertEqual(self.send(self.c,84181)['remain_play_sec'],1)
        self.now.return_value+=1
        self.send(self.c,84185,**self.boss)
        self.assertEqual(self.send(self.c,84181)['boss_spawn'],[])
        posts=[m for m in self.send(self.c,80701)['post_list'] if m['target_character_name']=='Mot Guild Raid']
        self.assertEqual(len(posts),1)
