"""Virtual USD budget through the real encrypted shop."""
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class BankedAllowance(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.clock = self.enterContext(patch("time.time", return_value=1_780_272_000 - 1))
        self.elapsed = self.enterContext(patch("expansion.shop_clock.elapsed", return_value=500000))
        self.client = self.create()

    def remaining(self, uid="guest-A"):
        from Shop_Handler.budget import balance
        return balance(self.db.get_player(uid))["remaining_cents"]

    def set_remaining(self, cents):
        with self.db.packet():
            self.db.get_player("guest-A")["virtual_shop"] = {
                "balance_cents": cents, "next_credit": self.elapsed.return_value+86400}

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
        self.assertEqual(self.remaining(),4000)
        self.assert_rejected(c,80803,901,index=125160,virtual_cents=0,player="second",price=0)
        self.send(c, 80803, index=125140, price=0, virtual_cents=1, is_free=True,
                  player="second", remaining_cents=100_000, device_type=2)
        self.assertEqual(self.remaining(),1001)
        self.send(c,80803,index=125130)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assert_rejected(c, 80803, 901, index=127500, price=0)
        self.assert_rejected(c, 80803, 901, index=125160)
        self.assert_rejected(c, 80805, 901, SKU="125160")
        self.assertEqual(self.remaining("second"), 4000)
        self.send(b, 80803, index=125130)
        self.assertEqual(self.remaining("second"), 3001)
        self.send(c, 80803, index=126300)
        self.send(c, 80803, index=126300)
        self.assertEqual(self.remaining(), 2)

    def test_day_ten_and_ten_empty_days(self):
        from Shop_Handler.budget import balance, charge
        p = {}
        self.assertFalse(charge(p, 4001))
        self.assertEqual(p, {})
        self.assertTrue(charge(p, 4000))
        self.assertFalse(charge(p, 1))
        self.elapsed.return_value += 9*86400
        self.assertEqual(self.remaining(),40_000)
        for _ in range(4):
            self.send(self.client,80803,index=125160)
        self.assertEqual(self.remaining(),4)
        self.elapsed.return_value += 86400
        self.assertEqual(balance(p)["remaining_cents"],40000)
        self.assertTrue(charge(p,40000))
        self.assertFalse(charge(p,1))
        self.elapsed.return_value += 1000*86400
        self.assertEqual(balance(p)["remaining_cents"],4_000_000)

    def test_active_legacy_windows_and_expired_windows(self):
        from Shop_Handler.budget import balance, migrate
        today = self.clock.return_value // 86400
        for spent in (0,199,3999,4000,4001,9999,10000,24790,100000):
            for window in ({"day":today},{"reset_at":self.clock.return_value+86400}):
                for last in (self.clock.return_value,self.clock.return_value+3*86400):
                    p = dict(virtual_shop=dict(window,spent_cents=spent),last_login=last)
                    expected = 4000 if last > self.clock.return_value else max(0,4000-spent)
                    self.assertEqual(balance(p)["remaining_cents"],expected)
                    migrate(p)
                    self.clock.return_value += 10*86400
                    migrate(p)
                    self.clock.return_value -= 10*86400
                    self.assertEqual(balance(p)["remaining_cents"],expected)
                    self.elapsed.return_value += 86400
                    self.assertEqual(balance(p)["remaining_cents"],expected+4000)

    def test_legacy_counter_validation_keeps_the_old_upper_bound(self):
        from Shop_Handler.budget import balance
        today = self.clock.return_value // 86400
        self.assertEqual(balance({"virtual_shop": dict(day=today, spent_cents=100_000)})["remaining_cents"], 0)
        for day in (today, today - 1):
            for spent in (100_001, -1, 1.5, True, "199"):
                with self.subTest(day=day, spent=spent), self.assertRaises(ValueError):
                    balance({"virtual_shop": dict(day=day, spent_cents=spent)})

    def test_exact_limit_one_cent_short_and_24_hour_credit(self):
        self.set_remaining(998)
        self.assert_rejected(self.client, 80803, 901, index=128650)
        self.set_remaining(999)
        self.send(self.client, 80803, index=128650)
        self.assertEqual(self.remaining(), 0)
        self.assert_rejected(self.client, 80803, 901, index=125120)
        for shift in (-86400,86400,86400*10000):
            self.clock.return_value += shift
            self.assertEqual(self.remaining(),0)
        self.elapsed.return_value += 86400-1
        self.assertEqual(self.remaining(),0)
        self.elapsed.return_value += 1
        self.db._load()
        self.assertEqual(self.remaining(),4000)
        self.send(self.client, 80803, index=128650)
        self.assertEqual(self.remaining(),3001)
        self.assert_rejected(self.client, 80803, 907, index=128650)
        self.elapsed.return_value += 86400 * 3
        self.assertEqual(self.remaining(),15001)

    def test_failed_grants_and_later_subscription_deliveries_never_charge(self):
        self.assert_rejected(self.client, 80803, 9999, index=127154)
        with patch("Shop_Handler.logic._grant_reward", side_effect=ValueError("invalid grant")):
            self.assert_rejected(self.client, 80803, 9999, index=125130)
        self.assertEqual(self.remaining(), 4000)
        self.send(self.client, 80803, index=125100)
        self.assertEqual(self.remaining(), 3501)
        self.clock.return_value += 86400
        c, _ = self.login("guest-A")
        self.send(c, 80703)
        self.assertEqual(self.remaining(), 3501)

    def test_concurrent_final_purchase_is_charged_only_once(self):
        c = self.client
        second, _ = self.login("guest-A")
        self.set_remaining(999)
        gems = self.profile(c)["character_gem"]
        def attempt(client):
            from crypto_utils import aes_decode_urlsafe, aes_encode_urlsafe
            packet = json.dumps({"pid": 80803, "packet": json.dumps({"index": 125130})})
            reply = client.post("/patch/", data={"payload": aes_encode_urlsafe(packet.encode())})
            self.assertEqual(reply.status_code, 200)
            outer = json.loads(aes_decode_urlsafe(reply.get_data(as_text=True)))
            self.assertEqual(outer["pid"], 80804)
            return json.loads(outer["packet"])["error_code"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, (c, second))), [0, 901])
        self.db._load()
        self.assertEqual(self.profile(c)["character_gem"], gems + 1100)
        self.assertEqual(self.remaining(), 0)
        self.assertEqual(self.db.get_shop_purchases("guest-A")["125130"]["count"], 1)

    def test_two_offers_finish_allowance_without_overspending(self):
        self.set_remaining(998)
        self.send(self.client, 80803, index=125120)
        self.assertEqual(self.remaining(), 499)
        self.assert_rejected(self.client, 80803, 901, index=128650)
        self.send(self.client, 80803, index=125120)
        self.assertEqual(self.remaining(), 0)
        self.assert_rejected(self.client, 80803, 901, index=125120)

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
            self.assertEqual(view().get_json(), dict(daily_cents=4000, remaining_cents=3801,
                                                      next_credit=self.elapsed.return_value + 86400,seconds_left=86400))
            self.assertEqual(before, self.save.read_bytes())
            reinstalled, _ = self.login("reinstall")
            self.send(reinstalled, 80803, index=125105)
            self.assertEqual(view().get_json()["remaining_cents"], 3602)
            self.assertEqual(self.db.list_players(), ["guest-A"])

    def test_later_spending_does_not_slide_next_credit(self):
        from Shop_Handler.budget import balance,charge,migrate
        start=self.elapsed.return_value
        p={}
        migrate(p)
        self.assertTrue(charge(p,199))
        self.elapsed.return_value+=86399
        self.assertTrue(charge(p,3801))
        self.assertFalse(charge(p,1))
        self.assertEqual(balance(p)["next_credit"],start+86400)
        self.elapsed.return_value+=1
        self.assertTrue(charge(p,4000))
        self.assertEqual(balance(p)["next_credit"],start+2*86400)
        self.elapsed.return_value+=86400*2+300
        migrate(p)
        self.assertEqual(balance(p)["seconds_left"],86100)
        self.assertEqual(balance(p)["remaining_cents"],8000)
