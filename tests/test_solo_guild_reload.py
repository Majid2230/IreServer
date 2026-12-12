"""The offline Android profile uses the original client's session refresh UI."""
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class AndroidGuildReload(EncryptedBMNet):
    def test_session_refresh_after_commit_and_replay(self):
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_GUILD_RELOAD="1"))
        c = self.create()
        request = dict(guild_name="Solaria", guild_info="Private guild", emblem=1)
        self.assert_rejected(c, 84105, 1102, **dict(request, emblem=0))
        self.send(c, 84105, error=100, **request)
        self.assert_rejected(c, 84105, 100, **request)
        self.db._load()
        resumed, _ = self.login("guest-A")
        profile = self.profile(resumed)
        self.assertEqual(profile["character_gem"], 300)
        self.assertEqual(profile["guild_name"], "Solaria")
        self.assertEqual(profile["guild_emblem"], 1)
        self.assertEqual(self.send(resumed, 84103)["member_count"], 1)

    def test_disband_refresh_clears_membership_and_preserves_cooldown(self):
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_GUILD_RELOAD="1"))
        clock = self.enterContext(patch("time.time", return_value=1_700_000_000))
        c = self.create()
        request = dict(guild_name="Solaria", guild_info="Camp", emblem=2)
        self.assert_rejected(c, 84115, 1130)
        self.send(c, 84105, error=100, **request)
        c, _ = self.login("guest-A")
        member = self.profile(c)
        self.assertGreater(member["guild_sn"], 0)
        self.assertEqual(self.send(c, 84103)["guild_sn"], member["guild_sn"])

        self.send(c, 84115, error=100)
        self.assert_rejected(c, 84115, 1130)
        self.db._load()
        resumed, login = self.login("guest-A")
        self.assertEqual(login["character_sn"], member["character_sn"])
        self.assertEqual(self.profile(resumed), dict(member, guild_sn=0, guild_name="", guild_emblem=0))
        self.assertNotIn(str(member["guild_sn"]), self.db.data["guilds"])
        self.assert_rejected(resumed, 84103, 1130)
        clock.return_value += 86399
        self.assert_rejected(resumed, 84105, 1107, **request)
        clock.return_value += 1
        self.send(resumed, 84105, error=100, **request)
        rejoined, _ = self.login("guest-A")
        self.assertNotEqual(self.profile(rejoined)["guild_sn"], member["guild_sn"])
        self.assertEqual(self.profile(rejoined)["guild_name"], "Solaria")

    def test_refresh_requires_both_solo_and_android_opt_in(self):
        for solo, reload in (("0", "1"), ("1", "0")):
            with self.subTest(solo=solo, reload=reload), patch.dict(
                    os.environ, IRE_SOLO=solo, IRE_GUILD_RELOAD=reload):
                c = self.create("guest-" + solo)
                self.send(c, 84105, guild_name="Solaria", guild_info="Camp", emblem=1)
                self.send(c, 84115)
                self.assertEqual(self.profile(c)["guild_sn"], 0)

    def test_disband_storage_failure_preserves_membership(self):
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_GUILD_RELOAD="1"))
        c = self.create()
        self.send(c, 84105, error=100, guild_name="Solaria", guild_info="Camp", emblem=1)
        resumed, _ = self.login("guest-A")
        member = self.profile(resumed)
        with patch("player_db._AtomicFile.write", side_effect=OSError("simulated write failure")), \
                self.assertLogs(self.server.app.logger, level="ERROR"):
            self.assert_rejected(resumed, 84115, 9998)
        self.db._load()
        reconnected, _ = self.login("guest-A")
        self.assertEqual(self.profile(reconnected), member)
        self.assertEqual(self.send(reconnected, 84103)["guild_sn"], member["guild_sn"])
