"""Edition 72. Check the shipped Unity tables and the offline inventory transactions."""
from collections import Counter
from unittest.mock import patch
from test_exp_plus import catalog, unity_rows
from test_server import EncryptedBMNet


class Forge72(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rows = catalog()

    def setUp(self):
        super().setUp()
        self.c = self.create()
        self.db.set_currency("guest-A", gold=200_000_000)

    def give(self, idx, n=1):
        return self.db.add_item("guest-A", idx, n)

    def wins(self, *depths):
        with self.db.packet():
            self.db.get_player("guest-A")["exp_depths"] = {str(d):1 for d in depths}

    def test_all_client_amounts_and_reward_tracks(self):
        from expansion import gear
        from WorldUtilities.item_handler import _disassemble_entry, _item_master
        memory = dict(Normal=97751, OtherWorldly=97752, Hero=97753, Legendary=97754,
                      Mythical=97755, Chaos=97756)
        checks, thread = set(), Counter()
        for row in unity_rows("defaultdata.10birds", "Item"):
            idx, grade = row["Index"], row["Grade"]
            item = self.rows[idx]
            if item["Category"] not in ("Armor","Weapon") or grade < 11 or item["Group"].startswith("MemoryOf"):
                continue
            self.assertEqual(row["TranscendenceEXP"], _item_master(idx)["TranscendenceExp"], idx)
            if grade < 16:
                continue
            rarity = item["Rarity"]
            if row["DisassembleRewardIndex"] + 100 in gear.REWOVEN:
                expected = row["DisassembleRewardIndex"], 1
                thread[expected[0]] += 1
            else:
                amounts = ((20,20,20) if rarity in ("Mythical","Chaos") else
                           (10,20,20) if rarity == "Legendary" else
                           (2,8,20) if rarity == "Hero" else (1,5,20))
                expected = memory[rarity], amounts[(grade-16)//5]
                checks.add((rarity, item["Category"], grade))
            server = _disassemble_entry(idx)
            self.assertTrue(row["Disassemble"] and server["allowed"], idx)
            self.assertEqual((row["DisassembleRewardIndex"],row["DisassembleRewardAmount"]), expected, idx)
            self.assertEqual((server["reward_idx"],server["reward_amount"]), expected, idx)
        self.assertEqual(thread, Counter({i-100:75 for i in gear.REWOVEN}))
        self.assertEqual(checks, {(r,c,g) for r in memory for c in ("Armor","Weapon")
                                  for g in range(16,31)})

    def test_rank_only_disassembly_payments(self):
        # Exercise actual disassembly requests, including both ends of each rank.
        materials = dict(Normal=97751, OtherWorldly=97752, Hero=97753, Legendary=97754,
                         Mythical=97755, Chaos=97756)
        self.db.get_player("guest-A")["inven_index"] = 200
        bonus = dict(Normal=(2,3,4), OtherWorldly=(4,6,8), Hero=(6,9,12),
                     Legendary=(50,)*3, Mythical=(100,)*3, Chaos=(200,)*3)
        sample = {}
        for idx, row in self.rows.items():
            if (row["Rarity"] in materials and row["Category"] in ("Weapon","Armor")
                    and not row["Group"].startswith("MemoryOf") and "Dummy" not in row["Prefab"]
                    and int(row["DisassembleFixRewardIndex"]) in materials.values()):
                sample.setdefault((row["Rarity"],row["Category"],int(row["Grade"])), idx)
        for rarity, mat in materials.items():
            for category in ("Weapon","Armor"):
                for grade in range(16,31):
                    rewards = {97751:(1,5,20), 97752:(1,5,20), 97753:(2,8,20),
                               97754:(10,20,20), 97755:(20,20,20), 97756:(20,20,20)}
                    amount = rewards[mat][(grade-16)//5]
                    idx = sample[rarity,category,grade]
                    with self.subTest(idx=idx,grade=grade):
                        piece = self.give(idx)
                        result = self.send(self.c,82321,items=[piece])
                        totals = Counter()
                        for r in result["items_get"]:
                            totals[r["item_index"]] += r["get_item_count"]
                        expected = {mat: amount}
                        if grade in (20,25,30):
                            shard = (97017 if category=="Weapon" else 97117) + grade-20
                            expected[shard] = bonus[rarity][(grade-20)//5]
                        self.assertEqual(totals, expected)
                        self.assertEqual(result["remain_gold"], 200_000_000)

    def test_new_recipes_and_both_localizations(self):
        from WorldUtilities.item_handler import _recipe_table
        recipes = {r["Index"]:r for r in unity_rows("inventorydata.10birds","Recipe")}
        for n in range(3):
            idx = 97754+n
            key = 500000+idx
            for source in (_recipe_table(),recipes):
                record = source[key]
                self.assertEqual((record["ResultIndex"],record["Price"]),(idx+10,1000+200*n))
                self.assertEqual(record["Materials"],[dict(Index=idx,Value=99)])
        for bundle in ("localize.en","localize.fallback"):
            labels = {r["Keyword"]:r for r in unity_rows(bundle,"Localize_EN")}
            for index in range(97751,97757):
                for field in ("Contents","Tooltip"):
                    a, s = {97751:(1,5), 97752:(1,5), 97753:(2,8), 97754:(10,20),
                            97755:(20,20), 97756:(20,20)}[index]
                    self.assertIn(f"A gives {a}, S gives {s}, S+ gives 20", labels[str(index)][field])
            for index, label in enumerate(("V","VI","VII"),97754):
                self.assertEqual(labels[str(index)]["Name"], "Memory "+label)
                self.assertEqual(labels[str(index+10)]["Name"], "Relic "+label)
            self.assertIn("90%",labels["TRANSCENDENCEMENU"]["Contents"])

    def test_batch_carry_includes_partial_and_rounds_only_once(self):
        for idx in (35015,55015):
            target, first, second = [self.give(idx) for _ in range(3)]
            with self.db.packet():
                for row in self.db.get_player("guest-A")["inventory"]:
                    if row["inven_sn"] in (first["inven_sn"],second["inven_sn"]):
                        row.update(transcendence_level=1,transcendence_exp=1001)
            req = dict(item_main=target, item_material=[first,second])
            self.assert_rejected(self.c,80249,306,item_main=target,item_material=[first,first])
            result = self.send(self.c,80249,**req)["item_result"]
            self.assertEqual((result["transcendence_level"],result["transcendence_exp"]),
                             (4,2*10240+(2*3561*9)//10-25600))
            self.assert_rejected(self.c,80249,306,**req)
            self.db._load()
            self.assertEqual(self.inventory(self.c)[target["inven_sn"]]["transcendence_exp"],result["transcendence_exp"])

    def test_ten_maxed_chaos_feeds_cap_without_overflow(self):
        target = self.give(3134830)
        feeds = [self.give(3134830) for _ in range(10)]
        extra = self.give(3134830)
        with self.db.packet():
            for row in self.db.get_player("guest-A")["inventory"]:
                if row["inven_sn"] in {x["inven_sn"] for x in feeds}:
                    row.update(transcendence_level=70,transcendence_exp=0)
        self.assert_rejected(self.c,80249,306,item_main=target,item_material=feeds+[extra])
        result = self.send(self.c,80249,item_main=target,item_material=feeds)["item_result"]
        self.assertEqual((result["transcendence_level"],result["transcendence_exp"]),(70,0))
        self.assert_rejected(self.c,80249,306,item_main=result,item_material=[extra])

    def test_disassemble_to_relic_then_open(self):
        for n,(idx,depth,rarity) in enumerate(((930025,5,"Mythical"),(3126426,6,"Chaos"),(3134826,6,"Chaos"))):
            with self.subTest(material=idx):
                self.wins(depth-1)
                batch=[self.give(idx) for _ in range(5)]
                self.send(self.c,80257,inven_sn=batch[-1]["inven_sn"],islock=True)
                self.assert_rejected(self.c,82321,306,items=batch)
                self.send(self.c,80257,inven_sn=batch[-1]["inven_sn"],islock=False)
                stack=self.send(self.c,82321,items=batch)["items_get"][0]
                self.assertEqual((stack["item_index"],stack["item_count"]),(97754+n,100))
                self.assert_rejected(self.c,82321,306,items=batch)
                fields=dict(compose_main=dict(stack,item_count=1),compose_sub=[],
                            compose_material=[dict(stack,item_count=99)])
                self.assert_rejected(self.c,82325,10400+depth,**fields)
                self.wins(depth)
                self.assert_rejected(self.c,82325,839,**dict(fields,compose_material=[dict(stack,item_count=98)]))
                cost=1000+200*n
                self.db.set_currency("guest-A",gold=cost-1)
                self.assert_rejected(self.c,82325,303,**fields)
                self.db.set_currency("guest-A",gold=cost)
                made=self.send(self.c,82325,**fields)
                self.assertEqual(made["remain_gold"],0)
                self.assertEqual(made["compose_main"]["item_count"],0)
                box=made["compose_result"]
                self.assertEqual(box["item_index"],97764+n)
                self.assert_rejected(self.c,82325,306,**fields)
                request = dict(item_index=box["item_index"],inven_sn=box["inven_sn"])
                self.wins(depth-1)
                self.assert_rejected(self.c,80239,10400+depth,**request)
                self.wins(depth)
                # Force gear in this test. The split path has its own inventory tests.
                with patch("WorldUtilities.item_handler._RNG.randrange",return_value=(750,900,0)[n]):
                    prize=self.send(self.c,80239,**request)["get_item"]
                row=self.rows[prize["item_index"]]
                self.assertIn(row["Category"],("Armor","Weapon"))
                self.assertEqual(row["Rarity"],rarity)
                self.assertIn(int(row["Grade"]),(26,) if n==2 else (16,21,26))
                self.assert_rejected(self.c,80239,306,**request)

    def test_mixed_memory_and_armour_thread_returns(self):
        armour=next(i for i,r in self.rows.items() if r["DisassembleFixRewardIndex"]=="3090350" and r["Grade"]=="30")
        batch=[self.give(i) for i in (930015,3126425,3134820,armour)]
        result=self.send(self.c,82321,items=batch)
        self.assertEqual({r["item_index"]:r["get_item_count"] for r in result["items_get"]},
                         {97754:10,97755:40,97756:20,3090350:1,97022:100,97017:200,97127:100})

    def test_salvage_overflow_reports_each_stack_and_spends_once(self):
        for idx,material,count in ((930028,97754,20),(3134826,97756,20)):
            old=self.give(material,990)
            spare=self.give(idx)
            with self.db.packet():
                player=self.db.get_player("guest-A")
                player["inven_index"]=len(player["inventory"])
            gold=self.db.get_currency("guest-A")["gold"]
            result=self.send(self.c,82321,items=[spare])
            gains=result["items_get"]
            self.assertEqual([(r["item_count"], r["get_item_count"]) for r in gains],
                             [(999,9),(count-9,count-9)])
            self.assertEqual(gains[0]["inven_sn"],old["inven_sn"])
            self.assertNotEqual(gains[0]["inven_sn"],gains[1]["inven_sn"])
            self.assertEqual(result["remain_gold"],gold)
            self.assert_rejected(self.c,82321,306,items=[spare])
            self.db._load()
            slots=self.inventory(self.c)
            self.assertNotIn(spare["inven_sn"],slots)
            self.assertEqual(sum(r["item_count"] for r in slots.values() if r["item_index"]==material),990+count)

    def test_large_accessory_batch_conserves_every_unit(self):
        items=[self.give(25200) for _ in range(10)]
        gains=self.send(self.c,82321,items=items)["items_get"]
        self.assertEqual([(s["item_index"],s["get_item_count"]) for s in gains],
                         [(98785,999),(98785,999),(98785,882)])
