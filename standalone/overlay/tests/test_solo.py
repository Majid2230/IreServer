"""Single-player invariants over the encrypted Android protocol."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class Solo(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.c = self.create()

    def test_nickname_pass_validates_then_consumes_one_across_restarts(self):
        c = self.c
        self.assert_rejected(c, 80109, 308, character_name="Falcon")
        for count in (1, 2):
            slot, = self.send(c, 80803, index=125105)["reward_items"]
            self.assertEqual((slot["item_index"], slot["item_count"], slot["get_item_count"]), (97450, count, 1))
        serial = slot["inven_sn"]
        for name in (None, 987, "", "x", "x" * 21):
            self.assert_rejected(c, 80109, 136, character_name=name)
        for name in ("New Hero", "New_Hero", "New-Hero", "a\t", "a\u3164", "x\U0001f342"):
            self.assert_rejected(c, 80109, 135, character_name=name)
        self.assert_rejected(c, 80109, 201, character_name="Raven")
        self.send(c, 80257, inven_sn=serial, islock=True)
        self.assert_rejected(c, 80109, 308, character_name="Falcon")
        self.send(c, 80257, inven_sn=serial, islock=False)
        self.assertEqual(self.inventory(c)[serial]["item_count"], 2)
        self.assertEqual(self.profile(c)["character_name"], "Raven")
        for name, remaining in (("光7", 1), ("Falcon" + "8" * 14, 0)):
            self.send(c, 80109, character_name=name)
            # Res_CharacternameChange contains no inventory. Barracks
            # reloads the character and backpack through a fresh login.
            self.db._load()
            c, _ = self.login("guest-A")
            self.assertEqual(self.profile(c)["character_name"], name)
            self.assert_rejected(c, 80109, 201, character_name=name)
            if remaining:
                self.assertEqual(self.inventory(c)[serial]["item_count"], remaining)
            else:
                self.assertNotIn(serial, self.inventory(c))
        self.assert_rejected(c, 80109, 308, character_name="Falcon")

    def test_loading_time_preserves_real_event_deadlines(self):
        from QuestsHandlers import encounters
        row = dict(index=20001, level=1, limit_time=300)
        with patch("time.time", return_value=1000):
            for value, allowance in [("0", 0), ("180", 180), ("5000", 3600), ("-1", 0), ("invalid", 0)]:
                with patch.dict(os.environ, IRE_CAMPAIGN_GRACE_SECONDS=value):
                    for mode in ("campaign", "boss", "rift", "dungeon", "plunder", "despair", "salvation", "blood"):
                        session = {}
                        encounters.begin(session, mode, row)
                        self.assertEqual(session["battle"]["expires"], 1300 + allowance)
                        capped = {}
                        encounters.begin(capped, mode, row, until=1150)
                        self.assertEqual(capped["battle"]["expires"], 1150)

    def test_late_emulated_plunder_and_normal_facility_wait(self):
        c = self.c
        with patch.dict(os.environ, IRE_CAMPAIGN_GRACE_SECONDS="3600"), patch("time.time", return_value=1797120000) as now, \
                patch("QuestsHandlers.plunder.time", now):
            mine = dict(expedition_index=185010)
            defender = self.send(c, 82603, **mine)["target_list"][0]
            req = dict(mine, target_character_sn=defender["character_sn"])
            start = self.send(c, 82605, **req)
            now.return_value += 600
            self.assertEqual(self.send(c, 82605, **req), start)
            self.assertEqual(self.send(c, 82609)["get_count"], 8000)
            self.assertEqual(self.send(c, 82601)["plunder"][0]["remain_sec"], 1800)
            now.return_value += 1800
            self.assertEqual(self.send(c, 82615, **mine)["get_count"], 8000)

    def test_no_contact_with_other_saves(self):
        c = self.c
        self.assertIs(c.get("/healthz").get_json()["solo"], True)
        other = self.create("guest-B", "Wren")
        sn = self.profile(other)["character_sn"]
        with self.db.packet():
            self.db.get_player("guest-A")["friend_req_in"] = ["guest-B"]
        self.assertEqual(self.send(c, 80601)["recommend_data"], [])
        self.assertEqual(self.send(c, 80603)["request_data"], [])
        self.assertFalse(self.send(c, 82507)["is_new_friend_request"])
        for pid, req in [(80607, dict(character_sn_res=sn)), (80609, dict(request_sn=sn, is_accept=True)),
                         (80611, dict(character_sn_friend=sn)), (80613, dict(character_name="Wren"))]:
            self.assert_rejected(c, pid, 704, **req)
        self.assert_rejected(c, 80107, 106, character_sn=sn)
        cards = self.send(c, 80605)["friends_data"]
        self.assertEqual(len(cards), 2)
        for card in cards:
            actor = self.send(c, 80107, character_sn=card["character_sn"])["character_data"]
            self.assertTrue(actor["character_name"].startswith("NPC "))
            self.assertEqual(actor["character_name"], card["character_name"])
            self.assertTrue(actor["wear_item"])
        self.assert_rejected(c, 80615, 1010)

    def test_arena_grants_no_tickets_or_match_rewards(self):
        self.assertEqual(self.send(self.c, 85101)["remain_coin"], 0)
        self.assert_rejected(self.c, 85103, 9999, is_win=True, match_type=1)

    def test_private_raid_persists_and_pays_once(self):
        c = self.c
        self.send(c, 84105, guild_name="Solo", emblem=1)
        guild = self.send(c, 84103)["guild_sn"]
        other = self.create("guest-B", "Wren")
        self.assertEqual(self.send(other, 84101)["guild_list"], [])
        self.assertEqual(self.send(other, 84127, search_name="Solo")["guild_list"], [])
        self.assert_rejected(other, 84107, 1115, guild_sn=guild)
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = 38444
            self.db.set_currency("guest-A", gold=100000)
        self.send(c, 84117, give_coin=5, trade_type=0)
        boss = dict(boss_index=750000, boss_level=1)
        self.send(c, 84183, **boss)
        candidates = self.send(c, 84187)["mem_list"]
        self.assertEqual(len(candidates), 2)
        self.assertTrue(all(m["character_name"].startswith("NPC ") for m in candidates))
        self.assert_rejected(c, 84191, 1122, friends=[self.profile(other)["character_sn"]], **boss)
        for _ in range(2):
            self.assertEqual(self.send(c, 84191, friends=[], **boss)["comrade_data"], [])
            self.send(c, 84193, attack_damage=50000)
            self.db._load()
        self.assertEqual(self.send(c, 84181)["raid_type"], 2)
        prize = self.send(c, 84195, **boss)["reward_item"]
        self.assertEqual((prize["item_index"], prize["get_item_count"]), (160040, 5))
        self.assert_rejected(c, 84195, 1056, **boss)

    def test_private_rift_and_helper_cooldown(self):
        c = self.c
        for index in (20000, 20001):
            self.send(c, 80407, quest_index=index, quest_level=1)
            self.send(c, 80403, quest=[True] * 3)
        opened = self.send(c, 82005, crack_index=175000, is_gem=True)
        self.assertEqual(len(opened["cracks_data"]), 1)
        helper = self.send(c, 80605)["friends_data"][0]["character_sn"]
        req = dict(crack_index=175000, crack_level=1, friends=[helper])
        start = self.send(c, 82009, **req)
        self.assertEqual(start["comrade_data"][0]["comrade_data"]["character_sn"], helper)
        self.assertEqual(self.send(c, 82009, **req), start)
        # End the first attempt before a level change can rotate the two closest allies.
        self.send(c, 82013)
        self.assertEqual(self.profile(c)["character_gem"], opened["remain_gem"])
        before = self.send(c, 80605)["friends_data"]
        self.assertNotEqual(before[0]["summon_date"], before[1]["summon_date"])
        reset = self.send(c, 80615)
        self.assertLess(reset["remain_gem"], opened["remain_gem"])
        self.assert_rejected(c, 80615, 1010)
        self.send(c, 82009, **req)
        self.send(c, 82015, quest=[True] * 3)
        self.assertEqual(self.send(c, 82003)["cracks_data"], [])
        self.assertEqual(self.db.list_players(), ["guest-A"])

    def test_imported_shared_save_keeps_loot_and_can_create_private_guild(self):
        from copy import deepcopy
        c = self.c
        other = self.create("guest-B", "Wren")
        sn = self.profile(other)["character_sn"]
        me = self.profile(c)["character_sn"]
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.send(c, 80607, character_sn_res=sn)
            self.send(other, 80609, request_sn=me, is_accept=True)
            self.send(c, 84105, guild_name="Before", emblem=1)
            old = self.send(c, 84103)["guild_sn"]
            self.send(other, 84107, guild_sn=old)
            self.send(c, 84111, target_character_sn=sn, proc_type=0)
            battle = self.send(c, 80407, quest_index=20001, quest_level=1)
            self.assertEqual(battle["comrade_data"][0]["comrade_data"]["character_sn"], sn)
        prior = deepcopy(self.db.data["guilds"][str(old)])
        before = deepcopy(self.db.get_player("guest-B"))
        self.assertEqual(self.profile(c)["guild_sn"], 0)
        resumed = self.send(c, 80407, quest_index=20001, quest_level=1)
        self.assertEqual(resumed["monster_data"], battle["monster_data"])
        self.assertEqual(resumed["comrade_data"], [])
        self.send(c, 80403, quest=[True] * 3)
        self.send(c, 80803, index=125105)
        self.send(c, 80109, character_name="Wren")
        self.send(c, 84105, guild_name="Private", emblem=1)
        private = self.send(c, 84103)["guild_sn"]
        self.assertNotEqual(private, old)
        self.assertEqual(self.db.get_player("guest-A")["archived_guild"]["guild_sn"], old)
        self.assertEqual(self.db.data["guilds"][str(old)], prior)
        self.assertEqual(self.db.get_player("guest-B"), before)
        with self.db.packet():
            self.db.data["guilds"][str(private)]["rank_reward"] = dict(rank_no=1, list=[dict(character_sn=sn)])
        self.assertEqual(self.send(c, 84135)["list"], [])
