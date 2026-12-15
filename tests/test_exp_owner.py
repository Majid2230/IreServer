"""Dedicated guest recovery on a new Android install using the same server save."""
from concurrent.futures import ThreadPoolExecutor
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class SoloGuest(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_EDITION_SOLO="1", IRE_SOLO="1"))
        self.enterContext(patch("time.time", return_value=1780000000))

    def restart(self):
        # New database object with only the existing file retained.
        restored = type(self.db)(str(self.save))
        vars(self.db).update(vars(restored))

    def test_reinstall_and_recreate_vm_preserve_progress_once(self):
        original = "a" * 32
        c = self.create(original, "Heron")
        self.send(c, 80407, quest_index=20000, quest_level=1)
        self.send(c, 80403, quest=[True] * 3)
        profile = self.profile(c)
        inventory = self.inventory(c)
        quests = self.send(c, 80409)["quest_info"]
        for key in ("b" * 32, "c" * 32, original):
            self.restart()
            c, login = self.login(key)
            self.assertEqual(login["character_sn"], profile["character_sn"])
            self.assertFalse(login["is_today_first_login"])
            self.assertEqual(self.profile(c), profile)
            self.assertEqual(self.inventory(c), inventory)
            self.assertEqual(self.send(c, 80409)["quest_info"], quests)
            self.assertEqual(self.db.list_players(), [original])
            self.assertNotIn("paired_devices", self.db.data)
        self.assert_rejected(self.server.app.test_client(), 80103, 100)

    def test_reinstall_preserves_legacy_key_and_new_changes(self):
        with patch.dict(os.environ, IRE_EDITION_SOLO="0"):
            c = self.create("original", "Ember")
            self.db.get_player("no-character")
            self.db._save()
        slot = next(iter(self.inventory(c)))
        self.restart()
        on_new, _ = self.login("reinstall")
        self.send(on_new, 80257, inven_sn=slot, islock=True)
        self.restart()
        on_old, _ = self.login("original")
        self.assertTrue(self.inventory(on_old)[slot]["is_lock"])
        self.assertEqual(self.profile(on_old)["character_name"], "Ember")
        self.assertCountEqual(self.db.list_players(), ["original", "no-character"])
        self.assertEqual(self.db.get_character_sn_if_any("no-character"), 0)

    def test_no_automatic_recovery_without_both_settings(self):
        self.create("original")
        for opts in (dict(IRE_EDITION_SOLO="0"), dict(IRE_SOLO="0"), dict(IRE_EDITION_SOLO="true")):
            with self.subTest(opts=opts), patch.dict(os.environ, **opts):
                _, status = self.login("fresh")
                self.assertEqual(status["character_sn"], 0)
        self.assertEqual(self.db.list_players(), ["original"])

    def test_existing_devices_keep_their_own_saves_and_ambiguous_restore_fails_closed(self):
        with patch.dict(os.environ, IRE_EDITION_SOLO="0"):
            first = self.create("old", "Lark")
            self.create("second", "Cedar")
            code = self.send(first, 80005)["code"]
            linked, _ = self.login("linked")
            self.send(linked, 80007, android_uid="linked", code=code)
        self.restart()
        for key, expected in (("old", "Lark"), ("second", "Cedar"), ("linked", "Lark")):
            c, _ = self.login(key)
            self.assertEqual(self.profile(c)["character_name"], expected)
        new = self.server.app.test_client()
        self.assert_rejected(new, 10001, 100, device_uid="unknown", version_string="2.5.1", os_type_I0_A1=1)
        self.assert_rejected(new, 80001, 100, android_uid="unknown", device_type=2)
        self.assert_rejected(new, 80101, 100, character_name="Other", weapon_item_type=3, device_type=2)
        self.assertCountEqual(self.db.list_players(), ["old", "second"])

    def test_active_rift_and_single_reward_across_vm_changes(self):
        from expansion import gear, rifts
        from QuestsHandlers.quests_bosscrack_handler import cracks
        card = rifts.index(6, 4)
        if not cracks.get(card):
            self.skipTest("Generate expansion data first")
        c = self.create("first")
        with self.db.packet():
            self.db.get_player("first")["quests"]["cleared_map"]["20063:6"] = True
        self.db.add_item("first", rifts.offering(6, 4), 1)
        self.send(c, 82005, crack_index=card, is_gem=False)
        attempt = self.send(c, 82009, crack_index=card, crack_level=1)
        self.restart()
        fresh, _ = self.login("fresh")
        self.assertEqual(self.send(fresh, 82009, crack_index=card, crack_level=1), attempt)
        with patch.object(rifts, "randrange", return_value=15):
            self.send(fresh, 82015)
        self.restart()
        restored, _ = self.login("restored")
        self.assert_rejected(restored, 82015, 9997)
        pendant, = gear.bonus_gear(6, 4, "Chaos")
        held = [slot["item_index"] for slot in self.inventory(restored).values()]
        self.assertEqual(held.count(pendant), 1)
        self.assertNotIn(rifts.offering(6, 4), held)
        self.assertEqual(self.db.get_player("first")["exp_depths"], {"6": 1})
        self.assertEqual(self.db.list_players(), ["first"])

    def test_malformed_second_record_never_reassigns_a_profile(self):
        self.create("known")
        self.db.data["players"]["invalid"] = {"character_sn": None}
        self.db._save()
        unknown = self.server.app.test_client()
        self.assert_rejected(unknown, 10001, 9998, device_uid="unknown", version_string="2.5.1", os_type_I0_A1=1)

    def test_simultaneous_initial_logins_create_only_one_character(self):
        first, _ = self.login("first")
        other, _ = self.login("other")
        with ThreadPoolExecutor(max_workers=2) as pool:
            def register(c, name):
                return self.send(c, 80101, character_name=name, weapon_item_type=3, device_type=2)
            a = pool.submit(register, first, "Lark")
            b = pool.submit(register, other, "Ash")
            self.assertEqual(a.result()["character_data"], b.result()["character_data"])
        self.restart()
        self.assertEqual(self.profile(first), self.profile(other))
        self.assertEqual(len(self.db.list_players()), 1)
