"""Shop and black market checks against SystemData_PremiumShop and the C# API."""
import csv
from unittest.mock import patch

from expansion.shop100 import LEVEL_PACKS
from replay import ROOT
from test_server import EncryptedBMNet


class Shop(EncryptedBMNet):
    def test_retired_test_packages_are_hidden_and_unpurchasable(self):
        if int((ROOT / "patch/Android/251/0/bundle_version.txt").read_text()) < 53:
            self.skipTest("Requires the Edition 53 catalog")
        c = self.create()
        self.db.set_currency("guest-A", gold=1000)
        old = self.db.add_item("guest-A", 855015)["inven_sn"]
        products = {p["index"] for p in self.send(c, 80807)["product_data"]}
        self.assertIn(126301, products)
        for index in (125000, 125001):
            self.assertNotIn(index, products)
            self.assert_rejected(c, 80803, 9995, index=index)
        self.assertEqual(self.inventory(c)[old]["item_index"], 855015)

    def test_market_uses_trade_products_and_refresh_costs_fifty(self):
        c = self.create()
        with (ROOT / "DB_Data/SystemData_PremiumShop.csv").open(encoding="utf-8-sig", newline="") as f:
            pool = {int(r["Index"]) for r in csv.DictReader(f) if r["Category"] == "BlackMarket"}
        offers = self.send(c, 82301, is_refresh_market_list=False)["data"]
        self.assertEqual(len({o["Index"] for o in offers}), 12)
        self.assertTrue(all(o["Index"] in pool for o in offers))
        self.assertEqual(self.send(c, 82301)["data"], offers)
        gems = self.profile(c)["character_gem"]
        self.assertEqual(self.send(c, 82303)["remaind_gem"], gems - 50)
        self.db.adjust_currency("guest-A", gem=49 - (gems - 50))
        self.assert_rejected(c, 82303, 302)

    def test_item_for_bone_trade_deducts_exact_quantity(self):
        c = self.create()
        self.assert_rejected(c, 80803, 820, index=201000)
        with patch("expansion.black_market.draw", return_value=[
                201000, 201035, 201075, 202000, 202040, 202100, 201002,
                201005, 201007, 201010, 201012, 202120]):
            self.send(c, 82301)
            self.assert_rejected(c, 80803, 836, index=201000)
            bones = self.profile(c)["character_bone"]
            slot = self.db.add_item("guest-A", 96200, 10)
            for i, remaining in enumerate((5, 0), 1):
                if i == 2:
                    self.send(c, 82303)
                trade = self.send(c, 80803, index=201000)
                self.assertEqual(trade["del_item"], dict(inven_sn=slot["inven_sn"], item_index=96200,
                                                          item_type=300, item_count=remaining))
                self.assertEqual(trade["remain_bone"], bones + 15*i)
                self.assert_rejected(c, 80803, 822, index=201000)
        self.assertNotIn(slot["inven_sn"], self.inventory(c))

    def test_split_reward_reports_every_changed_stack(self):
        c = self.create()
        self.assert_rejected(c, 80803, 302, index=127510)
        self.db.adjust_currency("guest-A", gem=1600)
        self.db.add_item("guest-A", 97250, 995)
        result = self.send(c, 80803, index=127510)
        slots = result["reward_items"]
        self.assertEqual(sorted((s["item_count"], s["get_item_count"]) for s in slots), [(6, 6), (999, 4)])
        self.assertEqual(len(set(s["inven_sn"] for s in slots)), 2)

    def test_two_day_purchase_limit_billing_and_mileage(self):
        c = self.create()
        self.assert_rejected(c, 80805, 901, SKU="125102")
        self.assert_rejected(c, 80803, 9995, index=126550)  # sale ended April 2020
        self.assert_rejected(c, 80803, 326, index=129061)
        before = self.profile(c)
        result = self.send(c, 80803, index=127515)
        self.assertEqual(result["remain_gem"], before["character_gem"] - 250)
        item, = result["reward_items"]
        self.assertEqual((item["item_index"], item["get_item_count"]), (97400, 5))
        self.assertEqual(result["remain_bone"], before["character_bone"])
        self.assertEqual(result["get_data"]["buy_count"], 1)
        self.assert_rejected(c, 80803, 907, index=127515)

    def test_weekly_step_prerequisite(self):
        c = self.create()
        self.db.adjust_currency("guest-A", gem=8000)
        self.assert_rejected(c, 80803, 9999, index=127010)
        step = self.send(c, 80803, index=127000)
        self.assertNotEqual(step["get_data"]["re_buy_date"], "1970-01-01T00:00:00Z")
        follow = self.send(c, 80803, index=127010)
        self.assertEqual(follow["remain_gem"], step["remain_gem"] - 3000)

    def test_free_forge_then_paid_draw_preserves_cooldown(self):
        c = self.create()
        gems = self.profile(c)["character_gem"]
        now = 1_700_000_000
        with patch("time.time", return_value=now):
            free = self.send(c, 80803, index=126300)
            self.assertEqual(free["remain_gem"], gems)
            self.assertTrue(free["reward_items"])
        with patch("time.time", return_value=now + 60):
            paid = self.send(c, 80803, index=126300)
            self.assertEqual(paid["remain_gem"], gems - 150)
            self.assertEqual(self.send(c, 82507)["freebuy_remind_sec"], 86400 - 60)
            deadline = free["get_data"]["re_buy_date"]
            self.assertEqual(paid["get_data"]["re_buy_date"], deadline)
            info = self.send(c, 80807)["product_data"]
            self.assertEqual(next(p for p in info if p["index"] == 126300)["re_buy_date"], deadline)
        with patch("time.time", return_value=now + 86400):
            next_day = self.send(c, 80803, index=126300)
            self.assertEqual(next_day["remain_gem"], gems - 150)

class LocalGrants(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        from expansion import shop_clock
        self.enterContext(patch.object(shop_clock, 'elapsed', side_effect=lambda: shop_clock.now()))

    def offer_days(self, indices):
        """Keep the weekly steps ordered and start a new day when an offer won't fit."""
        from Shop_Handler.catalog import shop
        now = 1_780_272_000  # June 1, 2026 at 00:00 UTC
        spent = 0
        for index in indices:
            price = shop.get(int(index))["virtual_cents"]
            self.assertTrue(0 < price <= 10_000, index)
            # Claim the full five-step chain from banked credit in one week.
            if index == 127153:
                now += 7 * 86400
                spent = 0
            elif spent + price > 10_000 and not 127154 <= index <= 127157:
                now += 3 * 86400
                spent = 0
            spent += price
            yield index, now, spent

    def test_new_cap_enforces_every_archived_price_without_billing(self):
        from Shop_Handler.catalog import shop
        offers = sorted(i for i, r in shop.by_index.items() if r["currency"] == "pay" and r["sell"])
        self.assertEqual(len(offers), 86)
        with patch("time.time", return_value=1_780_272_000-2*86400):
            c = self.create()
        affordable = 0
        paid = 0
        for offset, index in enumerate(offers):
            # Keep all five prerequisite purchases within the same week.
            day = offers.index(127153) if 127153 <= index <= 127157 else offset
            with self.subTest(index=index), patch("time.time", return_value=1_780_272_000+259200*day):
                row = shop.get(index)
                if index in LEVEL_PACKS:
                    with self.db.packet():
                        self.db.get_player("guest-A")["character_exp"] = row["start_buy_exp"]
                price = row["virtual_cents"]
                self.assertLessEqual(price, 10_000)
                result = self.send(c, 80803, index=index, device_type=2)
                self.assertEqual(result["get_data"]["index"], index)
                paid += price
                self.assertEqual(self.db.get_player("guest-A")["virtual_shop"]["balance_cents"], (day+1)*12_000 - paid)
                affordable += 1
        self.assertEqual(affordable, 86)

    def test_every_archived_product_grants_the_catalog_reward_without_billing(self):
        from Shop_Handler.logic import shop
        from collections import Counter
        with (ROOT / "DB_Data/SystemData_Package.csv").open(encoding="utf-8-sig") as f:
            packages = list(csv.DictReader(f))
        with patch("time.time", return_value=1_780_272_000-2*86400):
            c = self.create()
        paid = 0
        offers = sorted(i for i, r in shop.by_index.items() if r["currency"] == "pay" and r["sell"])
        self.assertEqual(len(offers), 86)
        def inventory():
            result = Counter()
            for item in self.db.get_player("guest-A")["inventory"]:
                result[item["item_index"]] += item["item_count"]
            return result
        for index, now, spent in self.offer_days(offers):
            with self.subTest(index=index), patch("time.time", return_value=now):
                row = shop.get(index)
                if index in LEVEL_PACKS:
                    with self.db.packet():
                        self.db.get_player("guest-A")["character_exp"] = row["start_buy_exp"]
                before = self.db.get_currency("guest-A").copy()
                items = inventory()
                result = self.send(c, 80803, index=index, device_type=2)
                self.assertEqual(result["get_data"]["index"], index)
                paid += row["virtual_cents"]
                earned = 12000 + ((now - 1_780_272_000)//86400)*4000
                self.assertEqual(self.db.get_player("guest-A")["virtual_shop"]["balance_cents"], earned - paid)
                gains = Counter(mileage=row["mileage_bonus"])
                expected = Counter()
                lines = [r for r in packages if int(r["Index"]) == index] if row["reward_type"] == "Package" else [
                    dict(RewardType=row["reward_type"], RewardAmount=row["reward_amount"], ItemIndex=row["reward_index"])]
                self.assertTrue(lines)
                if 127153 <= index <= 127157:
                    direct, mailed = lines
                    self.assertEqual(mailed["RewardType"], "Gem")
                    lines = [direct]
                for line in lines:
                    if int(line.get("LevelUp", 0)):
                        self.assertIn(str(index), self.db.get_player("guest-A")["level_packages"])
                        continue
                    kind, amount = line["RewardType"].lower(), int(line["RewardAmount"])
                    if kind == "item":
                        expected[int(line["ItemIndex"])] += max(amount, 1)
                    else:
                        gains[kind] += amount
                if index == 125101:
                    expected[97400] += 2
                self.assertEqual(inventory() - items, expected)
                for coin in ("gold", "gem", "bone", "mileage"):
                    self.assertEqual(result["remain_" + coin], before[coin] + gains[coin])
        self.assert_rejected(c, 80803, 9995, index=125999999)
        self.assert_rejected(c, 80805, 901, SKU="125101")

    def test_subscription_deliveries_survive_restarts_without_duplicates(self):
        now = 1_780_000_000
        with patch("time.time", return_value=now):
            c = self.create()
            self.send(c, 80701)
            self.send(c, 80703)
            for index in (125100, 125101, 125102):
                self.send(c, 80803, index=index)
                self.assert_rejected(c, 80803, 907, index=index)
            self.db._load()
        with patch("time.time", return_value=now + 86400):
            c, _ = self.login("guest-A")
            c, _ = self.login("guest-A")
            mail = self.send(c, 80701)["post_list"]
            self.assertEqual(len(mail), 7)
            self.assertEqual(sorted(m["post_type"] for m in mail), [9, 15, 15, 15, 16, 16, 16])
            self.assertEqual({m["day_count"] for m in mail}, {1})
            before = self.db.get_currency("guest-A").copy()
            claimed = self.send(c, 80703)
            for key, amount in dict(gem=400, bone=600, gold=100000).items():
                self.assertEqual(claimed["remain_" + key], before[key] + amount)
            self.assertEqual(self.send(c, 80703)["remain_gem"], claimed["remain_gem"])
            self.assertEqual(self.send(c, 80701)["post_list"], [])
        with patch("time.time", return_value=now + 29 * 86400):
            c, _ = self.login("guest-A")
            mail = self.send(c, 80701)["post_list"]
            self.assertEqual(len(mail), 7)
            self.assertEqual({m["day_count"] for m in mail}, {29})
            self.send(c, 80703)
            self.assert_rejected(c, 80803, 907, index=125102)
        with patch("time.time", return_value=now + 30 * 86400):
            c, _ = self.login("guest-A")
            self.assertEqual(self.send(c, 80701)["post_list"], [])
            self.send(c, 80803, index=125102)

    def test_browser_grants_are_absent(self):
        c = self.create()
        sn = self.db.get_player("guest-A")["character_sn"]
        before = self.save.read_bytes()
        self.assertEqual(c.get("/local-shop").status_code, 404)
        self.assertEqual(c.post("/local-shop", data={"product":125102,"character":sn}).status_code, 404)
        self.assertEqual(before, self.save.read_bytes())

    # Isolate the product calendar from the independent bank balance.
    @patch("Shop_Handler.budget.DAILY_CENTS", 100_000)
    def test_midnight_calendar_boundaries_and_permanent_grants(self):
        from datetime import datetime, timezone
        # Monday, 8 June 2026 starts a new two-day period too.
        midnight = int(datetime(2026, 6, 8, tzinfo=timezone.utc).timestamp())
        with patch("time.time", return_value=midnight - 1) as clock:
            c = self.create()
            for index in (128650, 127500, 125163):
                res = self.send(c, 80803, index=index)
                self.assertEqual(res["get_data"]["re_buy_date"], "2026-06-08T00:00:00Z")
                self.assert_rejected(c, 80803, 907, index=index)
            self.send(c, 80803, index=128300)
            self.send(c, 80803, index=125400)
            # Old profiles recorded reinforcement packages as daily.
            with self.db.packet():
                self.db.get_player("guest-A")["shop_purchases"]["128300"]["scope"] = "daily"
            self.db._load()
            clock.return_value = midnight
            c, _ = self.login("guest-A")
            for index, date in ((128650, "2026-06-09"), (127500, "2026-06-10"), (125163, "2026-06-15")):
                res = self.send(c, 80803, index=index)
                self.assertEqual(res["get_data"]["re_buy_date"], date + "T00:00:00Z")
                self.assertEqual(res["get_data"]["buy_count"], 1)
            for index in (128300, 125400):
                self.assert_rejected(c, 80803, 907, index=index)
            clock.return_value += 86400
            self.send(c, 80803, index=128650)
            for index in (127500, 125163, 128300):
                self.assert_rejected(c, 80803, 907, index=index)

    @patch("Shop_Handler.budget.DAILY_CENTS", 10_000)
    def test_weekly_steps_and_member_inbox_survive_reload(self):
        from datetime import datetime, timezone
        midnight = int(datetime(2027, 1, 4, tzinfo=timezone.utc).timestamp())
        with patch("time.time", return_value=midnight - 1) as clock:
            buyer = self.create()
            member = self.create("guest-B", "Bear")
            outsider = self.create("guest-C", "Owl")
            for client in (buyer, member, outsider):
                self.send(client, 80701)
                self.send(client, 80703)
            self.send(buyer, 84105, guild_name="Birds", emblem=1)
            guild = self.send(buyer, 84103)["guild_sn"]
            self.send(member, 84107, guild_sn=guild)
            self.send(buyer, 84111, target_character_sn=self.profile(member)["character_sn"], proc_type=0)
            before = self.profile(buyer)["character_gem"]
            self.assert_rejected(buyer, 80803, 9999, index=127154)
            result = self.send(buyer, 80803, index=127153)
            self.assertEqual(result["remain_gem"], before + 1100)
            self.assertEqual(result["get_data"]["re_buy_date"], "2027-01-04T00:00:00Z")
            self.assert_rejected(buyer, 80803, 907, index=127153)
            self.db._load()
            for client in (buyer, member):
                card, = self.send(client, 80701)["post_list"]
                self.assertEqual((card["post_type"], card["attach_item_count"]), (211, 50))
                self.assertEqual(card["target_character_name"], "Raven")
                expected = self.profile(client)["character_gem"] + 50
                for _ in range(2):
                    self.assertEqual(self.send(client, 80703)["remain_gem"], expected)
            self.assertEqual(self.send(outsider, 80701)["post_list"], [])
            self.send(buyer, 80803, index=127154)
            self.assert_rejected(buyer, 80803, 907, index=127154)
            clock.return_value = midnight
            self.assert_rejected(buyer, 80803, 9999, index=127154)
            self.send(buyer, 80803, index=127153)
            self.send(buyer, 80803, index=127154)

