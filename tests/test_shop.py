"""Shop and black market checks against SystemData_PremiumShop and the C# API."""
import csv
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class Shop(EncryptedBMNet):
    def test_market_uses_trade_products_and_refresh_costs_fifty(self):
        c = self.create()
        with (ROOT / "DB_Data/SystemData_PremiumShop.csv").open(encoding="utf-8-sig", newline="") as f:
            pool = {int(r["Index"]) for r in csv.DictReader(f) if r["Category"] == "BlackMarket"}
        offers = self.send(c, 82301, is_refresh_market_list=False)["data"]
        self.assertEqual(len({o["Index"] for o in offers}), 6)
        self.assertTrue(all(o["Index"] in pool for o in offers))
        self.assertEqual(self.send(c, 82301)["data"], offers)
        gems = self.profile(c)["character_gem"]
        self.assertEqual(self.send(c, 82303)["remaind_gem"], gems - 50)
        self.db.adjust_currency("guest-A", gem=49 - (gems - 50))
        self.assert_rejected(c, 82303, 302)

    def test_item_for_bone_trade_deducts_exact_quantity(self):
        c = self.create()
        self.assert_rejected(c, 80803, 836, index=201000)
        bones = self.profile(c)["character_bone"]
        slot = self.db.add_item("guest-A", 96200, 10)
        for i, remaining in enumerate((5, 0), 1):
            trade = self.send(c, 80803, index=201000)
            self.assertEqual(trade["del_item"], dict(inven_sn=slot["inven_sn"], item_index=96200,
                                                      item_type=300, item_count=remaining))
            self.assertEqual(trade["remain_bone"], bones + 15*i)
        self.assertNotIn(slot["inven_sn"], self.inventory(c))
        self.assert_rejected(c, 80803, 836, index=201000)

    def test_split_reward_reports_every_changed_stack(self):
        c = self.create()
        self.assert_rejected(c, 80803, 302, index=127510)
        self.db.adjust_currency("guest-A", gem=1600)
        self.db.add_item("guest-A", 97250, 995)
        result = self.send(c, 80803, index=127510)
        slots = result["reward_items"]
        self.assertEqual(sorted((s["item_count"], s["get_item_count"]) for s in slots), [(6, 6), (999, 4)])
        self.assertEqual(len(set(s["inven_sn"] for s in slots)), 2)

    def test_weekly_purchase_limit_billing_and_mileage(self):
        c = self.create()
        self.assert_rejected(c, 80805, 901, SKU="125102")
        self.assert_rejected(c, 80803, 9995, index=126550)  # sale ended April 2020
        self.assert_rejected(c, 80803, 326, index=129061)
        before = self.profile(c)
        result = self.send(c, 80803, index=127511)
        self.assertEqual(result["remain_gem"], before["character_gem"] - 250)
        self.assertEqual(result["remain_bone"], before["character_bone"] + 1500)
        self.assertEqual(result["get_data"]["buy_count"], 1)
        self.assert_rejected(c, 80803, 907, index=127511)

    def test_monthly_step_prerequisite(self):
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
    def offer_days(self, indices):
        """Keep the monthly steps ordered and start a new day when an offer won't fit."""
        from Shop_Handler.catalog import shop
        now = 1_780_272_000  # June 1, 2026 at 00:00 UTC
        spent = 0
        for index in indices:
            price = shop.get(int(index))["virtual_cents"]
            self.assertTrue(0 < price <= 10_000, index)
            if spent + price > 10_000:
                now += 86400
                spent = 0
            spent += price
            yield index, now, spent

    def test_every_archived_product_grants_the_catalog_reward_without_billing(self):
        from Shop_Handler.logic import shop
        from collections import Counter
        with (ROOT / "DB_Data/SystemData_Package.csv").open(encoding="utf-8-sig") as f:
            packages = list(csv.DictReader(f))
        c = self.create()
        offers = sorted(i for i, r in shop.by_index.items() if r["currency"] == "pay")
        self.assertEqual(len(offers), 92)
        def inventory():
            result = Counter()
            for item in self.db.get_player("guest-A")["inventory"]:
                result[item["item_index"]] += item["item_count"]
            return result
        for index, now, spent in self.offer_days(offers):
            with self.subTest(index=index), patch("time.time", return_value=now):
                row = shop.get(index)
                before = self.db.get_currency("guest-A").copy()
                items = inventory()
                result = self.send(c, 80803, index=index, device_type=2)
                self.assertEqual(result["get_data"]["index"], index)
                self.assertEqual(self.db.get_player("guest-A")["virtual_shop"]["spent_cents"], spent)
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

    def test_browser_grant_is_local_bound_to_one_character_and_one_submission(self):
        import re
        c = self.create()
        other = self.create("guest-B", "Bear")
        self.assertEqual(c.get("/local-shop", base_url="http://example.org").status_code, 404)
        page = c.get("/local-shop").get_data(as_text=True)
        self.assertNotIn("guest-A", page)
        self.assertEqual(page.count('name="product"'), 92)
        from markupsafe import escape
        from scripts.local_offers import offer_labels
        for key, (name, _) in offer_labels().items():
            self.assertIn(f"<strong>{escape(name)}</strong>", page, key)
        self.assertNotIn("Half Price", page)
        with patch.dict("os.environ", IRE_SOLO="1"):
            private = c.get("/local-shop?find=127153").get_data(as_text=True)
            self.assertIn("by mail to your inbox", private)
            self.assertNotIn("each guild member", private)
        grant = re.search(r'name="product" value="125102">\s*<input type="hidden" name="token" value="(\w+)"', page)
        form = {"character": self.db.get_player("guest-A")["character_sn"], "product": 125102,
                "token": grant.group(1)}
        before = self.profile(c)["character_gem"]
        self.assertEqual(c.post("/local-shop", data=form, headers={"Origin": "https://example.org"}).status_code, 403)
        self.assertEqual(c.post("/local-shop", data=form).status_code, 303)
        self.assertEqual(c.post("/local-shop", data=form).status_code, 409)
        self.assertEqual(self.profile(c)["character_gem"], before + 2000)
        self.assertEqual(self.profile(other)["character_gem"], before)

    def test_midnight_calendar_boundaries_and_permanent_grants(self):
        from datetime import datetime, timezone
        # 1 June 2026 is both Monday and the first of a month.
        midnight = int(datetime(2026, 6, 1, tzinfo=timezone.utc).timestamp())
        with patch("time.time", return_value=midnight - 1) as clock:
            c = self.create()
            for index in (128650, 127500, 125163):
                res = self.send(c, 80803, index=index)
                self.assertEqual(res["get_data"]["re_buy_date"], "2026-06-01T00:00:00Z")
                self.assert_rejected(c, 80803, 907, index=index)
            self.send(c, 80803, index=128300)
            self.send(c, 80803, index=125400)
            # Old profiles recorded reinforcement packages as daily.
            with self.db.packet():
                self.db.get_player("guest-A")["shop_purchases"]["128300"]["scope"] = "daily"
            self.db._load()
            clock.return_value = midnight
            c, _ = self.login("guest-A")
            for index, date in ((128650, "2026-06-02"), (127500, "2026-06-08"), (125163, "2026-07-01")):
                res = self.send(c, 80803, index=index)
                self.assertEqual(res["get_data"]["re_buy_date"], date + "T00:00:00Z")
                self.assertEqual(res["get_data"]["buy_count"], 1)
            for index in (128300, 125400):
                self.assert_rejected(c, 80803, 907, index=index)
            clock.return_value += 86400
            self.send(c, 80803, index=128650)
            for index in (127500, 125163, 128300):
                self.assert_rejected(c, 80803, 907, index=index)

    def test_monthly_steps_and_member_inbox_survive_reload(self):
        from datetime import datetime, timezone
        midnight = int(datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp())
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
            self.assertEqual(result["get_data"]["re_buy_date"], "2027-01-01T00:00:00Z")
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
            self.assertIn("disabled>Claimed", buyer.get("/local-shop?find=127154").get_data(as_text=True))
            clock.return_value = midnight
            self.assertIn("Requires 127153", buyer.get("/local-shop?find=127154").get_data(as_text=True))
            self.assert_rejected(buyer, 80803, 9999, index=127154)
            self.send(buyer, 80803, index=127153)
            self.send(buyer, 80803, index=127154)

    def test_browser_form_replay_after_reload_and_calendar_reset(self):
        import re
        from concurrent.futures import ThreadPoolExecutor

        with patch("time.time", return_value=1_780_000_000) as clock:
            c = self.create()
            self.assertNotIn("disabled>Claimed", c.get("/local-shop?find=127153").get_data(as_text=True))
            self.assertIn("Requires 127153", c.get("/local-shop?find=127154").get_data(as_text=True))
            # Item variants use SystemData_Item.Localize instead of their own ID.
            variant = c.get("/local-shop?find=56370").get_data(as_text=True)
            self.assertIn("(#56370)", variant)
            self.assertNotIn("× Item ", variant)

            def form(index):
                page = c.get("/local-shop?find=" + str(index)).get_data(as_text=True)
                token = re.search(f'name="product" value="{index}">\\s*<input type="hidden" name="token" value="(\\w+)"', page)
                return dict(product=index, character=self.db.get_player("guest-A")["character_sn"], token=token[1])

            # Even an unlimited item must only be granted once per form.
            initial = form(125120)
            def submit(fields):
                return self.server.app.test_client().post("/local-shop", data=fields).status_code
            with ThreadPoolExecutor(max_workers=2) as workers:
                self.assertEqual(sorted(workers.map(submit, [initial, initial])), [303, 409])
            self.db._load()
            self.assertEqual(submit(initial), 409)
            self.assertEqual(self.db.get_shop_purchases("guest-A")["125120"]["count"], 1)
            self.assertEqual(submit(form(125120)), 303)
            daily = form(128650)
            self.assertEqual(submit(daily), 303)
            clock.return_value += 86400
            self.send(c, 80807)  # Expire the saved daily counter.
            self.db._load()
            self.assertEqual(submit(daily), 409)
            self.assertEqual(submit(form(128650)), 303)

    def test_all_browser_grants_and_repeated_submissions_after_reload(self):
        import re
        c = self.create()
        sn = self.db.get_player("guest-A")["character_sn"]
        products = re.findall(r'name="product" value="(\d+)"', c.get("/local-shop").get_data(as_text=True))
        self.assertEqual(len(set(products)), 92)
        for idx, now, spent in self.offer_days(products):
            with self.subTest(product=idx), patch("time.time", return_value=now):
                page = c.get("/local-shop", query_string={"find": idx}).get_data(as_text=True)
                form = re.search(rf'name="product" value="{idx}">\s*<input type="hidden" name="token" '
                                 r'value="(\w+)">\s*<button\s*>Grant</button>', page)
                self.assertIsNotNone(form)
                payload = dict(character=sn, product=idx, token=form[1])
                self.assertEqual(c.post("/local-shop", data=payload).status_code, 303)
                self.db._load()
                self.assertEqual(self.db.get_player("guest-A")["virtual_shop"]["spent_cents"], spent)
                saved = self.save.read_bytes()
                self.assertEqual(c.post("/local-shop", data=payload).status_code, 409)
                self.assertEqual(self.save.read_bytes(), saved)
