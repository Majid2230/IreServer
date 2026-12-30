"""Check all box definitions against the local 251 catalog and encrypted routes."""
import csv
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


def rows(name):
    with (ROOT / f"DB_Data/SystemData_{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class BoxAppraisal(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from WorldUtilities.item_handler import ITEM_CSV
        from WorldUtilities.item_handler_boxes import pools
        cls.boxes, cls.products = pools(ITEM_CSV)
        cls.items = {int(r["Index"]): r for r in rows("Item")}

    def candidates(self, key):
        return [self.items[i] for weight, pool in self.boxes[key] for i in pool]

    def test_all_item_and_forge_boxes_have_resolvable_rewards(self):
        from WorldUtilities.item_handler import roll_box_drop, roll_shop_box_drop
        names = {r["Keyword"] for r in rows("Localize_EN") if r["Name"]}
        self.assertEqual(set(self.boxes), {i for i, r in self.items.items() if r["Type"] == "Box"})
        from expansion import gear, salvage
        self.assertEqual(set(self.boxes) & set(salvage.RELICS), set(salvage.RELICS))
        from expansion.field_parcel import CHESTS
        self.assertTrue(set(CHESTS) <= self.boxes.keys())
        guild_boxes = {163226, 163326}
        self.assertTrue(guild_boxes <= self.boxes.keys())
        self.assertEqual(sum(i < gear.BASE for i in self.boxes
                             if i not in salvage.RELICS and i not in CHESTS and i not in guild_boxes), 172)
        if any(gear.BASE <= i < gear.LIMIT for i in self.items):
            self.assertEqual({i for i in self.boxes if gear.BASE <= i < gear.LIMIT},
                             set(gear.APPRAISALS))
        self.assertEqual(roll_box_drop(9999999), ([], {}))
        for key, weighted in {**self.boxes, **self.products}.items():
            self.assertEqual(sum(weight for weight, _ in weighted), 1000)
            for weight, pool in weighted:
                self.assertTrue(pool and weight > 0)
                for idx in pool:
                    row = self.items[idx]
                    self.assertIn(row["Localize"], names, (key, idx))
                    self.assertTrue(row["IconName"], (key, idx))
                    if key==idx:
                        self.assertIn((key,weight,pool),((97765,50,(97765,)),(97766,200,(97766,))))
                        self.assertEqual(salvage.prize(key,pool,[],None),(key,2))
                    if "Dummy" in row["Prefab"]:
                        self.assertIn(key, range(164200, 164226, 5))  # explicitly broken recipe gear
        forge = [r for r in rows("PremiumShop") if r["RewardType"] == "Box"]
        self.assertEqual(len(forge), 37)
        for row in forge:
            key, count = int(row["Index"]), int(row["BoxDropCount"])
            drops, currency = roll_shop_box_drop(key, int(row["BoxDropIndex"]), count)
            self.assertEqual(len(drops), count)
            self.assertFalse(currency)
            self.assertTrue(all(i in self.items and n > 0 for i, n in drops))

    def test_package_boxes_obey_item_types_grades_and_sets(self):
        for key, kind in enumerate(("Gauntlet", "Blade", "Lance", "Dual"), 163030):
            self.assertEqual([weight for weight, _ in self.boxes[key]], [900, 100])
            for (_, pool), rarity in zip(self.boxes[key], ("Normal", "OtherWorldly")):
                grade = "26" if rarity == "Normal" else "30"
                self.assertTrue(all(self.items[i]["Type"] == kind and self.items[i]["Grade"] == grade and
                                    self.items[i]["Rarity"] == rarity for i in pool))
        for key, category, grade in ((163070, "Weapon", 21), (163088, "Weapon", 21),
                                     (163170, "Armor", 21), (163210, "Accessory", 15),
                                     (163215, "Accessory", 20), (163310, "Shard", 15), (163315, "Shard", 20)):
            self.assertEqual({(r["Category"], int(r["Grade"])) for r in self.candidates(key)}, {(category, grade)})
        self.assertEqual({r["Group"] for r in self.candidates(163088)},
                         {"MorganHammer", "PhysicalTachi", "PhysicalOneHand"})
        self.assertTrue(any(r["Group"].startswith("Rifthound") for r in self.candidates(163070)))
        for base, element in ((164100, "Fire"), (164110, "Wind"), (164120, "Electronic"), (164130, "Darkness")):
            for n, grade in enumerate(("11", "16")):
                self.assertTrue(all(r["Category"] == "Weapon" and r["Group"].startswith(element)
                                    and r["Grade"] == grade for r in self.candidates(base + n)))
        for key, category in ((164010, "Weapon"), (164020, "Armor")):
            self.assertEqual({r["Category"] for r in self.candidates(key)}, {category})
            self.assertEqual({r["Grade"] for r in self.candidates(key)}, {"6", "11", "16", "21"})
        self.assertEqual([weight for weight, _ in self.boxes[164034]], [970, 30])
        self.assertTrue(all(r["Grade"] in ("26", "30") and r["Category"] in ("Weapon", "Armor")
                            for r in self.candidates(164034)))
        self.assertTrue(all(r["Grade"] == "21" for r in self.candidates(98865)))
        for key, types in enumerate(({"Blade", "Head", "Gloves"}, {"Lance", "Lower", "Boots"},
                                     {"Gauntlet", "Dual", "Upper"}), 160020):
            self.assertEqual({r["Type"] for r in self.candidates(key)}, types)
            self.assertTrue(all(r["Group"].startswith("FalseGod") for r in self.candidates(key)))

    def test_classic_equipment_starts_at_first_available_grade_in_rank(self):
        # An ordinary prize should never have an earlier step that preserves
        # both rank and rarity. Some Otherworldly variants have only one step.
        from expansion import gear
        skipped = set()
        for row in self.items.values():
            if row["Category"] not in ("Weapon", "Armor") or "Dummy" in row["Prefab"]:
                continue
            idx = int(row["UpgradeIndex"] or 0)
            target = self.items.get(idx)
            if target and int(row["Grade"]) % 5 and row["Rarity"] == target["Rarity"]:
                if all(row[k] == target[k] for k in ("Type", "Group", "Localize")):
                    skipped.add(idx)
        for key, tiers in {**self.boxes, **self.products}.items():
            if key in (163076, 163176):
                from expansion.field_parcel import CHESTS
                self.assertEqual(tiers, [(1000, CHESTS[key])])
                self.assertTrue(all(self.items[i]["Grade"] == "30" for i in CHESTS[key]))
                continue
            if key >= gear.BASE or key in range(164200, 164226, 5):
                continue
            for _, pool in tiers:
                for idx in pool:
                    self.assertNotIn(self.items[idx]["Group"], ("MemoryOfTheDainn", "MemoryOfTheUdaeus"))
                    self.assertNotIn(idx, skipped, (key, idx))
        self.assertIn(35010, self.boxes[163010][0][1])
        self.assertNotIn(35014, self.boxes[163010][0][1])
        self.assertIn(35030, self.boxes[163031][1][1])

    def test_rank_starts_preserve_bonus_pools_and_slots(self):
        from WorldUtilities.item_handler import _item_master, _skill_pool_for_info
        from expansion import gear
        starts = {i for key, tiers in {**self.boxes, **self.products}.items() if key < gear.BASE
                  for _, pool in tiers for i in pool if self.items[i]["Category"] in ("Weapon", "Armor")
                  and int(self.items[i]["Grade"]) % 5}
        for idx in starts:
            end = idx
            for _ in range(4):
                if int(self.items[end]["Grade"]) % 5 == 0:
                    break
                end = int(self.items[end]["UpgradeIndex"])
            self.assertEqual(int(self.items[end]["Grade"]) % 5, 0)
            for field in ("Rarity", "MaxSkillCount", "MinSkillCount", "MaxShardSlot",
                          "MinShardSlot", "LimitShardSlot"):
                self.assertEqual(self.items[idx][field], self.items[end][field], (idx, end, field))
            self.assertEqual(_skill_pool_for_info(_item_master(idx)), _skill_pool_for_info(_item_master(end)))

    def test_mixed_and_promised_prize_odds(self):
        for key in (*range(160020, 160023), *range(160050, 160059)):
            tiers = self.boxes[key]
            self.assertEqual([w for w, _ in tiers], [960, 30, 10])
            for (_, pool), quality in zip(tiers, ("OtherWorldly", "Hero", "Legendary")):
                self.assertEqual({self.items[i]["Rarity"] for i in pool}, {quality})
                self.assertTrue(all(self.items[i]["Group"].startswith("FalseGod") for i in pool))
        for key in (160100, 160101):
            tiers = self.boxes[key]
            self.assertEqual([w for w, _ in tiers], [900, 100])
            self.assertTrue(all(self.items[i]["Category"] not in ("Armor", "Weapon") for i in tiers[0][1]))
            self.assertTrue(all(int(self.items[i]["Grade"]) >= 26 for i in tiers[1][1]))
        for key, weights in ((126300, [970, 30]), (126320, [970, 30]), (126340, [870, 30, 100]),
                             (126390, [995, 5]), (126391, [970, 30]), (126392, [940, 50, 10]),
                             (126393, [870, 100, 30])):
            self.assertEqual([w for w, _ in self.products[key]], weights)
        common, special = self.products[126300]
        self.assertFalse(set(common[1]).intersection(special[1]))
        self.assertTrue(all(11 <= int(self.items[i]["Grade"]) <= 20 for i in special[1]))

    def test_new_appraisal_preserves_owned_max_equipment(self):
        c = self.create()
        old = self.db.add_item("guest-A", 35014)["inven_sn"]
        sn = self.db.add_item("guest-A", 163010)["inven_sn"]
        before = self.inventory(c)[old]
        with patch("WorldUtilities.item_handler._RNG.choice", side_effect=lambda pool: pool[0]):
            item = self.send(c, 80239, inven_sn=sn, item_index=163010)["get_item"]
        after = self.inventory(c)
        self.assertEqual(before, after[old])
        self.assertEqual(self.items[item["item_index"]]["Grade"], "11")
        self.assertEqual(item["items_skill"], after[item["inven_sn"]]["items_skill"])

    def test_fixed_weapon_choice_is_bound_to_owned_box_and_odds(self):
        c = self.create()
        sn = self.db.add_item("guest-A", 163031, 2)["inven_sn"]
        self.assert_rejected(c, 80239, 306, inven_sn=sn, item_index=163033)
        for draw, rarity in ((899, "Normal"), (900, "OtherWorldly")):
            with patch("WorldUtilities.item_handler._RNG.randrange", return_value=draw):
                result = self.send(c, 80239, inven_sn=sn, item_index=163031)
            item = result["get_item"]
            row = self.items[item["item_index"]]
            self.assertEqual((row["Type"], row["Grade"], row["Rarity"]), ("Blade", "26" if rarity == "Normal" else "30", rarity))
            self.assertEqual(self.inventory(c)[item["inven_sn"]]["items_skill"], item["items_skill"])
        self.assert_rejected(c, 80239, 306, inven_sn=sn, item_index=163031)

    def test_forge_quantity_and_grade_come_from_product_description(self):
        c = self.create()
        self.db.set_currency("guest-A", gem=100000)
        self.assert_rejected(c, 80803, 9995, index=126302)
        for key, index, lo, hi in ((126303, 97400, 3, 15),):
            item, = self.send(c, 80803, index=key)["reward_items"]
            self.assertEqual(item["item_index"], index)
            self.assertTrue(lo <= item["get_item_count"] <= hi)
        for key, kind in ((126360, "WeaponUpgrade"), (126365, "ArmorUpgrade")):
            items = self.send(c, 80803, index=key)["reward_items"]
            self.assertEqual(sum(i["get_item_count"] for i in items), 15)
            for item in items:
                row = self.items[item["item_index"]]
                self.assertEqual(row["Type"], kind)
                self.assertIn(row["Grade"], ("20", "25", "30"))

    def test_each_portable_box_appraises_over_the_encrypted_route(self):
        c = self.create()
        with self.db.packet():
            self.db.get_player("guest-A").update(inven_index=1050, exp_depths={"5": 1, "6": 1})
        for index in self.boxes:
            with self.subTest(box=index):
                sn = self.db.add_item("guest-A", index)["inven_sn"]
                opened = self.send(c, 80239, inven_sn=sn, item_index=index)
                self.assertEqual(opened["remain_item"]["item_count"], 0)
                prize = opened["get_item"]
                candidates={int(r["Index"]) for r in self.candidates(index)}
                if index in (97765,97766) and prize["item_index"]==index:
                    self.assertEqual(prize["get_item_count"],2)
                    self.assertIn(index,candidates)
                else:
                    self.assertEqual(prize["get_item_count"],1)
                    if index in (97764,97765,97766):
                        offsets=(10,) if index==97766 else (0,5,10)
                        candidates={root+offset for root in candidates if root!=index for offset in offsets}
                    self.assertIn(prize["item_index"],candidates)

    def test_grade_s_forge_persists_maximum_built_in_slots(self):
        c = self.create()
        self.db.set_currency("guest-A", gem=1000)
        def highest_grade(pool):
            return next(i for i in pool if self.items[i]["Grade"] == "26")
        with patch("WorldUtilities.item_handler._RNG.choice", side_effect=highest_grade):
            result = self.send(c, 80803, index=126330)
        item, = result["reward_items"]
        definition = self.items[item["item_index"]]
        self.assertEqual(definition["Grade"], "26")
        self.assertEqual(len(item["items_socket"]), int(definition["MaxShardSlot"]))
        self.assertTrue(all(s["isfree"] for s in item["items_socket"]))
        self.assertEqual(self.inventory(c)[item["inven_sn"]]["items_socket"], item["items_socket"])
