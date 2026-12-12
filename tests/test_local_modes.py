from unittest.mock import patch

from test_server import EncryptedBMNet


class LocalModes(EncryptedBMNet):
    def test_arena_lobby_no_double_end_and_daily_cap(self):
        c = self.create()
        with patch("time.time", return_value=1780000000):
            self.assert_rejected(c, 85103, 9999, match_type=1, is_win=True)
            for count in range(11):
                lobby = self.send(c, 85101)
                self.assertEqual(lobby["remain_coin"], 50-5*count)
                end = self.send(c, 85103, match_type=1, is_win=True)
                self.assertEqual(end["get_item"]["get_item_count"], 5 if count < 10 else 0)
                self.assert_rejected(c, 85103, 9999, match_type=1, is_win=True)
        with patch("time.time", return_value=1780000000 + 86400):
            self.assertEqual(self.send(c, 85101)["remain_coin"], 50)
            self.assert_rejected(c, 85103, 9999, match_type=99, is_win=True)
            self.assertEqual(self.send(c, 85103, match_type=11, is_win=False)["get_item"]["get_item_count"], 1)

    def test_gem_bonus_has_five_uses(self):
        c = self.create()
        gems = self.profile(c)["character_gem"]
        for i in range(1, 6):
            self.assertEqual(self.send(c, 82509)["remain_gem"], gems+50*i)
        self.assert_rejected(c, 82509, 9994)

    def test_android_patch_includes_all_mode_bundles(self):
        c = self.server.app.test_client()
        assets = c.get("/healthz").json["assets"]["251"]
        self.assertEqual(assets["missing"], [])
        self.assertTrue(assets["local_catalog"])
        self.assertFalse(assets["dungeon_fallback"])
        for name in self.server.CORE + self.server.MODES:
            with c.get("/patch/Android/251/" + assets["revision"] + "/" + name) as payload:
                self.assertEqual(payload.status_code, 200)
                self.assertTrue(self.server.unity_header(payload.data, len(payload.data)), name)

    def test_pair_uses_expiring_single_use_code_and_preserves_both_existing_saves(self):
        a = self.create()
        b = self.create("guest-B", "Other")
        c, _ = self.login("guest-C")
        d, _ = self.login("guest-D")
        with patch("time.time", return_value=1780000000):
            pin = self.send(a, 80005)["code"]
        with patch("time.time", return_value=1780000600):
            self.assert_rejected(c, 80007, 131, android_uid="guest-C", code=pin)
        pin = self.send(a, 80005)["code"]
        self.assert_rejected(b, 80007, 130, android_uid="guest-B", code=pin)
        self.assert_rejected(c, 80007, 130, android_uid="guest-B", code=pin)
        self.send(c, 80007, android_uid="guest-C", code=pin)
        self.assert_rejected(d, 80007, 131, android_uid="guest-D", code=pin)
        self.db._load()
        c, login = self.login("guest-C")
        self.assertEqual(login["character_sn"], self.profile(a)["character_sn"])
        self.assert_rejected(c, 80109, 201, character_name="Other")
        self.send(c, 80109, character_name="Renamed")
        self.assertEqual(self.profile(a)["character_name"], "Renamed")
        self.assertEqual(self.profile(b)["character_name"], "Other")

    def test_english_fallback_paths_for_unsupported_locales(self):
        c = self.server.app.test_client()
        for locale in "kr de es fr it pt br ru th vn cs ct jp".split():
            with c.get("/patch/Android/251/1/localize." + locale) as r:
                self.assertEqual(r.status_code, 200)
                self.assertTrue(self.server.unity_header(r.data, len(r.data)))

    def test_campaign_progress_survives_daily_rollover_without_double_count(self):
        def get(index):
            rows = self.send(c, 80901)["achievement_list"]
            return next(x for x in rows if x["index"] == index)
        now = 1780000000
        with patch("time.time", return_value=now):
            c = self.create()
            self.send(c, 80407, quest_index=20000, quest_level=1)
            self.send(c, 80403, quest=[True, True, True, False, False],
                      achieve_update_datas=[dict(index=120001, grade=1, count=1)])
            self.assertTrue(get(121000)["completed"])
            self.assertEqual(get(120001)["current_complete_count"], 1)
            result = self.send(c, 80905, achieve_data=dict(index=121000, grade=1, count=1))
            self.assertEqual(result["achieve_data"]["grade"], 2)
            self.assertEqual(get(121000)["state"], 2)
        with patch("time.time", return_value=now + 86400):
            c, _ = self.login("guest-A")
            self.assertEqual(get(120001)["current_complete_count"], 0)
            self.assertEqual(get(121200)["current_complete_count"], 1)
            self.assertEqual(get(121000)["grade"], 2)

    def test_original_jsonfx_enum_names(self):
        c = self.create()
        self.db.set_currency("guest-A", gold=5000)
        self.send(c, 80231, inven_index=1, buy_type="Gold")
        self.assertEqual(self.send(c, 80203)["inven_index"], 2)
        self.send(c, 82812, dungeon_index=215001, dungeon_lev=1, buy_type="Gold")
        self.send(c, 82816)
        self.send(c, 85101)
        self.send(c, 85103, match_type="FriendshipMatch1", is_win=True)
