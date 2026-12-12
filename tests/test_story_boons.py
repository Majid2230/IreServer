"""Solo story invitations, summon receipts, world tiles and interrupted camp flows."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class StoryBoons(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.c = self.create()

    def finish(self, index):
        self.send(self.c, 80407, quest_index=index, quest_level=1)
        return self.send(self.c, 80403, quest=[True, True, True])

    def test_morgan_camp_tutorial_cooldown_and_recovery(self):
        c = self.c
        for index in range(20000, 20006):
            self.finish(index)
        self.assertFalse(self.send(c, 82507)["is_new_friend_request"])
        self.assertEqual(self.finish(20006)["tutorial_index"], 187170)
        self.assertTrue(self.send(c, 82507)["is_new_friend_request"])
        self.assertTrue(self.send(c, 82501)["is_new_friend_request"])
        self.db._load()
        invite, = self.send(c, 80603)["request_data"]
        self.assertEqual(invite["character_name"], "NPC Morgan")
        self.assertFalse(invite["isLogin"])
        sn = invite["request_sn"]
        self.assert_rejected(c, 80609, 706, request_sn=6, is_accept=True)
        reply = self.send(c, 80609, request_sn=sn, is_accept=True)
        self.assertEqual(reply["friends_data"], [])
        self.assert_rejected(c, 80609, 706, request_sn=sn, is_accept=True)
        self.db._load()
        c, _ = self.login("guest-A")
        camp = self.send(c, 82507)
        self.assertEqual(camp["tutorial_index"], 187172)
        self.assertFalse(camp["is_new_friend_request"])
        team = self.send(c, 80605)["friends_data"]
        self.assertEqual(team[0]["character_sn"], sn)
        self.assertEqual(reply["friends_current_count"], len(team))
        start = self.send(c, 80407, quest_index=20007, quest_level=1)
        companion, = (r for r in start["comrade_data"] if r["spawner_type"] == 4)
        self.assertEqual(companion["uid"], "64d0a7ad-0f3b-4b8c-bf3d-709beaaf5af9")
        self.assertEqual(companion["comrade_data"]["character_sn"], sn)
        bone = self.profile(c)["character_bone"]
        self.assertEqual(self.send(c, 80221, use_type=307, trade_type=2)["remain_count"], bone - 5)
        self.send(c, 80403, quest=[True] * 3, summonedCompanions=[sn])
        self.db._load()
        self.assert_rejected(c, 80611, 707, character_sn_friend=sn)
        self.send(c, 80615)
        removed = self.send(c, 80611, character_sn_friend=sn)
        self.assertNotIn(sn, [x["character_sn"] for x in removed["friends_data"]])
        self.assertEqual(self.send(c, 80603)["request_data"], [])
        self.assertEqual(self.db.list_players(), ["guest-A"])

    def test_decline_also_releases_overlay_and_repeat_clear_does_not_reinvite(self):
        for index in range(20001, 20007):
            self.finish(index)
        req, = self.send(self.c, 80603)["request_data"]
        self.send(self.c, 80609, request_sn=req["request_sn"], is_accept=False)
        self.assertEqual(self.send(self.c, 82507)["tutorial_index"], 187172)
        self.finish(20006)
        self.assertEqual(self.send(self.c, 80603)["request_data"], [])

    def test_campaign_tiles_and_persistent_roster(self):
        c = self.c
        expeditions = {20012: 185010, 20018: 185000, 20039: 185020, 20047: 185030}
        bosses = {20014: 176000, 20025: 176010, 20039: 176020, 20054: 176030, 20060: 176040}
        from QuestsHandlers.quests_handler import worldboss
        has_bounties = (176080, 1) in worldboss.by_grade
        actors = []
        for index in range(20000, 20064):
            if index > 20000:
                self.finish(index)
            world = self.send(c, 82501)
            self.assertEqual({x["expedition_index"] for x in world["expedition"]},
                             {185040} | {v for k, v in expeditions.items() if k <= index}, index)
            self.assertEqual({x["index"] for x in world["boss"]},
                             {v for k, v in bosses.items() if k <= index} |
                             ({176080} if has_bounties and index >= 20014 else set()), index)
            self.assertTrue(world["bloodyday"])
            self.assertTrue(world["bloodmemory"])
            if index in (20006, 20010, 20021, 20030, 20036):
                invite, = self.send(c, 80603)["request_data"]
                sn = invite["request_sn"]
                actors.append(sn)
                self.assertEqual(self.send(c, 80609, request_sn=sn, is_accept=True)["friends_data"], [])
                self.db._load()
        self.assertEqual(len(set(actors)), 5)
        self.assertEqual([a["character_sn"] for a in self.send(c, 80605)["friends_data"]], actors)
        defenders = self.send(c, 82603, expedition_index=185010)["target_list"]
        self.assertEqual(len(defenders), 5)
        self.assertTrue(set(actors).isdisjoint(a["character_sn"] for a in defenders))
        self.assertEqual(self.db.list_players(), ["guest-A"])
