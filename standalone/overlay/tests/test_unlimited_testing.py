"""A stale client flag, environment variable or profile must never change the allowance."""
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class ReleaseBudget(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.clock = self.enterContext(patch("time.time", return_value=1_780_272_111))
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                     IRE_TEST_UNLIMITED="1", IRE_LOCAL_SHOP="1"))
        self.elapsed=self.enterContext(patch("expansion.shop_clock.elapsed",return_value=5000))
        self.c = self.create()

    def footer(self):
        return self.c.get("/local-budget", base_url="http://127.0.0.1:8080").get_json()

    def test_legacy_flags_cannot_override_allowance(self):
        with self.db.packet():
            self.db.get_player("guest-A")["journey"] = {"stock": True, "revision": 1, "loan": {"slots": {}}}
        self.assertEqual(self.footer()["daily_cents"],4000)
        before = self.profile(self.c)["character_gem"]
        for _ in range(4):
            self.send(self.c,80803,index=125130,unlimited=True)
        self.assertEqual(self.footer()["remaining_cents"],4)
        for idx in (125160,127500,125130):
            self.assert_rejected(self.c,80803,901,index=idx,unlimited=True,price=0)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.profile(self.c)["character_gem"],before+4400)
        self.assertEqual(self.footer()["remaining_cents"],4)
        self.clock.return_value += 259200
        self.assertEqual(self.footer()["remaining_cents"],4)
        self.elapsed.return_value+=259200
        self.assertEqual(self.footer()["remaining_cents"],12004)
        self.send(self.c,80803,index=125160)
        self.assertEqual(self.footer()["remaining_cents"],2005)

    def test_reject_invalid_charges(self):
        from Shop_Handler.budget import balance,charge
        for key in ("IRE_SOLO", "IRE_EDITION_SOLO", "IRE_TEST_UNLIMITED"):
            for value in ("0","1"):
                with patch.dict(os.environ, {key:value}):
                    p={"journey":{"stock":True}}
                    self.assertFalse(charge(p, 10001))
                    self.assertEqual(balance(p)["remaining_cents"], 4000)
        for value in (-1, 0, 1.5, True):
            with self.assertRaises(ValueError):
                charge({}, value)
        self.assert_rejected(self.c, 80803, 9999, index=127154)
        self.send(self.c, 80803, index=128650)
        self.assert_rejected(self.c, 80803, 907, index=128650)
        self.assert_rejected(self.c, 80805, 901, SKU="125160")
        self.assertEqual(self.footer()["remaining_cents"],3001)
