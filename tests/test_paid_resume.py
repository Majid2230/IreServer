"""Android menu re-entry with paid solo encounters across a UTC rollover.

The English client calls Plunder "Raid". Before retrying, collect ready
resources on the Battle map by tapping Catacomb for Bone Shards or Quarry
for gold. Open Raid, use Search on the original facility, then Select and
Begin Raid. Search Again purchases new targets and replaces the old fight.
"""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class PaidResume(EncryptedBMNet):
    boss = dict(boss_index=176000, boss_grade=1)
    rift = dict(crack_index=175000, crack_level=1)
    mine = dict(expedition_index=185010)

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=20600 * 86400 - 15))
        self.c = self.create()
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"].update(
                {"20001:1": True, "20014:1": True, "20039:1": True, "20050:1": True})
        self.helpers = [f["character_sn"] for f in self.send(self.c, 80605)["friends_data"]]
        self.assertEqual(len(self.helpers), 2)

    def relogin(self, advance=20):
        self.clock.return_value += advance
        self.db._load()
        self.c, _ = self.login("guest-A")
        profile = self.profile(self.c)
        self.inventory(self.c)
        self.send(self.c, 82507)
        self.send(self.c, 82501)
        return profile

    def expires(self):
        return self.db.get_player("guest-A")["battle"]["expires"]

    def cooldowns(self):
        return {f["character_sn"]: f["summon_date"] for f in self.send(self.c, 80605)["friends_data"]}

    def test_interrupted_last_bones_refund_once_then_new_boss_can_finish_once(self):
        self.db.set_currency("guest-A", bone=7)
        self.send(self.c, 82005, crack_index=175000, is_gem=True)
        before = self.profile(self.c)
        items = self.inventory(self.c)
        self.assertEqual(self.send(self.c, 82704, **self.boss)["remain_bone"], 0)
        # Camp, status and profile polls are not a new Android session.
        self.send(self.c, 10001, device_uid="guest-A")
        self.send(self.c, 82507)
        self.assertEqual(self.profile(self.c)["character_bone"], 0)

        expected = dict(before, character_gold=before["character_gold"] + 1500,
                        character_gem=before["character_gem"] + 25,
                        character_mileage=before["character_mileage"] + 25)
        self.assertEqual(self.relogin(), expected)
        self.assert_rejected(self.c, 82710, 9997)
        self.assert_rejected(self.c, 82708, 9997)
        self.assertEqual(self.relogin(301), expected)
        self.assertEqual(self.inventory(self.c), items)
        self.assertEqual(self.send(self.c, 82003)["cracks_data"][0]["play_end_sec"], 3600-321)
        stage = self.send(self.c, 82704, **self.boss)
        self.assertTrue(stage["is_first_try"])
        self.assertEqual(stage["remain_bone"], 0)
        self.assertEqual(self.send(self.c, 82704, **self.boss), stage)
        self.assertEqual(self.send(self.c, 82710)["ClearCount"], 1)
        self.assert_rejected(self.c, 82710, 9997)
        self.assertEqual(self.relogin(301)["character_bone"], 0)

    def test_cancellation_restores_prior_attempt_count_not_a_new_first_try(self):
        self.db.set_currency("guest-A", bone=14)
        self.send(self.c, 82704, **self.boss)
        self.send(self.c, 82708)
        self.assertFalse(self.send(self.c, 82704, **self.boss)["is_first_try"])
        self.assertEqual(self.relogin()["character_bone"], 7)
        self.assertFalse(self.send(self.c, 82704, **self.boss)["is_first_try"])
        self.assertEqual(self.relogin(300)["character_bone"], 0)
        self.assert_rejected(self.c, 82710, 9997)

    def test_relogin_preserves_paid_encounter_if_affordable_and_refreshes_live_data(self):
        self.db.set_currency("guest-A", bone=14)
        stage = self.send(self.c, 82704, **self.boss)
        expiry = self.expires()
        self.assertEqual(self.relogin()["character_bone"], 7)
        blessing = self.send(self.c, 82205, index=185000)["get_buff"]
        bones = self.send(self.c, 82205, index=185020)["remain_bone"]
        retry = self.send(self.c, 82704, **self.boss)
        self.assertEqual(retry, dict(stage, remain_bone=bones, character_buff=[blessing]))
        self.assertEqual(self.expires(), expiry)
        self.assertEqual(self.send(self.c, 82710)["ClearCount"], 1)
        self.assertEqual(self.profile(self.c)["character_bone"], bones)

    def test_reentry_preserves_revive_evidence_until_campaign_or_boss_attempt_ends(self):
        clean = dict(isdamage=False, recovery_use_count=0, revive_use_count=0, quest=[True]*3)
        self.db.set_currency("guest-A", gem=500, bone=28)
        for create, finish, req, trade in (
                (80407, 80403, dict(quest_index=20001, quest_level=1), -1),
                (82704, 82710, self.boss, 1)):
            with self.subTest(create=create):
                stage = self.send(self.c, create, **req)
                self.send(self.c, 80221, use_type=305, trade_type=trade)
                expiry = self.expires()
                # Two fresh scenes, no further death. The new recorder alone
                # has no evidence of the original revive.
                for _ in range(2):
                    self.relogin(1)
                    self.assertEqual(self.send(self.c, create, **req), stage)
                    self.assertEqual(self.expires(), expiry)
                self.db._load()
                result = self.send(self.c, finish, **clean)
                self.assertEqual(result["clear_rank"], 2)
                self.assertFalse(any(row["index"] == 123500 for row in result["achieve_update_datas"]))
                self.assertNotIn("battle", self.db.get_player("guest-A"))
                # A different attempt must remain eligible, even on re-entry.
                fresh = self.send(self.c, create, **req)
                self.relogin(1)
                self.assertEqual(self.send(self.c, create, **req), fresh)
                self.assertEqual(self.send(self.c, finish, **clean)["clear_rank"], 1)

    def test_campaign_revive_potion_on_android_reentry_only(self):
        req = dict(quest_index=20001, quest_level=1)
        potion = dict(use_type=305, trade_type=-1)
        stage = self.send(self.c, 80407, **req)
        self.send(self.c, 80221, **potion)
        expiry = self.expires()
        self.assertEqual(self.send(self.c, 80407, **req), stage)
        self.assert_rejected(self.c, 80221, 9999, **potion)
        self.relogin(1)
        self.assertEqual(self.send(self.c, 80407, **req), stage)
        self.assertEqual(self.expires(), expiry)
        self.send(self.c, 80221, **potion)
        self.assertEqual(self.send(self.c, 80407, **req), stage)
        self.assert_rejected(self.c, 80221, 9999, **potion)
        self.assertFalse(self.send(self.c, 80403)["is_new_clear"])

    def test_world_boss_revives_match_fresh_scene_only_on_android_reentry(self):
        self.db.set_currency("guest-A", bone=14, gold=100000, gem=500)
        start = self.send(self.c, 82704, **self.boss)
        revive = dict(use_type=305, trade_type=1)
        gems = self.send(self.c, 80221, **revive)["remain_gem"]
        self.send(self.c, 10001, device_uid="guest-A")
        self.assertEqual(self.send(self.c, 82704, **self.boss), start)
        self.assertEqual(self.send(self.c, 80221, **revive)["remain_gem"], gems - 40)
        expiry = self.expires()
        self.assertEqual(self.relogin(1)["character_bone"], 7)
        self.assert_rejected(self.c, 82704, 403, boss_index=176000, boss_grade=2)
        self.assertEqual(self.send(self.c, 82704, **self.boss), start)
        self.assertEqual(self.expires(), expiry)
        self.assertEqual(self.send(self.c, 80221, **revive)["remain_gem"], gems - 60)
        self.assertEqual(self.send(self.c, 82704, **self.boss), start)
        self.assertEqual(self.send(self.c, 80221, **revive)["remain_gem"], gems - 100)
        self.relogin(1)
        self.assertEqual(self.send(self.c, 82704, **self.boss), start)
        self.send(self.c, 80221, use_type=305, trade_type=0)
        self.assertEqual(self.send(self.c, 82710)["ClearCount"], 1)

    def test_no_refund_after_use_or_for_an_unverified_or_shared_entry(self):
        for reason in ("revived", "legacy", "shared", "superseded"):
            with self.subTest(reason=reason):
                self.db.set_currency("guest-A", bone=7)
                self.send(self.c, 82704, **self.boss)
                if reason == "revived":
                    self.send(self.c, 80221, use_type=305, trade_type=1)
                if reason == "legacy":
                    with self.db.packet():
                        self.db.get_player("guest-A")["battle"].pop("boss_payment")
                if reason == "superseded":
                    self.send(self.c, 80407, quest_index=20001, quest_level=1)
                with patch.dict(os.environ, IRE_SOLO="0" if reason == "shared" else "1"):
                    self.assertEqual(self.relogin()["character_bone"], 0)
                if reason == "superseded":
                    self.assert_rejected(self.c, 82710, 9997)
                    self.send(self.c, 80405)
                else:
                    self.send(self.c, 82708)

    def test_rift_helper_reselection_keeps_the_paid_party_cooldown_and_deadline(self):
        self.send(self.c, 82005, crack_index=175000, is_gem=True)
        stage = self.send(self.c, 82009, **self.rift, friends=self.helpers[:1])
        expiry, cooldowns = self.expires(), self.cooldowns()
        self.assert_rejected(self.c, 82009, 9999, **self.rift, friends=[])
        self.relogin()
        self.assertEqual(self.send(self.c, 82003)["cracks_data"][0]["play_end_sec"], 3580)
        self.assertEqual(self.cooldowns(), cooldowns)
        blessing = self.send(self.c, 82205, index=185000)["get_buff"]
        for friends in ([], self.helpers[1:], self.helpers[:1]):
            retry = self.send(self.c, 82009, **self.rift, friends=friends)
            self.assertEqual(retry, dict(stage, character_buff=[blessing]))
        for invalid in ([99999], self.helpers[1:] * 2, [True]):
            self.assert_rejected(self.c, 82009, 704, **self.rift, friends=invalid)
        self.assertEqual(self.cooldowns(), cooldowns)
        self.assertEqual(self.expires(), expiry)
        self.clock.return_value = expiry
        self.assert_rejected(self.c, 82015, 9997)
        self.assert_rejected(self.c, 82009, 704, **self.rift, friends=self.helpers[:1])
        self.assertEqual(self.send(self.c, 82003)["cracks_data"][0]["play_end_sec"], 3000)

    def test_rift_revives_match_fresh_android_scene_once_per_reentry(self):
        self.db.set_currency("guest-A", gem=10000, gold=1000000)
        opened = self.send(self.c, 82005, crack_index=175000, is_gem=True)
        serial = opened["cracks_data"][0]["crack_sn"]
        stage = self.send(self.c, 82009, **self.rift, friends=self.helpers[:1])
        gold = dict(use_type=305, trade_type=0)
        gems = dict(use_type=305, trade_type=1)
        initial = self.profile(self.c)["character_gem"]
        self.assertEqual(self.send(self.c, 80221, **gems)["remain_gem"], initial-20)
        # Status polls, profile reads and duplicate creates are not restarts.
        self.send(self.c, 10001, device_uid="guest-A")
        self.assertEqual(self.profile(self.c)["character_gem"], initial-20)
        self.assertEqual(self.send(self.c, 82009, **self.rift, friends=self.helpers[:1]), stage)
        self.assert_rejected(self.c, 80221, 9999, **gold)
        self.assertEqual(self.send(self.c, 80221, **gems)["remain_gem"], initial-60)
        expires, cooldowns = self.expires(), self.cooldowns()
        self.relogin(5)
        self.assert_rejected(self.c, 82009, 704, **self.rift, friends=[99999])
        active = self.db.get_player("guest-A")["cracks"]["active"]
        self.assertEqual(active["revives_used"], 2)
        self.assertEqual(self.send(self.c, 82009, **self.rift, friends=[]), stage)
        self.assertEqual(self.expires(), expires)
        self.assertEqual(self.cooldowns(), cooldowns)
        self.assertEqual(self.send(self.c, 82003)["cracks_data"][0]["crack_sn"], serial)
        self.assertEqual(self.send(self.c, 80221, **gems)["remain_gem"], initial-80)
        self.assertEqual(self.send(self.c, 82009, **self.rift, friends=self.helpers[1:]), stage)
        self.assert_rejected(self.c, 80221, 9999, **gold)
        self.assertEqual(self.send(self.c, 80221, **gems)["remain_gem"], initial-120)
        self.assertEqual(self.send(self.c, 80221, **gems)["remain_gem"], initial-180)
        self.assert_rejected(self.c, 80221, 502, **gems)
        profile = self.relogin(5)
        self.assertEqual(self.send(self.c, 82009, **self.rift, friends=[]), stage)
        paid = self.send(self.c, 80221, **gold)
        self.assertLess(paid["remain_gold"], profile["character_gold"])
        self.assertEqual(paid["remain_gem"], initial-180)
        self.send(self.c, 82013)
        self.assert_rejected(self.c, 82015, 9997)
        self.assertEqual(self.send(self.c, 82003)["cracks_data"][0]["crack_sn"], serial)

    def search(self, facility=185010):
        return self.send(self.c, 82603, expedition_index=facility)

    def test_plunder_resume_and_single_payout(self):
        target = self.search()["target_list"][0]
        request = dict(self.mine, target_character_sn=target["character_sn"])
        stage = self.send(self.c, 82605, **request, friends=self.helpers[:1])
        expiry, cooldowns = self.expires(), self.cooldowns()
        self.assert_rejected(self.c, 82605, 1005, **request, friends=[])
        resumed = self.relogin()
        self.send(self.c, 82601)
        found = self.search()
        self.assertEqual(found["target_list"], [target])
        self.assertEqual((found["remain_bone"], found["remain_gold"]),
                         (resumed["character_bone"], resumed["character_gold"]))
        for friends in ([], self.helpers[1:], self.helpers[:1]):
            self.assertEqual(self.send(self.c, 82605, **request, friends=friends), stage)
        self.assert_rejected(self.c, 82605, 1002, **request, friends=[target["character_sn"]])
        self.assert_rejected(self.c, 82605, 1002, **request, friends=self.helpers[1:] * 2)
        self.assertEqual(self.cooldowns(), cooldowns)
        self.assertEqual(self.expires(), expiry)
        self.assertEqual(self.send(self.c, 82609)["get_count"], target["total_product"])
        self.assert_rejected(self.c, 82609, 9997)

    def test_plunder_paid_refresh_replaces_the_reopened_search_and_fight(self):
        quote = self.search()
        self.relogin()
        self.send(self.c, 82601)
        restored = self.search()
        self.assertEqual(restored["target_list"], quote["target_list"])
        self.assertEqual(restored["remain_bone"], quote["remain_bone"])
        refreshed = self.search()
        self.assertNotEqual(refreshed["target_list"], quote["target_list"])
        self.assertEqual(refreshed["remain_bone"], quote["remain_bone"] - 1)
        target = refreshed["target_list"][0]
        self.send(self.c, 82605, **self.mine, target_character_sn=target["character_sn"], friends=self.helpers)
        cooldowns = self.cooldowns()
        self.relogin()
        self.assertEqual(self.search()["target_list"], [target])
        replacement = self.search()
        self.assertEqual(replacement["remain_bone"], refreshed["remain_bone"] - 1)
        self.assertEqual(self.cooldowns(), cooldowns)
        self.assert_rejected(self.c, 82609, 9997)
        defender = replacement["target_list"][0]["character_sn"]
        self.assert_rejected(self.c, 82605, 1010, **self.mine, target_character_sn=defender, friends=self.helpers)
        self.send(self.c, 82605, **self.mine, target_character_sn=defender, friends=[])
        self.send(self.c, 82611)

    def test_failed_search_refresh_keeps_the_fight_until_its_original_timeout(self):
        self.db.set_currency("guest-A", bone=1)
        target = self.search()["target_list"][0]
        request = dict(self.mine, target_character_sn=target["character_sn"])
        stage = self.send(self.c, 82605, **request, friends=self.helpers)
        expiry, cooldowns = self.expires(), self.cooldowns()
        # Protocol-level check. PlunderSection also checks the balance locally.
        self.assertEqual(self.relogin()["character_bone"], 0)
        self.assertEqual(self.search()["target_list"], [target])
        self.assert_rejected(self.c, 82603, 317, **self.mine)
        self.assertEqual(self.send(self.c, 82605, **request, friends=[]), stage)
        self.assertEqual(self.expires(), expiry)
        self.clock.return_value = expiry
        self.assert_rejected(self.c, 82609, 9997)
        self.assert_rejected(self.c, 82605, 1001, **request)
        self.assertEqual(self.cooldowns(), cooldowns)
        self.assertEqual(self.relogin()["character_bone"], 0)

    def test_collecting_spare_currency_allows_reentry_without_another_search_fee(self):
        # PlunderSection.SearchTarget requires the displayed price even on
        # re-entry. Tapping a ready expedition does not begin another battle.
        for facility, currency, fee, source in ((185010, "bone", 1, 185020),
                                               (185020, "gold", 2000, 185010)):
            with self.subTest(currency=currency):
                self.db.set_currency("guest-A", **{currency: fee})
                target = self.search(facility)["target_list"][0]
                request = dict(expedition_index=facility, target_character_sn=target["character_sn"])
                stage = self.send(self.c, 82605, **request)
                expiry = self.expires()
                self.assertLess(self.relogin()["character_" + currency], fee)
                self.send(self.c, 82205, index=source)
                self.send(self.c, 82601)
                balance = self.profile(self.c)["character_" + currency]
                self.assertGreaterEqual(balance, fee)
                offer = self.search(facility)
                self.assertEqual(offer["remain_" + currency], balance)
                self.assertEqual(offer["target_list"], [target])
                self.assertEqual(self.send(self.c, 82605, **request), stage)
                self.assertEqual(self.expires(), expiry)
                self.send(self.c, 82611)
