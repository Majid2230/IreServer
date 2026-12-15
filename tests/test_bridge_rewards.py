"""Bridge rewards and single-slot Despair exchange on isolated characters."""
import csv
import os
import unittest
from copy import deepcopy
from importlib.util import find_spec
from unittest.mock import patch

from expansion import bridge_rewards as br, returns, rifts
from replay import ROOT
from test_server import EncryptedBMNet


class DespairPassives(unittest.TestCase):
    def test_empty_legacy_save_read_and_refusals_are_side_effect_free(self):
        player = {}
        self.assertEqual(br.status(player), (0, 0, 0))
        self.assertIn("first", br.exchange(player, 0))
        self.assertEqual(player, {})
        player["despair"] = dict(league=5, floor=50, fragments=99, points=12)
        for action in range(9):
            self.assertIn("more", br.exchange(player, action))
        for action in range(10, 18):
            self.assertIn("Unlock", br.exchange(player, action))
        for action in (True, 18, -1, "2", None, 1.5):
            with self.assertRaises(ValueError):
                br.exchange(player, action)
        self.assertEqual(br.status(player), (99, 0, 0))
        player["despair"]["equipped"] = 4
        self.assertEqual(br.status(player)[2], 0)

    def test_one_active_unique_random_and_replayed_exchange(self):
        p = dict(despair=dict(league=6, floor=40, fragments=1_000))
        self.assertIn("Second Wind", br.exchange(p, 6, 1000))
        self.assertEqual(br.status(p), (800, 32, 6))
        self.assertIn("Already", br.exchange(p, 6, 800))
        self.assertIn("unlocked", br.exchange(p, 0, 800))
        first = deepcopy(p)
        self.assertIn("changed", br.exchange(p, 0, 800))
        self.assertEqual(p, first)
        for _ in range(6):
            previous = br.status(p)
            self.assertIn("unlocked", br.exchange(p, 0, previous[0]))
            self.assertEqual(bin(br.status(p)[1] ^ previous[1]).count("1"), 1)
        self.assertEqual(br.status(p), (100, 255, 6))
        self.assertIn("All eight", br.exchange(p, 0, 100))
        for selected in range(1, 9):
            self.assertIn(br.PASSIVES[selected-1], br.exchange(p, 9 + selected))
            self.assertEqual(br.status(p), (100, 255, selected))
        self.assertIn("cleared", br.exchange(p, 9))
        self.assertEqual(br.status(p), (100, 255, 0))

    def test_cannot_change_during_fight_or_on_a_suspended_ticket(self):
        player = dict(despair=dict(fragments=400, passives=3, equipped=2))
        for busy in ({"battle": {"index": 1}}, {"quests": {"active": [20001, 1]}},
                     {"despair": dict(player["despair"], active=[270038, 6])}):
            p = dict(player, **busy)
            for action in (0, 3, 9, 10):
                self.assertIn("battle", br.exchange(p, action))
            self.assertEqual(br.status(p), (400, 3, 2))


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

    def test_all_milestones_and_box_sources(self):
        expected = (
            ((1, 1), (2, 1), (3, 1), (97400, 2), (97202, 1), (14, 1), (14, 2), (36, 1), (25, 1), (26, 1)),
            ((1, 2), (5, 1), (3, 2), (97400, 3), (97202, 2), (15, 1), (15, 2), (37, 1), (26, 1), (27, 1)),
            ((4, 1), (5, 2), (6, 1), (97400, 5), (97202, 3), (16, 1), (16, 2), (38, 1), (27, 1), (28, 1)),
        )
        packages = [r for r in catalog("Package") if 145005 <= int(r["Index"]) <= 147050]
        self.assertEqual(len(packages), 30)
        matches = {}
        for r in packages:
            self.assertEqual((r["RewardType"], r["LevelUp"]), ("Item", "0"))
            matches[int(r["Index"])] = int(r["ItemIndex"]), int(r["RewardAmount"])
        for league, row in enumerate(expected, 6):
            for i, (item, amount) in enumerate(row, 1):
                idx = br.BASE + item if item < 100 else item
                self.assertEqual(matches[139000 + 1000 * league + 5 * i], (idx, amount))
                self.assertIn(idx, self.items)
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
        self.assertEqual(grants, {139000 + 1000*l + f: reward for (l, f), reward in br.MILESTONES.items()})
        ids = {item for item, _ in grants.values() if item >= br.BASE}
        self.assertEqual(len(ids), 16)
        labels = {row["Keyword"]: row for row in records("localize.en", "Localize_EN")}
        items = {r["Index"]: r for r in records("defaultdata.10birds", "Item") if r["Index"] in ids}
        self.assertEqual(set(items), ids)
        for key, row in items.items():
            self.assertEqual(row["Type"], 313 if key in br.SCROLLS else 312)
            self.assertEqual(row["UpgradeExp"], br.SCROLLS.get(key, 0))
            self.assertEqual(row["Lookup"]["Index"], key)
            self.assertEqual(labels[row["Localize"]]["Name"], self.items[key]["Name"])
