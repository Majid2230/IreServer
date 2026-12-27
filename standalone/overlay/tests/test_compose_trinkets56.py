"""Accessory and socket shard promotions in Android and encrypted solo requests."""
from collections import Counter
from importlib.util import find_spec
import json
import os
import unittest
from unittest.mock import patch

from replay import ROOT
from test_exp_plus import catalog, unity_rows
from test_server import EncryptedBMNet


# Source grade -> total pieces including the target, Amber index, Amber units.
# ComposeConfirm in the original camp scene has four material controls.
PROMOTION = {
    5:  (4, None, 0),
    10: (4, None, 0),
    15: (3, 97201, 2),
    20: (3, 97202, 3),
    25: (3, 97203, 2),
    30: (2, 97203, 2),
}


SHARD_PROMOTION = {**PROMOTION, 15: (3, 97201, 3), 20: (3, 97202, 6), 25: (3, 97203, 9)}


class TrinketCatalog(unittest.TestCase):
    def test_every_source_fits_four_slots_and_keeps_its_family(self):
        items = catalog()
        recipes = {r["Index"]: r for r in json.loads(
            (ROOT / "DB_Data/SystemData_Recipe.json").read_bytes())}
        seen = Counter()
        for index, row in items.items():
            if row["Category"] not in ("Accessory", "Shard") or not int(row["ComposeIndex"]):
                continue
            recipe = recipes[int(row["ComposeIndex"])]
            output = items[recipe["ResultIndex"]]
            grade = int(row["Grade"])
            seen[row["Category"], row["Rarity"]] += 1
            if row["Rarity"] == "OtherWorldly":
                self.assertEqual((row["Category"], grade, recipe["Price"]), ("Shard", 30, 30000))
                pieces, materials, rarity = 1, [dict(Index=index, Value=2)], "Hero"
            else:
                costs = SHARD_PROMOTION if row["Category"] == "Shard" else PROMOTION
                pieces, amber, units = costs[grade]
                materials = [dict(Index=amber, Value=units)] if amber else []
                rarity = "OtherWorldly" if grade == 30 else "Normal"
                self.assertEqual(output["Name"], row["Name"], index)
            self.assertEqual(int(row["Compose"]), pieces, index)
            self.assertEqual(recipe["Materials"], materials, index)
            self.assertLessEqual(pieces + len(recipe["Materials"]), 4, index)
            self.assertEqual((output["Rarity"], int(output["Grade"]), recipe["ResultCount"]),
                             (rarity, min(30, grade + 5), 1), index)
            for key in ("Category", "Type", "Group"):
                self.assertEqual(output[key], row[key], index)
        self.assertEqual(seen, {("Accessory", "Normal"): 849, ("Shard", "Normal"): 429,
                                ("Shard", "OtherWorldly"): 39})

    @unittest.skipUnless(find_spec("UnityPy"), "Requires UnityPy to inspect the client bundle")
    def test_client_recipes_match_server(self):
        items = catalog()
        server = {r["Index"]: r for r in json.loads(
            (ROOT / "DB_Data/SystemData_Recipe.json").read_bytes())}
        client = {r["Index"]: r for r in unity_rows("inventorydata.10birds", "Recipe")}
        for index, item in items.items():
            key = int(item["ComposeIndex"])
            if key and item["Category"] in ("Accessory", "Shard"):
                self.assertEqual(client[key], server[key], index)


class TrinketPromotions(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        catalog()  # Only exercise a baked expansion.
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.client = self.create()
        self.db.set_currency("guest-A", gold=2_000_000)

    def grant(self, index, count=1):
        return self.db.add_item("guest-A", index, count)

    def test_jewelry_and_capes_keep_the_target_serial(self):
        for path in ((80000, 80002, 80004, 80006, 80008, 80020, 80021),
                     (85000, 85002, 85004, 85006, 85008, 85020, 85021),
                     (90000, 90002, 90004, 90006, 90008, 90020, 90021),
                     (25001, 25101, 25201, 25301)):
            main = self.grant(path[0])
            serial = main["inven_sn"]
            first_grade = 20 if path[0] == 25001 else 5
            for grade, expected in zip(range(first_grade, 31, 5), path[1:], strict=True):
                pieces, amber, units = PROMOTION[grade]
                subs = [self.grant(main["item_index"]) for _ in range(pieces - 1)]
                mats = [self.grant(amber, units)] if amber else []
                result = self.send(self.client, 82325, compose_main=main, compose_sub=subs,
                                   compose_material=mats)
                main = result["compose_result"]
                self.assertEqual((main["inven_sn"], main["item_index"]), (serial, expected))
                self.assertTrue(all(s["item_count"] == 0 for s in
                                    result["compose_sub"] + result["compose_material"]))
            self.assertEqual(self.inventory(self.client)[serial]["item_index"], path[-1])

    def test_offensive_defensive_and_assisted_shards_from_one_stack(self):
        for start, heroic in ((99000, 3150104), (99300, 3150105), (99600, 3150100)):
            main = self.grant(start)
            for grade, offset in zip(SHARD_PROMOTION, (2, 4, 6, 8, 10, 11), strict=True):
                pieces, amber, units = SHARD_PROMOTION[grade]
                stack = self.grant(main["item_index"], pieces - 1)
                self.assertEqual(stack["inven_sn"], main["inven_sn"])
                result = self.send(self.client, 82325, compose_main=main,
                                   compose_sub=[dict(stack, item_count=pieces - 1)],
                                   compose_material=[self.grant(amber, units)] if amber else [])
                main = result["compose_result"]
                self.assertEqual((main["item_index"], main["item_count"]), (start + offset, 1))
                self.assertEqual(result["compose_main"]["item_count"], 0)
            stack = self.grant(main["item_index"], 2)
            result = self.send(self.client, 82325, compose_main=main,
                               compose_material=[dict(stack, item_count=2)])
            self.assertEqual(result["compose_result"]["item_index"], heroic)
            self.assertEqual(result["remain_gold"], self.db.get_currency("guest-A")["gold"])

    def test_reject_wrong_amber_and_mixed_capes_without_spending(self):
        cape, tail, ring = self.grant(25001), self.grant(25001), self.grant(80006)
        self.assert_rejected(self.client, 82325, 836, compose_main=cape,
                             compose_sub=[tail, ring], compose_material=[self.grant(97202)])
        shard = self.grant(99010, 2)
        request = dict(compose_main=dict(shard, item_count=1), compose_sub=[dict(shard, item_count=1)])
        lesser, refined = self.grant(97200, 2), self.grant(97203, 2)
        for materials in ([], [lesser], [dict(refined, item_count=1)]):
            self.assert_rejected(self.client, 82325, 839, compose_material=materials, **request)
        result = self.send(self.client, 82325, compose_material=[refined], **request)
        self.assertEqual(result["compose_result"]["item_index"], 99011)
        self.db._load()
        inventory = self.inventory(self.client)
        self.assertNotIn(refined["inven_sn"], inventory)
        self.assertNotIn(shard["inven_sn"], inventory)
        self.assertEqual(inventory[lesser["inven_sn"]]["item_count"], 2)
