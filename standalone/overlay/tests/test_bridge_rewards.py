"""Legacy inventory still works without awarding new Bridge prizes."""
import csv
import os
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from expansion import bridge_rewards as br, returns, rifts
from replay import ROOT
from test_server import EncryptedBMNet


def catalog(name):
    with (ROOT / f"DB_Data/SystemData_{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class BridgeAppraisals(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        cls.items = {int(row["Index"]): row for row in catalog("Item")}
        if br.OW_WEAPON not in cls.items:
            raise unittest.SkipTest("Requires the extended Bridge catalog")
        super().setUpClass()
        from WorldUtilities.item_handler import ITEM_CSV
        from WorldUtilities.item_handler_boxes import pools
        cls.boxes, cls.products = pools(ITEM_CSV)

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.c = self.create()

    def test_only_legacy_boxes_remain(self):
        self.assertFalse(any(145005 <= int(r["Index"]) <= 147050 for r in catalog("Package")))
        for key in range(1, 7):
            (weight, pool), = self.boxes[br.BASE + key]
            self.assertEqual(weight, 1000)
            self.assertEqual(len(pool), (36, 30, 39)[(key - 1) % 3])
            for item in pool:
                record = self.items[item]
                self.assertEqual(record["Rarity"], "OtherWorldly" if key < 4 else "Hero")
                self.assertEqual(record["Category"], ("Weapon", "Armor", "Shard")[(key - 1) % 3])
        for depth in (4, 5, 6):
            (weight, pool), = self.boxes[br.OFFERINGS[depth]]
            self.assertEqual(weight, 1000)
            self.assertEqual(len(set(pool)), len(returns.ORDER[depth]))
            self.assertEqual(set(pool), {rifts.offering(d, n) for d, n in rifts.ALL_CARDS.values() if d == depth})
        self.assertFalse(any(i >= br.BASE for options in self.products.values() for _, pool in options for i in pool))

    def test_every_mystery_chest_probability_boundary_and_receipt(self):
        weights = ((950, 50), (800, 190, 10), (500, 470, 30), (200, 730, 70))
        for key, odds in zip(br.CHESTS, weights):
            start = 0
            for (weight, pool), rarity, expected in zip(self.boxes[key], br.RARITIES, odds):
                self.assertEqual(weight, expected)
                self.assertEqual(len(set(pool)), 66)
                for idx in pool:
                    row = self.items[idx]
                    self.assertEqual(row["Rarity"], rarity)
                    self.assertLess(idx, 3_000_000)
                    self.assertIn(row["Category"], ("Weapon", "Armor"))
                    self.assertNotIn("Dummy", row["Prefab"])
                    self.assertNotIn("Rifthound", row["Prefab"])
                    self.assertNotIn("Falsegod", row["Prefab"])
                for roll in (start, start + expected - 1):
                    sn = self.db.add_item("guest-A", key, 1)["inven_sn"]
                    with patch("WorldUtilities.item_handler._RNG.randrange", return_value=roll):
                        result = self.send(self.c, 80239, inven_sn=sn, item_index=key)
                    self.assertEqual(result["remain_item"]["item_count"], 0)
                    prize = result["get_item"]
                    self.assertIn(prize["item_index"], pool)
                    self.assertEqual(self.inventory(self.c)[prize["inven_sn"]]["item_index"], prize["item_index"])
                start += expected
            self.assertEqual(start, 1000)

    def test_new_scrolls_grant_requested_xp(self):
        initial = self.profile(self.c)["character_exp"]
        for i, xp in enumerate((110000, 150000, 190000), 36):
            idx = br.BASE + i
            sn = self.db.add_item("guest-A", idx)["inven_sn"]
            data = dict(inven_sn=sn, item_index=idx, item_type=313, item_count=1)
            receipt = self.send(self.c, 80255, use_item=[data])
            initial += xp
            self.assertEqual(receipt["remain_exp"], initial)
            self.assertNotIn(sn, self.inventory(self.c))

    @unittest.skipUnless(find_spec("UnityPy"), "Requires UnityPy")
    def test_android_package_and_item_match_server(self):
        import UnityPy
        root = ROOT / "patch/Android/251"
        revision = (root / "0/bundle_version.txt").read_text().strip()
        def records(name, key):
            env = UnityPy.load(str(root / revision / name))
            return next(o for o in env.objects if o.type.name == "MonoBehaviour" and
                        o.peek_name() == "SystemData_" + key).read_typetree()["data"]
        packages = records("package.10birds", "Package")
        grants = {row["Index"]: (row["ItemIndex"], row["RewardAmount"]) for row in packages
                  if 145005 <= row["Index"] <= 147050 and row["RewardType"] == 4}
        self.assertEqual(grants, {})
        ids = set(br.appraisals(self.items)) | set(br.SCROLLS)
        self.assertEqual(len(ids), 16)
        labels = {row["Keyword"]: row for row in records("localize.en", "Localize_EN")}
        items = {r["Index"]: r for r in records("defaultdata.10birds", "Item") if r["Index"] in ids}
        self.assertEqual(set(items), ids)
        for key, row in items.items():
            self.assertEqual(row["Type"], 313 if key in br.SCROLLS else 312)
            self.assertEqual(row["UpgradeExp"], br.SCROLLS.get(key, 0))
            self.assertEqual(row["Lookup"]["Index"], key)
            self.assertEqual(labels[row["Localize"]]["Name"], self.items[key]["Name"])
