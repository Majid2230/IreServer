"""Exercise inventory transactions over the encrypted Android 2.5.1 route."""
from test_server import EncryptedBMNet


class Inventory(EncryptedBMNet):
    def grant(self, index, count=1):
        return self.db.add_item("guest-A", index, count)

    def test_fresh_weapons_and_preserve_existing_blade(self):
        for kind, expected in enumerate([30000, 35000, 40000, 45000]):
            device = f"blade-{kind}"
            c, _ = self.login(device)
            self.send(c, 80101, character_name=f"Hero{kind}", weapon_item_type=kind, device_type=2)
            self.assertEqual(self.inventory(c)[1]["item_index"], expected)
            if kind == 1:
                self.db.get_player(device)["inventory"][0]["item_index"] = 35503
                self.db._save()
                c, _ = self.login(device)
                self.assertEqual(self.inventory(c)[1]["item_index"], 35503)

    def test_inventory_prices_wire_tier_and_legacy_storage(self):
        from player_db import inventory_slot_table, inventory_tier_for_capacity
        c = self.create()
        rows = inventory_slot_table()
        self.assertEqual(len(rows), 100)
        for row in rows:
            self.assertEqual(inventory_tier_for_capacity(row["slot_count"]), row["num"])
        self.assertEqual(self.send(c, 80203)["inven_index"], 1)
        self.db.set_currency("guest-A", gold=49, gem=60)
        self.assert_rejected(c, 80231, 303, inven_index=1, buy_type=0)
        self.db.set_currency("guest-A", gold=50)
        first = self.send(c, 80231, inven_index=1, buy_type=0)
        self.assertEqual((first["remain_gold"], first["inven_index"]), (0, 2))
        self.assert_rejected(c, 80231, 325, inven_index=1, buy_type=0)
        self.assert_rejected(c, 80231, 325, inven_index=2, buy_type=2)
        second = self.send(c, 80231, inven_index=2, buy_type=1)
        self.assertEqual((second["remain_gem"], second["inven_index"]), (0, 3))
        self.assert_rejected(c, 80231, 302, inven_index=3, buy_type=1)
        player = self.db.get_player("guest-A")
        self.assertEqual(player["inven_index"], 80)
        player.pop("inventory_schema")
        player["inven_index"] = 1199
        self.db._save()
        self.assertEqual(self.send(c, 80203)["inven_index"], 100)
        self.assert_rejected(c, 80231, 324, inven_index=100, buy_type=0)
        self.assertEqual(self.db.get_player("guest-A")["inven_index"], 1199)
        self.assertEqual(self.db.get_player("guest-A")["inventory_legacy_capacity"], 1199)

    def test_preset_prices_equipped_item_serials_and_stale_requests(self):
        c = self.create()
        self.assertEqual(self.send(c, 80203)["presetslot_count"], 1)
        self.assert_rejected(c, 80259, 327, itemdata=dict(set_num=1))
        self.assert_rejected(c, 80259, 306, itemdata=dict(set_num=0, weapon=2))
        self.assert_rejected(c, 80259, 306, itemdata=dict(set_num=0, head=999))
        data = dict(set_num=0, weapon=1, head=2, boots=6)
        serial = self.send(c, 80259, itemdata=data)["set_sn"]
        self.assertEqual(self.send(c, 80259, itemdata=dict(data, set_name="Hunt"))["set_sn"], serial)
        self.assertEqual(self.send(c, 80203)["itemset_list"][0]["set_name"], "Hunt")
        self.assertEqual(self.send(c, 80241, presetslot_count=1)["remain_presetslot_count"], 2)
        self.assert_rejected(c, 80241, 327, presetslot_count=1)
        self.db.set_currency("guest-A", gold=49999)
        self.assert_rejected(c, 80241, 303, presetslot_count=2)
        self.db.set_currency("guest-A", gold=50000)
        self.assertEqual(self.send(c, 80241, presetslot_count=2)["remain_gold"], 0)

    def test_enchant_debit_removal_and_amber_limit(self):
        c = self.create()
        self.db.set_currency("guest-A", gold=249, gem=500)
        shard = self.grant(99000, 2)
        params = dict(inven_sn=1, item_index=45000, shard_slot_num=1, shard_item_index=99000)
        req = dict(params, shard_inven_sn=shard["inven_sn"])
        self.assert_rejected(c, 80223, 312, **req)
        self.assertEqual(self.send(c, 80235, inven_sn=1)["remain_gem"], 470)
        self.assert_rejected(c, 80223, 303, **req)
        self.db.set_currency("guest-A", gold=250)
        result = self.send(c, 80223, **req)
        self.assertEqual(result["remain_gold"], 0)
        self.assertEqual(result["remain_shard"]["item_count"], 1)
        self.assertEqual(result["remain_item"]["items_socket"][0]["socket_index"], 99000)
        self.assert_rejected(c, 80223, 314, **req)
        self.assert_rejected(c, 80225, 306, **dict(params, shard_item_index=99001))
        removed = self.send(c, 80225, **params)
        self.assertEqual(removed["remain_gem"], 460)
        self.assertEqual(removed["new_shard"]["item_count"], 2)
        self.assertFalse(removed["remain_item"]["items_socket"][0]["isfree"])
        self.assert_rejected(c, 80225, 315, **params)
        for gems in (400, 310):
            self.assertEqual(self.send(c, 80235, inven_sn=1)["remain_gem"], gems)
        self.assert_rejected(c, 80235, 313, inven_sn=1)
        self.assert_rejected(c, 80253, 334, inven_sn=1)
        self.grant(97203, 265)
        for remaining in (255, 225, 175, 100, 0):
            slot = self.send(c, 80253, inven_sn=1)
            self.assertEqual(slot["item_material"][0]["item_count"], remaining)
        self.assertEqual(len(self.inventory(c)[1]["items_socket"]), 8)
        self.assert_rejected(c, 80253, 313, inven_sn=1)

    def test_upgrade_uses_saved_target_exact_stones_and_real_price(self):
        c = self.create()
        stone, armor = self.grant(97000), self.grant(97100)
        self.db.set_currency("guest-A", gold=69)
        req = dict(inven_sn=1, item_index=45000, level_point=0)
        self.assert_rejected(c, 80211, 307, ugr_stone=[armor], **req)
        self.assert_rejected(c, 80211, 306, ugr_stone=[stone, stone], **req)
        self.assert_rejected(c, 80211, 306, ugr_stone=[dict(stone, item_index=97002)], **req)
        self.assert_rejected(c, 80211, 303, ugr_stone=[stone], **req)
        self.db.set_currency("guest-A", gold=70)
        result = self.send(c, 80211, ugr_stone=[stone], **req)
        self.assertEqual((result["remain_gold"], result["remain_stone"][0]["item_count"]), (0, 0))
        self.assertEqual((result["upgrade_item"]["item_index"], result["upgrade_item"]["item_exp"]), (45002, 2))
        self.assert_rejected(c, 80211, 306, ugr_stone=[stone], **req)

    def test_collection_requires_owned_groups_and_pays_each_grade_once(self):
        c = self.create()
        self.db.set_currency("guest-A", gem=10)
        req = dict(collection_type=2, collection_index=700000)
        self.assertEqual(self.send(c, 80245)["armor_data"], [])
        self.assert_rejected(c, 80247, 9999, collection_grade=2, **req)
        self.assert_rejected(c, 80247, 9995, collection_grade=1, **dict(req, collection_type=1))
        self.assertEqual(self.send(c, 80247, collection_grade=1, **req)["remain_gem"], 20)
        self.assert_rejected(c, 80247, 9999, collection_grade=1, **req)
        self.assert_rejected(c, 80247, 839, collection_grade=2, **req)
        for i in (55004, 60004, 65004, 70004, 75004):
            self.grant(i)
        self.send(c, 80247, collection_grade=2, **req)
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 80245)["armor_data"],
                         [dict(collect_index=700000, collect_type=2, collect_grade=2)])

    def test_material_purchase_disassembly_and_locks(self):
        c = self.create()
        self.db.set_currency("guest-A", gem=10)
        self.assert_rejected(c, 80201, 306, item_index=45000, buy_count=1)
        self.assert_rejected(c, 80201, 306, item_index=97200, buy_count=-1)
        self.assert_rejected(c, 80201, 302, item_index=97200, buy_count=3)
        purchase = self.send(c, 80201, item_index=97200, buy_count=2)
        self.assertEqual((purchase["remain_gem"], purchase["itembuy_data"]["item_count"]), (0, 2))
        self.assert_rejected(c, 82321, 306, items=[self.inventory(c)[1]])
        spare = self.grant(45000)
        self.send(c, 80257, inven_sn=spare["inven_sn"], islock=True)
        self.assert_rejected(c, 82321, 306, items=[spare])
        self.send(c, 80257, inven_sn=spare["inven_sn"], islock=False)
        result = self.send(c, 82321, items=[spare])
        self.assertEqual(result["items_get"][0]["item_index"], 97002)
        self.assertEqual(result["items_remove"][0]["item_count"], 0)
        self.assert_rejected(c, 82321, 306, items=[spare])

    def test_compose_exact_materials_and_same_stack_batch(self):
        c = self.create()
        self.db.set_currency("guest-A", gold=1960)
        target, other = self.grant(45004), self.grant(35004)
        amber = self.grant(97200, 20)
        self.assert_rejected(c, 80229, 309, index=123)
        self.send(c, 80229, index=545004)
        self.assert_rejected(c, 80229, 321, index=545004)
        payments = dict(compose_main=target, compose_sub=[other])
        self.assert_rejected(c, 82325, 839, compose_material=[dict(amber, item_count=1)], **payments)
        result = self.send(c, 82325, compose_material=[], **payments)
        self.assertEqual((result["remain_gold"], result["compose_result"]["item_index"]), (800, 45005))
        self.assertEqual(result["compose_result"]["inven_sn"], target["inven_sn"])
        self.assertNotIn(other["inven_sn"], self.inventory(c))
        base = dict(amber, item_count=2)
        ingredients = [dict(amber, item_count=9)]
        self.assert_rejected(c, 82325, 839, compose_main=dict(base, item_count=3), compose_material=ingredients)
        made = self.send(c, 82325, compose_main=base, compose_material=ingredients)
        self.assertEqual(made["remain_gold"], 0)
        self.assertEqual(made["compose_main"]["item_count"], 0)
        self.assertEqual(made["compose_material"][0]["item_count"], 0)
        self.assertEqual((made["compose_result"]["item_index"], made["compose_result"]["item_count"]), (97201, 2))

    def test_transcendence_uses_earned_exp_and_rejects_forged_materials(self):
        c = self.create()
        self.db.set_currency("guest-A", gold=35799)
        main, mat = self.grant(45015), self.grant(45015)
        self.assert_rejected(c, 80249, 306, item_main=main, item_material=[main])
        self.assert_rejected(c, 80249, 306, item_main=main, item_material=[dict(mat, item_index=45029)])
        self.assert_rejected(c, 80249, 303, item_main=main, item_material=[mat])
        self.db.set_currency("guest-A", gold=35800)
        res = self.send(c, 80249, item_main=main, item_material=[mat])
        self.assertEqual((res["remain_gold"], res["item_material"][0]["item_count"]), (0, 0))
        item = res["item_result"]
        self.assertEqual((item["transcendence_level"], item["transcendence_exp"]), (2, 2560))
        self.assert_rejected(c, 80249, 306, item_main=main, item_material=[mat])

    def test_polish_reforge_and_bonus_skill_persist_across_reads(self):
        c = self.create()
        self.db.set_currency("guest-A", gem=500, gold=200)
        self.assert_rejected(c, 80243, 839, bonusreset_item=self.inventory(c)[1], bonusreset_material=[])
        amber = self.grant(98200, 151)
        polish = self.send(c, 80243, bonusreset_item=self.inventory(c)[1],
                           bonusreset_material=[dict(amber, item_count=1)])
        self.assertEqual(polish["remain_gold"], 0)
        self.assertEqual(polish["bonusreset_material_result"][0]["item_count"], 150)
        self.assertEqual(polish["bonusreset_item_result"]["bonusattack"], self.inventory(c)[1]["bonusattack"])
        forge = self.send(c, 80237, inven_sn=1)
        self.assertEqual(forge["remain_gem"], 470)
        self.assertEqual(forge["item_info"]["items_skill"], self.inventory(c)[1]["items_skill"])
        sn = self.grant(45015)["inven_sn"]
        item = self.inventory(c)[sn]
        skill = item["items_skill"][0]
        point = skill["skill_point"]
        self.assertEqual(skill, self.inventory(c)[sn]["items_skill"][0])
        req = dict(type=skill["skill_index"], item_main=item)
        self.assert_rejected(c, 80413, 839, item_material=[dict(amber, item_count=1)], **req)
        wound = self.grant(98760, 150)
        result = self.send(c, 80413, item_material=[dict(wound, item_count=1)], **req)
        self.assertEqual(result["remain_gem"], 470 - 50 * point)
        self.assertEqual(result["item_material"][0]["item_count"], 149)
        self.assertEqual(result["item_result"]["items_skill"][0]["skill_point"], min(51, point + 5))
        c, _ = self.login("guest-A")
        self.assertEqual(self.inventory(c)[sn]["items_skill"][0]["skill_point"], min(51, point + 5))

    def test_output_capacity_checks_and_box_consumption(self):
        c = self.create()
        self.db.set_currency("guest-A", gem=100)
        box = self.grant(160020)
        self.grant(97200, 998)
        self.grant(45000, 51)
        self.assertEqual(len(self.inventory(c)), 60)
        self.assert_rejected(c, 80201, 324, item_index=96200, buy_count=1)
        self.assert_rejected(c, 80201, 304, item_index=97200, buy_count=2)
        purchase = self.send(c, 80201, item_index=97200, buy_count=1)
        self.assertEqual(purchase["itembuy_data"]["item_count"], 999)
        req = dict(inven_sn=box["inven_sn"], item_index=box["item_index"])
        self.assert_rejected(c, 80239, 306, **dict(req, item_index=160021))
        self.assert_rejected(c, 80239, 305, inven_sn=1, item_index=45000)
        opened = self.send(c, 80239, **req)
        self.assertEqual(opened["remain_item"]["item_count"], 0)
        self.assertEqual(len(self.inventory(c)), 60)
        self.assertIn(opened["get_item"]["inven_sn"], self.inventory(c))
        self.assert_rejected(c, 80239, 306, **req)

    def test_replacement_recipes_resolve_all_crafting_and_reset_references(self):
        from WorldUtilities.item_handler import _item_master, _recipe_table
        from WorldUtilities.item_handler_recipes import generate
        recipes = _recipe_table()
        self.assertEqual(sum(idx < 3_600_000 for idx in recipes), 3022)
        self.assertEqual(recipes, {row["Index"]: row for row in generate()})
        for row in recipes.values():
            self.assertIsNotNone(_item_master(row["ResultIndex"]))
            self.assertTrue(all(_item_master(i["Index"]) and i["Value"] > 0 for i in row["Materials"]))

    def test_compose_shards_from_one_stack(self):
        c = self.create()
        self.db.set_currency("guest-A", gold=100000)
        shards = self.grant(99000, 4)
        result = self.send(c, 82325, compose_main=dict(shards, item_count=1),
                           compose_material=[], compose_sub=[dict(shards, item_count=3)])
        self.assertEqual(result["compose_main"]["item_count"], 0)
        self.assertEqual(result["compose_sub"][0]["item_count"], 0)
        self.assertNotIn(shards["inven_sn"], self.inventory(c))
        self.assertNotEqual(result["compose_result"]["item_index"], 99000)

    def test_reinforcement_package_pays_only_after_reaching_character_level(self):
        c = self.create()
        self.send(c, 80701)
        self.send(c, 80703)
        self.db.set_currency("guest-A", gem=0)
        purchase = self.send(c, 80803, index=128300)
        self.assertEqual(purchase["remain_gem"], 1000)
        self.assertEqual(purchase["reward_items"], [])
        self.assert_rejected(c, 80803, 907, index=128300)
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = 2028
        self.assertEqual(self.send(c, 80701)["post_list"], [])
        # A real EXP-use transaction crosses the level-15 threshold of 2029.
        book = self.grant(96550)
        self.send(c, 80255, use_item=[book])
        self.assertEqual(self.db.get_player("guest-A")["character_level"], 15)
        first = self.send(c, 80701)["post_list"]
        self.assertEqual(len(first), 1)
        self.assertEqual((first[0]["post_type"], first[0]["attach_item_index"], first[0]["attach_item_count"]),
                         (151, 97007, 15))
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 80701)["post_list"], first)
        self.assertEqual(self.send(c, 80703, post_sn=first[0]["post_sn"])["item_list"][0]["item_count"], 15)
        self.assertEqual(self.send(c, 80703, post_sn=first[0]["post_sn"])["item_list"], [])
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = 73440
        earned = self.send(c, 80703)["item_list"]
        self.assertEqual([(i["item_index"], i["item_count"]) for i in earned], [(97012, 15), (97017, 15)])
        self.assertEqual(self.send(c, 80701)["post_list"], [])

    def test_already_maxed_character_gets_all_milestones_exactly_once(self):
        c = self.create()
        self.send(c, 80701)
        self.send(c, 80703)
        from player_db import _level_starts
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = _level_starts()[89]
        self.assertEqual(self.db.get_player("guest-A")["character_level"], 90)
        self.assertEqual(self.send(c, 80803, index=128311)["reward_items"], [])
        mail = self.send(c, 80701)["post_list"]
        self.assertEqual([m["post_type"] for m in mail], [152] * 6)
        self.assertEqual(len({m["post_sn"] for m in mail}), 6)
        claimed = self.send(c, 80703)["item_list"]
        self.assertEqual(len(claimed), 3)
        self.assertEqual({s["item_index"]: s["get_item_count"] for s in claimed},
                         {164020: 7, 97112: 30, 97017: 15})
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 80701)["post_list"], [])
        self.assertEqual(self.send(c, 80703)["item_list"], [])
        self.assert_rejected(c, 80803, 907, index=128311)
        # The APK 251 package and the CSV both list 97017 for the last line.
        rewards = {s["item_index"]: s["item_count"] for s in self.inventory(c).values()}
        self.assertEqual([rewards[idx] for idx in (164020, 97112, 97017)], [7, 30, 15])
