"""Check the encrypted local settings and session routes against Android 2.5.1."""
from unittest.mock import patch

from test_server import EncryptedBMNet


class LocalSettings(EncryptedBMNet):
    def send_base(self, client, pid, **fields):
        # 10008 calls receiver(null) after parsing ResponseBase. The other
        # two IDs are local compatibility probes with no concrete client type.
        self.assertIn(pid, (10007, 82900, 82902))
        self.assertNotIn(self.names[pid + 1], self.schemas)
        with patch.dict(self.names, {pid + 1: "ResponseBase"}):
            return self.send(client, pid, **fields)

    def test_preferences_follow_the_character_without_registering_push(self):
        a = self.create()
        b = self.create("guest-B", "Wren")
        defaults = dict(push_all=True, push_night=True)
        self.assertEqual(self.send(a, 80103, device_type=2)["push_data"], defaults)
        self.assertEqual(self.schemas["Req_OptionControl"], dict(
            language_type="int", push_all="bool", push_night="bool", device_type="byte", reg_id="string"))
        self.assertEqual(self.schemas["Req_UpdateRegistrationId"], dict(device_type="byte", reg_id="string"))
        for language in range(14):  # GameLanguage.EN through GameLanguage.JP
            flags = dict(push_all=bool(language & 1), push_night=bool(language & 2))
            updated = self.send_base(a, 10007, language_type=language, device_type=2,
                                     reg_id="test-option-token", **flags)
            self.assertEqual(updated, {"error_code": 0})
            self.assertEqual(self.db.get_player("guest-A")["language_type"], language)
            self.assertEqual(self.send(a, 80103, device_type=2)["push_data"], flags)
        before = self.save.read_bytes()
        self.assertNotIn(b"test-option-token", before)
        registered = self.send(a, 80009, device_type=2, reg_id="test-registration-token")
        self.assertEqual(registered, {"error_code": 0})
        self.assertEqual(self.save.read_bytes(), before)
        self.db._load()
        a, _ = self.login("guest-A")
        data = self.send(a, 80103, device_type=2)
        self.assertEqual(data["push_data"], flags)
        self.assertNotIn("language_type", data)
        self.assertEqual(self.db.get_player("guest-A")["language_type"], 13)
        self.assertEqual(self.send(b, 80103, device_type=2)["push_data"], defaults)

    def test_invalid_settings_leave_the_last_choice_intact(self):
        c = self.create()
        choice = dict(push_all=False, push_night=False, language_type=1, device_type=2, reg_id="")
        self.send_base(c, 10007, **choice)
        for bad in (dict(push_all="false"), dict(push_night=1), dict(push_night=None),
                    dict(language_type=True), dict(language_type=-1), dict(language_type=14)):
            with self.subTest(fields=bad):
                self.assert_rejected(c, 10007, 9999, **dict(choice, **bad))
        self.assert_rejected(c, 10007, 9999, language_type=0)
        self.assertEqual(self.send(c, 80103)["push_data"], dict(push_all=False, push_night=False))

    def test_legacy_push_data_is_always_a_pair_of_booleans(self):
        c = self.create()
        for saved, expected in ((None, (True, True)), ({"push_all": 0}, (False, True)),
                                ({"push_all": "true", "push_night": "false", "extra": 123}, (True, False))):
            with self.subTest(saved=saved):
                self.db.get_player("guest-A")["push_data"] = saved
                self.db._save()
                data = self.send(c, 80103)["push_data"]
                self.assertEqual(data, dict(push_all=expected[0], push_night=expected[1]))

    def test_unknown_device_and_missing_character_do_not_create_records(self):
        self.create()
        unknown = self.server.app.test_client()
        for pid in (10007, 80009, 80103, 82900, 82902):
            self.assert_rejected(unknown, pid, 100)
        fresh, login = self.login("guest-B")
        self.assertEqual(login["character_sn"], 0)
        self.assert_rejected(fresh, 82902, 100)
        self.assert_rejected(fresh, 80103, 203, device_type=2)
        self.assert_rejected(fresh, 80009, 203, device_type=2, reg_id="test-registration-token")
        self.assert_rejected(fresh, 10007, 203, device_type=2, language_type=0,
                             push_all=True, push_night=True, reg_id="")
        self.assertFalse(self.db.player_exists("guest-B"))

    def test_session_probes_are_read_only_even_with_pending_cleanup(self):
        c = self.create()
        self.db.get_player("guest-A")["summons"] = {"expired": 0}
        self.db._save()
        before = self.save.read_bytes()
        self.send_base(c, 82902)
        event = self.send_base(c, 82900)
        for key in ("event_type", "event_status", "event_remind_sec"):
            self.assertEqual(event[key], 0)
        self.assertEqual(self.save.read_bytes(), before)
