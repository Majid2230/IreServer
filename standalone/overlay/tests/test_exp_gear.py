"""Expansion gear checks using the Android wire protocol and disposable saves."""
import csv
from collections import Counter
import json
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet
from expansion import gear


def entries(name):
    with (ROOT / f"DB_Data/SystemData_{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class ExpansionEquipment(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.catalog = {int(r["Index"]): r for r in entries("Item")}
        cls.words = {r["Keyword"]: r for r in entries("Localize_EN")}
        cls.recipes = {r["Index"]: r for r in json.loads((ROOT / "DB_Data/SystemData_Recipe.json").read_text())}
        cls.expansion = {i: r for i, r in cls.catalog.items() if gear.BASE <= i < gear.LIMIT}

    def setUp(self):
        super().setUp()
        if not self.expansion:
            self.skipTest("Generate the expansion catalogs before running gear tests")

    def test_reachable_lines_and_full_grade_paths(self):
        from WorldUtilities.item_handler import item_type_num_for_index
        from QuestsHandlers.quests_handler import itemtype_resolver
        reached = set()
        weapon_types = {"Mythical": set(), "Chaos": set()}
        active = Counter()
        suits = Counter()
        models = set()
        for d in (4,5,6):
            for p in range(5):
                entries = gear.main_gear(d, p)
                self.assertEqual(len(entries), {4:(16,0,20,24,4), 5:(16,0,20,24,24), 6:(6,4,10,12,14)}[d][p])
                self.assertEqual(len(set(entries)), len(entries))
                for rarity in gear.BONUS_TIERS[d]:
                    bonus = gear.bonus_gear(d, p, rarity)
                    self.assertTrue(bonus)
                    for index in bonus:
                        row = self.expansion[index]
                        self.assertEqual(row["Rarity"], rarity)
                        if row["Category"] == "Accessory":
                            self.assertEqual(row["Grade"], "30")
                            self.assertIn(index, (3090500, 3090540))
                            self.assertEqual(row["DropQuestIndex"], f"{175000+(d-1)*100+p}_0")
                            continue
                        self.assertEqual(row["Grade"], "16")
                        if rarity in weapon_types and row["Category"] == "Weapon":
                            weapon_types[rarity].add(row["Type"])
                            active[rarity, row["Type"]] += 1
                            self.assertNotIn(row["Prefab"], models)
                            models.add(row["Prefab"])
                        elif rarity in weapon_types:
                            suits[rarity, row["Name"].rsplit(" ", 1)[0]] += 1
                        entries.append(index)
                for index in entries:
                    group, quality, grade = (self.expansion[index][key] for key in ("Group", "Rarity", "Grade"))
                    q = str(175000+(d-1)*100+p) + "_0"
                    self.assertIn(q, self.expansion[index]["DropQuestIndex"].split(","))
                    for g in range(int(grade), 31):
                        reached.add(index)
                        row = self.expansion[index]
                        self.assertEqual((row["Group"], row["Rarity"], row["Grade"]), (group,quality,str(g)))
                        self.assertEqual(itemtype_resolver.item_type_num_for_index(index), item_type_num_for_index(index))
                        self.assertIn(row["Localize"], self.words)
                        self.assertNotIn(row["Prefab"], ("","None"))
                        recipe, nxt = int(row["ComposeIndex"]), int(row["UpgradeIndex"])
                        if g == 30:
                            self.assertEqual((recipe, nxt), (0,0))
                        elif g % 5 == 0:
                            self.assertEqual(nxt,0)
                            self.assertEqual(int(row["Compose"]), 2)
                            index = self.recipes[recipe]["ResultIndex"]
                        else:
                            self.assertEqual(recipe, 0)
                            self.assertGreater(int(row["UpgradeExp"]), 0)
                            index = nxt
        self.assertEqual(weapon_types, {"Mythical":{"Tachi","Hammer","OneHand"},
                                        "Chaos":{"Blade","Lance","Dual","Gauntlet"}})
        self.assertEqual(active, {(r,t): 3 if r == "Mythical" else 1
                                  for r,types in weapon_types.items() for t in types})
        self.assertEqual(suits, {("Mythical","Crucible"):5, ("Mythical","Cinder Bride"):5,
                                 ("Mythical","Astronomer"):5, ("Chaos","Hollow Crown"):5})
        for slot in range(3):
            for grade in range(11,16):
                for j in gear.world_gear(slot,grade):
                    for g in range(16,31):
                        item = self.expansion[j + g - 16]
                        self.assertIn(f"{176050+slot*10}_0",item["DropQuestIndex"].split(","))
                        self.assertEqual(item["Localize"], self.expansion[j]["Localize"])
                        reached.add(j + g - 16)
        # Only grade 16+ Keelbreaker drops now. The lower grades still
        # upgrade on older saves, but should not advertise a boss drop.
        all_gear = {i for i,v in self.expansion.items() if v["Category"] in ("Weapon","Armor")}
        legacy = all_gear - reached
        self.assertTrue(set(range(3002291,3002296)) <= legacy)
        self.assertEqual(len(all_gear),3015)
        self.assertEqual(legacy,{i for i in all_gear if self.expansion[i]["DropQuestIndex"]=="0_0"})
        for j in legacy:
            row = self.expansion[j]
            self.assertEqual(row["DropQuestIndex"], "0_0")
            grade = int(row["Grade"])
            if grade == 30:
                self.assertEqual((row["ComposeIndex"],row["UpgradeIndex"]), ("0","0"))
            elif grade % 5:
                self.assertEqual(int(row["UpgradeIndex"]), j+1)
            else:
                self.assertEqual(self.recipes[int(row["ComposeIndex"])]["ResultIndex"], j+1)

    def test_existing_box_pools_remain_separate(self):
        from WorldUtilities.item_handler_boxes import pools
        boxes, products = pools(str(ROOT/"DB_Data/SystemData_Item.csv"))
        from expansion import bridge_rewards, salvage, field_parcel
        bridge = bridge_rewards.appraisals(self.catalog)
        self.assertEqual(set(boxes) & set(bridge),set(bridge))
        guild_only = {163226, 163326}
        self.assertTrue(guild_only <= boxes.keys())
        self.assertTrue(guild_only.isdisjoint(products))
        self.assertEqual(len(boxes), 172+len(gear.APPRAISALS)+len(bridge)+len(salvage.RELICS)
                         +len(field_parcel.CHESTS)+len(guild_only))
        for idx,pool in field_parcel.CHESTS.items():
            self.assertEqual(boxes[idx], [(1000,tuple(pool))])
            self.assertNotIn(idx, products)
        self.assertEqual(len(gear.APPRAISALS),13)
        for key, weights in list(boxes.items()) + list(products.items()):
            if key in gear.APPRAISALS:
                self.assertEqual(weights, [(1000,gear.APPRAISALS[key])])
            elif key in salvage.RELICS:
                outcomes=salvage.RELICS[key][2]
                self.assertEqual([w for w,_ in weights],[w for w,_ in outcomes])
                for (_,pool),(_,tier) in zip(weights,outcomes):
                    if tier is None:
                        self.assertEqual(pool,(key,))
                    else:
                        self.assertTrue(all(self.catalog[i]["Category"] in ("Armor","Weapon")
                                            and self.catalog[i]["Rarity"]==tier for i in pool))
            else:
                self.assertFalse(any(i in self.expansion for _,pool in weights for i in pool))
        for key, count in ((98955,28),(98965,28),(98975,28),(163225,84),(164302,2),(164300,3)):
            self.assertEqual(len(boxes[key][0][1]),count)

    def forge(self, c, mat):
        gold, box, n = gear.EXCHANGES[mat]
        payment = self.db.add_item("guest-A", mat, n)
        fields = dict(compose_main=dict(payment,item_count=1),
                      compose_material=[dict(payment,item_count=n-1)])
        self.assert_rejected(c,82325,309,**fields)
        with self.db.packet():
            self.db.get_player("guest-A")["exp_depths"] = {str(gear.craft_depth(mat)):1}
        before = self.db.get_player("guest-A")["currency"]["gold"]
        made = self.send(c,82325,**fields)
        self.assertEqual(made["remain_gold"], before - gold)
        self.assertEqual(made["compose_main"]["item_count"], 0)
        result = made["compose_result"]
        self.assertEqual(result["item_index"],box)
        with self.db.packet():
            self.db.get_player("guest-A")["exp_depths"] = {}
        return result

    def open_box(self, c, box):
        request = dict(item_index=box["item_index"],inven_sn=box["inven_sn"])
        res = self.send(c,80239,**request)
        self.assertEqual(res["remain_item"]["item_count"],0)
        self.assert_rejected(c,80239,306,**request)
        return res["get_item"]

    def test_accessory_box_cost_and_rejection(self):
        c = self.create()
        self.db.set_currency("guest-A",gold=1_000_000)
        with self.db.packet():
            self.db.get_player("guest-A")["exp_depths"] = {str(d):1 for d in (4,5,6)}
        previous = {gear.SEAL:12}
        for d, old in ((4,(10,22)),(5,(14,32)),(6,(14,32))):
            previous.update(zip(gear.mats(d),old))
            for kind, pool in enumerate(gear.jewelry(d)):
                refund = {4:(3,6),5:(5,9),6:(6,12)}[d][kind]
                for j in pool:
                    self.assertEqual(int(self.catalog[j]["DisassembleFixRewardAmount"]),refund)
        for idx, old in previous.items():
            with self.subTest(material=idx):
                gold, box, cost = gear.EXCHANGES[idx]
                self.assertEqual(cost,100)
                self.assertEqual(self.recipes[int(self.catalog[idx]["ComposeIndex"])]["Materials"],
                                 [dict(Index=idx,Value=99)])
                for j in (idx,box):
                    self.assertIn("100",self.words[str(j)]["Contents"])
                slot = self.db.add_item("guest-A",idx,99)
                before = self.db.get_player("guest-A")["currency"]["gold"]
                fields = dict(compose_main=dict(slot,item_count=1))
                # Old prices, 99 total and overdrawing the same stack all fail.
                for n in (old-1,98,99):
                    self.assert_rejected(c,82325,839,**fields,
                                         compose_material=[dict(slot,item_count=n)])
                self.assertEqual(self.db.get_player("guest-A")["currency"]["gold"],before)
                self.assertEqual(self.inventory(c)[slot["inven_sn"]]["item_count"],99)
                self.db.add_item("guest-A",idx,1)
                crafted = self.send(c,82325,**fields,compose_material=[dict(slot,item_count=99)])
                self.assertEqual(crafted["compose_main"]["item_count"],0)
                self.assertEqual(crafted["compose_result"]["item_index"],box)
                self.assertEqual(crafted["remain_gold"],before-gold)
                self.db.add_item("guest-A",idx,200)
                payment = next(x for x in self.inventory(c).values() if x["item_index"]==idx)
                batch = self.send(c,82325,compose_main=dict(payment,item_count=2),
                                  compose_material=[dict(payment,item_count=99)])
                self.assertEqual(batch["compose_main"]["item_count"],0)
                self.assertEqual(batch["compose_result"]["get_item_count"],2)
                self.assertEqual(batch["remain_gold"],before-3*gold)

    def test_both_craft_routes_at_all_three_depths(self):
        c = self.create()
        self.db.set_currency("guest-A",gold=1_000_000)
        for d in (4,5,6):
            for mat in gear.mats(d):
                box = self.forge(c, mat)
                item = self.open_box(c, box)
                j = item["item_index"]
                self.assertIn(j,gear.APPRAISALS[box["item_index"]])
                self.assertEqual(len(item["items_socket"]),min(d,5) + 2)
                if d == 4:
                    self.assertIn(len(item["items_skill"]), range(1, 4))
                else:
                    # Both later recipes appraise to Mythical accessories.
                    self.assertEqual(len(item["items_skill"]), 4)
                self.assertEqual(self.expansion[j]["Rarity"],gear.TIERS[min(d,5)-2])
                self.db._load()
                saved = self.inventory(c)[item["inven_sn"]]
                self.assertEqual(saved["items_skill"], item["items_skill"])
                result = self.send(c,82321,items=[saved])
                reward, = result["items_get"]
                self.assertEqual(reward["item_index"], mat - (10 if d==6 else 0))
                self.assertEqual(reward["get_item_count"],int(self.expansion[j]["DisassembleFixRewardAmount"]))
                self.assertLess(reward["get_item_count"],gear.EXCHANGES[mat][2])

    def test_duplicates_salvage_and_unowned_first_including_upgraded(self):
        c = self.create()
        self.db.set_currency("guest-A",gold=1_000_000)
        with self.db.packet():
            self.db.get_player("guest-A")["inven_index"] = 1050
        for box, pieces in gear.REWOVEN.items():
            for i, ident in enumerate(pieces[:-1]):
                self.db.add_item("guest-A",ident+i)
            clones = [self.db.add_item("guest-A",pieces[0]) for i in range(3)]
            result = self.send(c,82321,items=clones)
            thread, memories = result["items_get"]
            memory = 97755 if self.expansion[pieces[0]]["Rarity"] == "Mythical" else 97756
            self.assertEqual((memories["item_index"], memories["get_item_count"]), (memory, 60))
            self.assertEqual((thread["item_index"],thread["item_count"]),(box-100,3))
            made = self.send(c,82325,compose_main=dict(thread,item_count=1),
                             compose_material=[dict(thread,item_count=2)])["compose_result"]
            self.assertEqual(made["item_index"], box)
            item = self.open_box(c, made)
            self.assertEqual(item["item_index"],pieces[-1])
            self.assertIn(self.open_box(c,self.db.add_item("guest-A",box))["item_index"],pieces)

    def test_equip_original_and_late_weapon_classes_with_all_nine_slots(self):
        c = self.create()
        with self.db.packet():
            self.db.get_player("guest-A")["inven_index"] = 1050
        for d, rarity in ((4,"Legendary"), (5,"Mythical"), (6,"Chaos")):
            bonus = lambda p: gear.bonus_gear(d,p,rarity)
            for j in bonus(0)+bonus(1)+bonus(2)+bonus(3)+bonus(4):
                slot = self.db.add_item("guest-A",j)
                result = self.send(c,80205,inven_sn=slot["inven_sn"], item_index=j)["item_result"]
                self.assertEqual(result["item_index"], j)
                if self.expansion[j]["Category"]=="Weapon":
                    self.assertGreater(result["bonusattack"]+result["bonuselement"],0)
            for box, reward_set in zip(gear.jewel_boxes(d),gear.jewelry(min(d,5))):
                for j in reward_set:
                    with patch("WorldUtilities.item_handler._RNG.choice",return_value=j):
                        item = self.open_box(c,self.db.add_item("guest-A",box))
                    self.assertEqual(item["item_index"], j)
                    self.send(c,80205,inven_sn=item["inven_sn"],item_index=j)
            if d == 6:
                from QuestsHandlers.encounters import grant
                for j in gear.SUN_CHAOS:
                    slot, = grant("guest-A",[dict(item_index=j, item_count=1)])
                    self.send(c,80205,inven_sn=slot["inven_sn"],item_index=j)
            self.db._load()
            active = [v for v in self.inventory(c).values() if v.get("item_state")]
            types = Counter(v["item_type"] for v in active)
            self.assertEqual(sum(types[t] for t in range(7)),1)
            for t in (*range(100,106),200,201,202):
                self.assertEqual(types[t],1)
            self.assertTrue(all(self.catalog[v["item_index"]]["Rarity"]==rarity for v in active))

    def test_hone_compose_and_transcend_apex_items(self):
        c = self.create()
        self.db.set_currency("guest-A",gold=100_000_000)
        for profile in (0,2):
            start = gear.bonus_gear(6,profile,"Chaos")[0]
            slot = self.db.add_item("guest-A",start)
            stone = self.db.add_item("guest-A",97127 if profile else 97027,40)
            current = self.send(c,80211,inven_sn=slot["inven_sn"], item_index=start,
                                level_point=0,ugr_stone=[stone])["upgrade_item"]
            self.assertEqual(current["item_index"], start+4)
            extra = self.db.add_item("guest-A",start+4)
            part = self.db.add_item("guest-A",3160020 + profile,18)
            wound = self.db.add_item("guest-A",98762,5)
            result = self.send(c,82325,compose_main=current,compose_sub=[extra],
                               compose_material=[part,wound])["compose_result"]
            self.assertEqual((result["item_index"], result["inven_sn"]), (start+5,slot["inven_sn"]))
            offering = self.db.add_item("guest-A",start+14)
            upgrade = self.send(c,80249,item_main=result,item_material=[offering])["item_result"]
            self.assertGreater(upgrade["transcendence_level"],0)
