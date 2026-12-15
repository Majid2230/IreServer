"""Exercise the solo testing switch against a disposable encrypted game session."""
from contextlib import redirect_stdout
import http.client
from io import StringIO
import os
import re
import select
import sys
from unittest.mock import Mock, patch

from scripts.android_x86 import display
from test_server import EncryptedBMNet


class UnlimitedTesting(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("time.time", return_value=1_780_272_111))
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                     IRE_TEST_UNLIMITED="1", IRE_LOCAL_SHOP="1"))
        self.c = self.create()

    def footer(self):
        return self.c.get("/local-budget", base_url="http://127.0.0.1:8080")

    def test_repeated_game_grants_preserve_existing_balance_and_restore_it(self):
        with patch.dict(os.environ, IRE_TEST_UNLIMITED="0"):
            self.send(self.c, 80803, index=125160)
            self.assertEqual(self.footer().get_json()["remaining_cents"], 1)
            self.assert_rejected(self.c, 80803, 901, index=125160)
        original = self.db.get_player("guest-A")["virtual_shop"].copy()
        before = self.profile(self.c)["character_gem"]
        # Also exceed the legacy $1,000 limit, all on one day.
        for n in range(1, 13):
            result = self.send(self.c, 80803, index=125160)
            self.assertEqual(result["remain_gem"], before + 12500*n)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.db.get_player("guest-A")["virtual_shop"], original)
        self.assertEqual(self.db.get_shop_purchases("guest-A")["125160"]["count"], 13)
        self.assertEqual(self.profile(self.c)["character_gem"], before+150000)
        with patch.dict(os.environ, IRE_TEST_UNLIMITED="0"):
            self.assertEqual(self.footer().get_json()["remaining_cents"], 1)
            self.assert_rejected(self.c, 80803, 901, index=125160, unlimited=True)

    def test_test_mode_is_scoped_and_preserves_offer_rules(self):
        from Shop_Handler.budget import balance, charge
        for key in ("IRE_SOLO", "IRE_EDITION_SOLO", "IRE_TEST_UNLIMITED"):
            with self.subTest(flag=key), patch.dict(os.environ, {key: "0"}):
                self.assertEqual(balance({})["limit_cents"], 10000)
                self.assertFalse(charge({}, 10001))
        for value in (-1, 0, 1.5, True):
            with self.assertRaises(ValueError):
                charge({}, value)
        self.assert_rejected(self.c, 80803, 9999, index=127154)
        self.send(self.c, 80803, index=128650)
        self.assert_rejected(self.c, 80803, 907, index=128650)
        self.assert_rejected(self.c, 80805, 901, SKU="125160")
        self.assertNotIn("virtual_shop", self.db.get_player("guest-A"))

    def test_browser_and_android_share_rewards_without_replaying_forms(self):
        before = self.profile(self.c)["character_gem"]
        self.send(self.c, 80803, index=125160)
        sn = self.db.get_player("guest-A")["character_sn"]
        for _ in range(2):
            page = self.c.get("/local-shop?find=125160").get_data(as_text=True)
            self.assertIn("Unlimited virtual spending", page)
            self.assertIn("Virtual $99.99", page)
            self.assertNotIn("Over budget", page)
            self.assertNotIn("left today", page)
            token = re.search(r'name="token" value="(\w+)"', page)[1]
            fields = dict(character=sn, product=125160, token=token)
            self.assertEqual(self.c.post("/local-shop", data=fields).status_code, 303)
            self.assertEqual(self.c.post("/local-shop", data=fields).status_code, 409)
        self.db._load()
        self.assertEqual(self.profile(self.c)["character_gem"], before + 3*12500)
        self.assertNotIn("virtual_shop", self.db.get_player("guest-A"))

    def test_shop_form_expires_when_restoring_daily_allowance(self):
        def form():
            page = self.c.get("/local-shop?find=125160").get_data(as_text=True)
            token = re.search(r'name="token" value="(\w+)"', page)[1]
            return dict(character=10000, product=125160, token=token)

        def switch(tap, revision):
            result = self.c.post("/patch/", json=dict(pid=91542, packet=dict(
                profile="guest-A", character=10000, tap=tap, revision=revision)))
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.get_data(as_text=True).split("|")[5], str(revision+1))

        switch(1, 0)
        old = form()
        switch(2, 1)
        self.db._load()
        self.c, _ = self.login("guest-A")
        before = self.save.read_bytes()
        self.assertEqual(self.c.post("/local-shop", data=old).status_code, 409)
        self.assertEqual(self.save.read_bytes(), before)
        self.assertEqual(self.footer().get_json()["remaining_cents"], 10000)
        self.assertEqual(self.c.post("/local-shop", data=form()).status_code, 303)
        self.assertEqual(self.footer().get_json()["remaining_cents"], 1)

    def test_mac_viewer_reads_unlimited_then_restores_numeric_footer(self):
        before = self.save.read_bytes()
        unlimited = self.footer()
        self.assertEqual(unlimited.get_json(), dict(unlimited=True, remaining_cents=None,
                                                   limit_cents=None, reset_at=None))
        with patch.dict(os.environ, IRE_TEST_UNLIMITED="0"):
            normal = self.footer()
        self.assertEqual(before, self.save.read_bytes())
        client = Mock()
        responses = []
        for raw in (unlimited.data, b"null", b'{"unlimited":1}', normal.data):
            response = Mock(status=200)
            response.read.return_value = raw
            responses.append(response)
        client.getresponse.side_effect = responses
        output = StringIO()
        poll = [([], [], [])]*7 + [([sys.stdin], [], [])]
        with patch.object(http.client, "HTTPConnection", return_value=client), \
                patch.object(select, "select", side_effect=poll), redirect_stdout(output):
            exec(display._BUDGET_MONITOR, {})
        self.assertEqual([display.budget_text(s) for s in output.getvalue().splitlines()],
                         ["Virtual shop    Unlimited · Testing", "", "",
                          "Virtual shop    $100.00 left today"])
