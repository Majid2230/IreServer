"""Encrypted inventory requests and enum-only reservations in BMNet 2.5.1."""
from test_server import EncryptedBMNet


class AdvancedInventory(EncryptedBMNet):
    def test_recipe_unlocks_persist_per_character(self):
        a = self.create()
        b = self.create("guest-B", "Wren")
        self.assertEqual(self.schemas["Req_RecipeUnlockedList"], {})
        self.assertEqual(self.schemas["Res_RecipeUnlockedList"], {"recipe_indexes": "List<int>"})
        self.assertEqual(self.send(a, 80227)["recipe_indexes"], [])
        self.assert_rejected(a, 80229, 309, index=545004)
        self.db.set_currency("guest-A", gem=17)
        for item, recipe in ((45004, 545004), (35004, 535004)):
            self.db.add_item("guest-A", item)
            result = self.send(a, 80229, index=recipe)
            # All current local recipes have UnlockPrice=0.
            self.assertEqual((result["index"], result["remain_gem"]), (recipe, 17))
            self.assert_rejected(a, 80229, 321, index=recipe)
        self.db._load()
        a, _ = self.login("guest-A")
        self.assertEqual(self.send(a, 80227)["recipe_indexes"], [545004, 535004])
        self.assertEqual(self.send(b, 80227)["recipe_indexes"], [])

    def test_recipe_list_is_typed_and_read_only_for_legacy_saves(self):
        c = self.create()
        self.db.add_item("guest-A", 45004)
        player = self.db.get_player("guest-A")
        for saved, expected in (
            (None, []),
            ({"index": 545004}, []),
            (["545004", "545004", 535004, True, None, 3.5, 2**40, {}, "bad"], [545004, 535004]),
        ):
            with self.subTest(saved=saved):
                player["recipes"] = saved
                self.db._save()
                before = self.save.read_bytes()
                self.assertEqual(self.send(c, 80227)["recipe_indexes"], expected)
                self.assertEqual(player["recipes"], saved)
                self.assertEqual(self.save.read_bytes(), before)
        self.assert_rejected(c, 80229, 321, index=545004)

    def assert_enum_only(self, pid, suffix):
        for number, prefix in ((pid, "Req_"), (pid + 1, "Res_")):
            self.assertEqual(self.names[number], prefix + suffix)
            self.assertNotIn(self.names[number], self.schemas)

    def test_inventory_reg_list_is_reserved_and_never_rewrites_old_data(self):
        self.assert_enum_only(80233, "InventoryRegList")
        c = self.create()
        inventory = self.inventory(c)
        self.db.get_player("guest-A")["inventory_reg_list"] = {"legacy": True}
        self.db._save()
        self.assert_rejected(c, 80233, 9999)
        self.assertEqual(self.inventory(c), inventory)

    def test_gem_transcendence_is_reserved_and_does_not_spend_items(self):
        self.assert_enum_only(80251, "ItemTranscendenceGem")
        c = self.create()
        self.db.set_currency("guest-A", gold=35800, gem=1000)
        target, material = [self.db.add_item("guest-A", 45015)["inven_sn"] for _ in range(2)]
        inventory = self.inventory(c)
        source = inventory[material]
        # Util.ToItemData_Tr constructs the material for the working gold route.
        payment = {k: source[k] for k in ("inven_sn", "item_index", "item_count", "item_type")}
        payment["item_TranscendenceExp"] = source["transcendence_exp"]
        fields = dict(item_main=inventory[target], item_material=[payment])
        self.assert_rejected(c, 80251, 9999)
        self.assert_rejected(c, 80251, 9999, **fields)
        result = self.send(c, 80249, **fields)
        self.assertEqual(result["item_result"]["transcendence_level"], 2)
        self.assertEqual(result["item_result"]["transcendence_exp"], 2560)
        self.assertEqual(result["remain_gold"], 0)
        self.assertEqual(self.db.get_player("guest-A")["currency"]["gem"], 1000)
