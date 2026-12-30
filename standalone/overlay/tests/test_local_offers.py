"""Check local 2.5.1 shop text with the exported English table, no Unity runtime."""
import csv
from decimal import Decimal
from pathlib import Path
import re
import unittest

from scripts import local_offers as offers

DATA = Path(__file__).resolve().parents[1] / "DB_Data"


def rows(table):
    with (DATA / f"SystemData_{table}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class LocalOffers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = {r["Keyword"]: r for r in rows("Localize_EN")}
        # Expansion builds export the final game strings to DB_Data. Recover
        # the original wording here to test the local offer transformation.
        originals=Path(__file__).parent / "fixtures/pre_solo_strings.csv"
        if originals.is_file():
            with originals.open(encoding="utf-8-sig", newline="") as src:
                cls.original.update((r["Keyword"],r) for r in csv.DictReader(src))
        cls.by_key = {k: v.copy() for k, v in cls.original.items()}
        cls.count = offers.update_descriptions(cls.by_key)
        cls.labels = offers.offer_labels()
        cls.paid = {r["Index"]: r for r in rows("PremiumShop") if r["BuyType"] == "Pay"}

    def text(self, index):
        return self.by_key[str(index)]["Contents"]

    def test_local_labels_do_not_change_other_products_or_placeholders(self):
        self.assertEqual(len(self.paid), 99)
        self.assertEqual(self.labels.keys(), self.paid.keys())
        self.assertEqual(self.count, 108)
        changed = {k for k in self.original if self.original[k] != self.by_key[k]}
        self.assertEqual(changed, self.paid.keys() | offers.SHOP_STRINGS.keys())
        for key, (title, text) in self.labels.items():
            self.assertEqual(self.by_key[key], dict(self.original[key], Name=title, Contents=text))
            price = Decimal(self.paid[key]["BuyPrice"])
            self.assertGreater(price, 0)
            self.assertTrue(text.startswith(f"Virtual ${price:.2f} · "), key)
            self.assertEqual(text.count("$"), 1, key)
            self.assertLessEqual(len(title), 25, key)
            self.assertEqual(title, " ".join(title.split()), key)
            self.assertNotRegex((title + text).lower(),
                                r"2017|% off|half price|double mileage|subscription|purchase|free|no claim limit", key)
        for key in ("PostMonthlyGemReward", "PostMonthlyDungeonReward", "PostMonthlyPremiumReward"):
            self.assertNotIn("Free", self.by_key[key]["Name"])
            self.assertEqual(self.text(key).format(29), "Day 29 of 29")
        self.assertIn("+2,400", self.text("MILEAGE").format("2,400"))
        self.assertNotIn("expires", self.text("EXTINCTIONMILEAGE").lower())

    def test_daily_budget_label_and_original_offer_prices(self):
        self.assertEqual(self.by_key["BILLING_ERROR"]["Name"], "Virtual shop")
        error = self.text("BILLING_ERROR")
        self.assertLessEqual(len(error), 40)
        self.assertIn("+$40 daily", error)
        self.assertIn("carries over", error)
        for _, text in self.labels.values():
            self.assertNotIn("within the daily limit", text)
        self.assertTrue(self.text(125163).startswith("Virtual $9.99 · "))
        self.assertTrue(self.text(125160).startswith("Virtual $99.99 · "))
        self.assertTrue(self.text(127500).startswith("Virtual $0.99 · "))
        self.assertTrue(self.text(128010).startswith("Virtual $4.99 · "))
        for key in offers.SHOP_STRINGS:
            self.assertNotIn("Free", self.by_key[key]["Name"] + self.text(key))
        self.assertEqual(offers.update_descriptions(self.by_key), self.count)
        for key, (title, text) in self.labels.items():
            self.assertEqual((self.by_key[key]["Name"], self.text(key)), (title, text))

    def test_login_rewards_are_per_sign_in_after_activation(self):
        for index, now, daily in (
            (125100, "1,200 gems", "200 gems"),
            (125101, "1,200 gems and 2 Expansion Keys", "100 gems, 2 keys and 10 Lesser Amber"),
            (125102, "2,000 gems", "100 gems, 600 Bone Shards and 100,000 gold"),
        ):
            text = self.text(index)
            self.assertIn("Claim every 30 days.", text)
            self.assertIn(now + " now.", text)
            self.assertIn("29 days (UTC) for " + daily + " in your Inbox", text)
            self.assertIn("Missed days expire", text)
        self.assertNotIn("300", self.text(125101))

    def test_reinforcement_grades_and_deliveries(self):
        for start, kind in ((128300, "Weapon"), (128310, "Armour")):
            self.assertIn("1,000 gems now.", self.text(start))
            for level, grade in ((15, "C"), (25, "B"), (35, "A")):
                self.assertIn(f"Lv{level}  15 {grade} {kind} Shards", self.text(start))
            for index in (start + 1, start + 2):
                text = self.text(index)
                self.assertIn("Inbox", text)
                self.assertEqual(re.findall(r"Lv(\d+)  (\d+)", text),
                                 [("30", "2"), ("32", "15"), ("34", "2"),
                                  ("36", "15"), ("38", "3"), ("40", "15")])
                self.assertIn(f"3 {kind} Boxes (C-S)", text)
                self.assertIn(f"15 B {kind} Shards", text)
                self.assertIn("Lv40  15 A Weapon Shards", text)  # both end in 97017

    def test_actual_totals_materials_and_claim_limits(self):
        for key, product in self.paid.items():
            if product["RewardType"] == "Gem" and int(product["DailyRewardAmount"]) == 0:
                self.assertIn(f"{int(product['RewardAmount']):,} gems", self.text(key))
        self.assertIn("once a week", self.text(125164))
        self.assertIn("up to 3 times a week", self.text(125166))
        self.assertIn("once every 2 days", self.text(127503))
        self.assertIn("once per character", self.text(128010))
        self.assertIn("Repeatable.", self.text(125105))
        self.assertEqual(self.labels["126002"][0], "Cloak of the Ancient King")
        self.assertIn("3 open skill shard slots", self.text(126008))
        self.assertIn("once a day", self.text(128650))
        self.assertIn("Sell both sacks", self.text(128650))
        self.assertIn("up to 3 times a day", self.text(128657))
        self.assertIn("A accessories · A skill shards", self.text(128042))
        self.assertIn("S+ accessories · Heroic skill shards", self.text(128112))
        for idx in range(128012, 128113, 10):
            self.assertNotRegex(self.text(idx).lower(), r"xp|scroll")
            self.assertIn("once per character", self.text(idx))
        self.assertIn("12,500 gems now and 500 in your Inbox", self.text(127157))
        self.assertIn("Claim Gem Reward 4 first.", self.text(127157))

    def test_audit_rejects_stale_text_or_grant_data(self):
        # Unity's Package rows omit LevelUp. The popup must still match the
        # same ordered grants that our server releases at those levels.
        def serialized(r):
            return {key: int(r[key]) for key in r.keys() & {
                "Index", "RewardAmount", "RewardIndex", "DailyRewardAmount", "Mileage",
                "StartBuyExp", "EndBuyExp", "MustBuyIndex", "LimitBuyCount", "ItemIndex"
            }} | {"RewardType": offers.REWARD_TYPES[r["RewardType"]]}

        shop = {int(k): serialized(r) for k, r in self.paid.items()}
        for row in shop.values():
            row["SubCategory"] = offers.SUBCATEGORIES[self.paid[str(row["Index"])]["SubCategory"]]
            if row["DailyRewardAmount"]:
                row["LimitBuyCount"] = 1
        packs = [serialized(r) for r in rows("Package") if r["Index"] in self.paid]
        self.assertEqual(offers.audit_descriptions(self.by_key, shop, packs), self.count)
        with self.assertRaisesRegex(ValueError, "125164"):
            offers.audit_descriptions({**self.by_key, "125164": self.original["125164"]}, shop, packs)
        with self.assertRaisesRegex(ValueError, "128301"):
            offers.audit_descriptions(self.by_key, {**shop, 128301: dict(shop[128301], SubCategory=1)}, packs)
        with self.assertRaisesRegex(ValueError, "125101"):
            offers.audit_descriptions(self.by_key, {**shop, 125101: dict(shop[125101], LimitBuyCount=0)}, packs)
        next(r for r in packs if r["Index"] == 128312 and r["ItemIndex"] == 97017)["ItemIndex"] = 97117
        with self.assertRaisesRegex(ValueError, "128312"):
            offers.audit_descriptions(self.by_key, shop, packs)
