"""Base catalog composition and encrypted inventory debits on a disposable save."""
import csv
import json

from replay import ROOT
from test_server import EncryptedBMNet


class NativeComposition(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        root = ROOT / "DB_Data"
        with (root / "SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as stream:
            cls.items = {int(r["Index"]): r for r in csv.DictReader(stream)}
        cls.recipes = {r["Index"]: r for r in json.loads((root / "SystemData_Recipe.json").read_bytes())}

    def check_recipe(self, source, result, *materials):
        item = self.items[source]
        recipe = self.recipes[int(item["ComposeIndex"])]
        self.assertEqual(recipe["ResultIndex"], result, source)
        self.assertEqual(recipe["Materials"], [dict(Index=i, Value=n) for i, n in materials], source)
        # ComposeConfirm in the original Camp scene has four slots in total.
        self.assertLessEqual(int(item["Compose"]) + len(materials), 4, source)

    def test_normal_weapon_and_armor_by_rank_including_otherworldly(self):
        for root in (35000, 55000):  # Mortal Sword and Ranger's Helm
            self.check_recipe(root + 4, root + 5)
            self.check_recipe(root + 9, root + 10, (97200, 1), (98760, 1))
            self.check_recipe(root + 14, root + 15, (97201, 2), (98761, 1))
            self.check_recipe(root + 19, root + 20, (97202, 3), (98762, 1))
            self.check_recipe(root + 24, root + 25, (97203, 2), (98763, 1))
            self.check_recipe(root + 29, root + 30, (97203, 2), (98763, 1))
            self.assertEqual(self.items[root + 30]["Rarity"], "OtherWorldly")

    def test_each_native_rift_uses_its_own_part(self):
        self.check_recipe(37154, 37155)
        self.check_recipe(37159, 37160, (97300, 1), (98760, 1))  # Rifthound
        self.check_recipe(42264, 42265, (97303, 3), (98761, 1))  # Soldier
        self.check_recipe(56128, 56132, (97306, 6), (98762, 1))  # Faint
        self.check_recipe(39034, 39036, (97309, 9), (98763, 1))  # Lyrius
        self.check_recipe(36619, 36620, (97312, 6), (98762, 1))  # Dust
        self.check_recipe(44012, 44015, (97315, 4), (98761, 2))  # Aker
        self.check_recipe(50269, 50270, (97318, 8), (98762, 2))  # Vidar
        self.check_recipe(34019, 34020, (97321, 8), (98762, 2))  # Destroyer
        self.check_recipe(57019, 57020, (97324, 6), (98762, 1))  # Advocate's Shadow
        self.check_recipe(47519, 47520, (97327, 6), (98762, 1))  # Munin's Shadow
        self.check_recipe(755269, 755270, (97330, 6), (98762, 1))  # Rector's Shadow

    def test_blank_group_legendary_items_keep_their_family(self):
        for source, part in ((937169, 97300), (956107, 97306), (950019, 97350)):
            self.assertEqual(self.items[source]["Group"], "")
            self.assertEqual(self.items[source]["Rarity"], "Legendary")
            self.check_recipe(source, source + 1, (part, 9), (98762, 3))

    def test_dungeon_equipment_is_distinct_from_shadow_equipment(self):
        self.check_recipe(50029, 50030, (97350, 2), (97203, 2), (98763, 1))
        for source, part in ((56519, 97351), (51019, 97352), (56669, 97352),
                             (755019, 97353), (56919, 97353)):
            self.check_recipe(source, source + 1, (part, 3), (98762, 1))

    def test_mot_recipes_follow_the_three_fragment_reward_pools(self):
        for part, sources in (
            (97370, (37419, 56819, 71819)),  # Sword, crown, gloves
            (97371, (42419, 66819, 76819)),  # Lance, cuisses, boots
            (97372, (32419, 47419, 61819)),  # Gauntlet, dual, cuirass
        ):
            for source in sources:
                self.check_recipe(source, source + 1, (part, 6), (98762, 1))

    def test_s_equipment_uses_exactly_two_refined_amber_from_a_larger_stack(self):
        client = self.create()
        self.db.set_currency("guest-A", gold=10000000)
        stack = self.db.add_item("guest-A", 97203, 40)
        for k, idx in enumerate((35024, 55024, 80008, 85008, 90008, 25101), 1):
            with self.subTest(item=idx):
                row = self.items[idx]
                main = self.db.add_item("guest-A", idx)
                subs = [self.db.add_item("guest-A", idx) for _ in range(int(row["Compose"]) - 1)]
                args = dict(compose_main=main, compose_sub=subs)
                wound = [self.db.add_item("guest-A", 98763)] if row["Category"] != "Accessory" else []
                for cost in (1, 3, 9):
                    self.assert_rejected(client, 82325, 839, **args,
                                         compose_material=[dict(stack, item_count=cost)] + wound)
                result = self.send(client, 82325, **args, compose_material=[dict(stack, item_count=2)] + wound)
                self.assertEqual(result["compose_result"]["item_index"],
                                 self.recipes[int(row["ComposeIndex"])]["ResultIndex"])
                self.db._load()
                bag = self.inventory(client)
                self.assertEqual(bag[stack["inven_sn"]]["item_count"], 40 - 2*k)
                for slot in subs + wound:
                    self.assertNotIn(slot["inven_sn"], bag)

    def test_rift_composition_rejects_stale_or_mismatched_materials_atomically(self):
        client = self.create()
        self.db.set_currency("guest-A", gold=100_000)
        main = self.db.add_item("guest-A", 37159)
        spare = self.db.add_item("guest-A", 35009)
        request = dict(compose_main=main, compose_sub=[spare])
        stock = {i: self.db.add_item("guest-A", i, 2) for i in (97200, 97300, 97303, 98760, 98761)}
        before = {i: slot["item_count"] for i, slot in stock.items()}
        slots = {i: dict(slot, item_count=1) for i, slot in stock.items()}
        for wrong in ([dict(slots[97200], item_count=2)], [slots[97300]],
                      [slots[97303], slots[98760]], [slots[97300], slots[98761]]):
            self.assert_rejected(client, 82325, 839, **request, compose_material=wrong)
        response = self.send(client, 82325, **request, compose_material=[slots[97300], slots[98760]])
        self.assertEqual(response["compose_result"]["inven_sn"], main["inven_sn"])
        self.db._load()
        bag = self.inventory(client)
        self.assertEqual(bag[main["inven_sn"]]["item_index"], 37160)
        self.assertNotIn(spare["inven_sn"], bag)
        for i, slot in slots.items():
            debit = 1 if i in (97300, 98760) else 0
            self.assertEqual(bag[slot["inven_sn"]]["item_count"], before[i] - debit)
