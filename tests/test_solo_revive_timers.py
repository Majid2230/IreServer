"""Match the quest types and countdown reset in GameMgr.RevivePlayer."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class SoloReviveClock(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"].update(
                {"20014:1": True, "20032:1": True})
            self.db.set_currency("guest-A", bone=50, gem=500)

    def remaining(self):
        return self.db.get_player("guest-A")["battle"]["expires"] - self.clock.return_value

    def test_free_revive_and_paid_revive_but_not_summon_restart_the_clock(self):
        self.send(self.c, 80407, quest_index=20001, quest_level=1)
        self.clock.return_value += 295
        self.send(self.c, 80221, use_type=307, trade_type=2)
        self.assertEqual(self.remaining(), 5)
        self.send(self.c, 80221, use_type=305, trade_type=-1)
        self.assertEqual(self.remaining(), 300)
        self.clock.return_value += 298
        self.assert_rejected(self.c, 80221, 9999, use_type=305, trade_type=-1)
        self.assertEqual(self.remaining(), 2)
        self.send(self.c, 80221, use_type=305, trade_type=1)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.remaining(), 300)
        self.clock.return_value += 299
        self.send(self.c, 80403, quest=[True] * 3)
        self.assertEqual(self.profile(self.c)["character_gem"], 460)

    def test_boss_and_despair_accept_the_later_result(self):
        self.send(self.c, 82704, boss_index=176000, boss_grade=1)
        self.clock.return_value += 297
        self.send(self.c, 80221, use_type=305, trade_type=1)
        self.assertEqual(self.remaining(), 300)
        self.clock.return_value += 296
        self.send(self.c, 82710)
        self.send(self.c, 83103, despair_index=270001, despair_lev=1)
        self.clock.return_value += 119
        self.send(self.c, 83113, use_type=305, trade_type=1)
        self.assertEqual(self.remaining(), 120)
        self.clock.return_value += 119
        self.send(self.c, 83105, despair_index=270001, despair_level=1)

    def test_rift_revives_preserve_real_end_time_across_reload(self):
        self.send(self.c, 80407, quest_index=20001, quest_level=1)
        self.send(self.c, 80403, quest=[True] * 3)
        self.send(self.c, 82005, crack_index=175000, is_gem=True)
        self.clock.return_value += 2370
        self.send(self.c, 82009, crack_index=175000, crack_level=1)
        self.clock.return_value += 550
        self.send(self.c, 80221, use_type=305, trade_type=1)
        self.assertEqual(self.remaining(), 600)
        self.db._load()
        self.clock.return_value += 550
        self.send(self.c, 80221, use_type=305, trade_type=1)
        self.assertEqual(self.remaining(), 130)
        self.clock.return_value += 130
        self.assert_rejected(self.c, 82015, 9997)

    def test_grace_and_quest_type_exclusions(self):
        from QuestsHandlers import encounters
        with patch.dict(os.environ, IRE_CAMPAIGN_GRACE_SECONDS="180"):
            for mode in ("salvation", "blood", "plunder", "raid", "campaign", "despair", "boss", "dungeon"):
                player = {}
                row = dict(index=20001, level=1, limit_time=300)
                encounters.begin(player, mode, row)
                self.clock.return_value += 20
                encounters.reset_revive_clock(player, row)
                expected = 480 if mode in ("campaign", "despair", "boss", "dungeon") else 460
                self.assertEqual(player["battle"]["expires"]-self.clock.return_value, expected, mode)
