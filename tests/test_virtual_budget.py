"""Virtual USD budget through the real encrypted shop and local grant routes."""
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import os
import re
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class DailyAllowance(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.clock = self.enterContext(patch("time.time", return_value=1_780_272_000 - 1))
        self.client = self.create()

    def remaining(self, uid="guest-A"):
        from Shop_Handler.budget import balance
        return balance(self.db.get_player(uid))["remaining_cents"]

    def set_remaining(self, cents):
        with self.db.packet():
            self.db.get_player("guest-A")["virtual_shop"] = {
                "day": self.clock.return_value // 86400, "spent_cents": 100_000 - cents}

    def test_all_pay_prices_are_from_the_original_table(self):
        from Shop_Handler.catalog import shop
        from Shop_Handler.budget import price_cents
        with (ROOT / "DB_Data/SystemData_PremiumShop.csv").open(encoding="utf-8-sig") as src:
            rows = list(csv.DictReader(src))
        self.assertEqual(sum(r["BuyType"] == "Pay" for r in rows), 92)
        for r in rows:
            expected = int(Decimal(r["BuyPrice"]) * 100) if r["BuyType"] == "Pay" else 0
            self.assertEqual(shop.get(int(r["Index"]))["virtual_cents"], expected)
        for price in ("0", "-9.99", "0.001", "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                price_cents(price)

    def test_original_price_client_fields_ignored_and_independent_players(self):
        c = self.client
        b = self.create("second", "Willow")
        self.assertNotIn("virtual_shop", self.db.get_player("guest-A"))
        for n in range(10):
            self.send(c, 80803, index=125160, price=0, virtual_cents=1, is_free=True,
                      player="second", remaining_cents=100000, device_type=2)
            self.assertEqual(self.remaining(), 100000 - 9999 * (n + 1))
        self.assertEqual(self.remaining(), 10)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assert_rejected(c, 80803, 901, index=127500, price=0)
        self.assert_rejected(c, 80803, 901, index=125160)
        self.assert_rejected(c, 80805, 901, SKU="125160")
        self.assertEqual(self.remaining("second"), 100000)
        self.send(b, 80803, index=125160)
        self.assertEqual(self.remaining("second"), 90001)
        self.assertEqual(self.remaining(), 10)
        self.send(c, 80803, index=126300)  # Timer-based free forge draw.
        self.send(c, 80803, index=126300)  # Ordinary gem draw.
        self.assertEqual(self.remaining(), 10)

    def test_exact_limit_one_cent_short_and_utc_rollover(self):
        self.set_remaining(998)
        self.assert_rejected(self.client, 80803, 901, index=128650)
        self.set_remaining(999)
        self.send(self.client, 80803, index=128650)
        self.assertEqual(self.remaining(), 0)
        self.assert_rejected(self.client, 80803, 901, index=125120)
        self.clock.return_value -= 86400
        self.assertEqual(self.remaining(), 0)
        self.clock.return_value += 86401
        self.db._load()
        self.assertEqual(self.remaining(), 100000)
        self.send(self.client, 80803, index=128650)
        self.assertEqual(self.remaining(), 99001)
        self.assert_rejected(self.client, 80803, 907, index=128650)
        self.clock.return_value += 86400 * 3
        self.assertEqual(self.remaining(), 100000)

    def test_failed_grants_and_later_subscription_deliveries_never_charge(self):
        self.assert_rejected(self.client, 80803, 9999, index=127154)
        with patch("Shop_Handler.logic._grant_reward", side_effect=ValueError("invalid grant")):
            self.assert_rejected(self.client, 80803, 9999, index=125160)
        self.assertEqual(self.remaining(), 100000)
        self.send(self.client, 80803, index=125102)
        self.assertEqual(self.remaining(), 98001)
        self.clock.return_value += 86400
        c, _ = self.login("guest-A")
        self.send(c, 80703)
        self.assertEqual(self.remaining(), 100000)

    def test_concurrent_final_purchase_is_charged_only_once(self):
        c = self.client
        second, _ = self.login("guest-A")
        self.set_remaining(9999)
        gems = self.profile(c)["character_gem"]
        def attempt(client):
            from crypto_utils import aes_decode_urlsafe, aes_encode_urlsafe
            packet = json.dumps({"pid": 80803, "packet": json.dumps({"index": 125160})})
            reply = client.post("/patch/", data={"payload": aes_encode_urlsafe(packet.encode())})
            self.assertEqual(reply.status_code, 200)
            outer = json.loads(aes_decode_urlsafe(reply.get_data(as_text=True)))
            self.assertEqual(outer["pid"], 80804)
            return json.loads(outer["packet"])["error_code"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, (c, second))), [0, 901])
        self.db._load()
        self.assertEqual(self.profile(c)["character_gem"], gems + 12500)
        self.assertEqual(self.remaining(), 0)
        self.assertEqual(self.db.get_shop_purchases("guest-A")["125160"]["count"], 1)

    def test_local_picker_shares_the_budget_and_checks_stale_forms(self):
        c = self.client
        sn = self.db.get_player("guest-A")["character_sn"]
        def form(idx):
            page = c.get(f"/local-shop?find={idx}").get_data(as_text=True)
            token = re.search(fr'name="product" value="{idx}">\s*<input type="hidden" name="token" value="(\w+)"', page)
            return dict(character=sn, product=idx, token=token[1])
        self.set_remaining(1498)
        larger = form(128650)
        self.send(c, 80803, index=125130)
        # A still valid token for another offer cannot bypass the budget.
        response = c.post("/local-shop", data=larger)
        self.assertEqual(response.status_code, 409)
        self.assertIn("virtual shop budget", response.get_data(as_text=True))
        page = c.get("/local-shop?find=125130").get_data(as_text=True)
        self.assertIn("$4.99 of $1,000.00", page)
        self.assertIn("Virtual $9.99", page)
        self.assertIn("disabled>Over budget", page)
        saved = self.save.read_bytes()
        self.assertEqual(c.post("/local-shop", data=form(125130)).status_code, 409)
        self.assertEqual(saved, self.save.read_bytes())
        self.assertEqual(c.post("/local-shop", data=form(125120)).status_code, 303)
        self.assertEqual(self.remaining(), 0)
        self.assert_rejected(c, 80803, 901, index=125120)

    def test_solo_display_is_read_only_and_pairing_preserves_budget(self):
        c = self.client
        self.send(c, 80803, index=125105)
        def view(**kwargs):
            return c.get("/local-budget", base_url="http://127.0.0.1:8080", **kwargs)
        self.assertEqual(view().status_code, 404)
        with patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"):
            self.assertEqual(view(environ_base={"REMOTE_ADDR":"192.0.2.1"}).status_code, 404)
            self.assertEqual(c.get("/local-budget", base_url="http://example.org").status_code, 404)
            before = self.save.read_bytes()
            self.assertEqual(view().get_json(), dict(limit_cents=100000, remaining_cents=99801,
                                                      reset_at=self.clock.return_value + 1))
            self.assertEqual(before, self.save.read_bytes())
            reinstalled, _ = self.login("reinstall")
            self.send(reinstalled, 80803, index=125105)
            self.assertEqual(view().get_json()["remaining_cents"], 99602)
            self.assertEqual(self.db.list_players(), ["guest-A"])
