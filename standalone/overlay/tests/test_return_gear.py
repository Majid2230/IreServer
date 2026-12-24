"""Returning Rift families, grade paths and the two Deathly reward pools."""
from collections import Counter, defaultdict
import csv
from importlib.util import find_spec
import json
import unittest

from expansion import gear, return_gear, rifts
from replay import ROOT
from test_server import EncryptedBMNet
from test_exp_class_floor import direct


class ReturnEquipment(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with (ROOT/"DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig",newline="") as f:
            cls.items = {int(r["Index"]):r for r in csv.DictReader(f)}
        cls.tracks = {j for j in cls.items if return_gear.BASE <= j < return_gear.LIMIT}
        if not cls.tracks:
            raise unittest.SkipTest("Bake the returning Rift catalog first")

    def test_targets_complete_suits_and_promotions(self):
        from WorldUtilities.item_handler import item_type_num_for_index
        from QuestsHandlers.quests_handler import itemtype_resolver
        recipes = {r["Index"]:r for r in json.loads((ROOT/"DB_Data/SystemData_Recipe.json").read_text())}
        top = {
            4: {5:"Rifthound Sword",6:"Shadow Fume Lance",7:"The Faint's Set",10:"Klaus's Set",
                11:"Dainn's Giant Axe",12:"Bloodwed's Blade"},
            5: {5:"King's Sword",6:"Surge Gauntlet",7:"Aker's Spear",11:"Klaus's Set",12:"Morgan's Hammer",13:"Breaker Jewels"},
            6: {5:"Vidar's Mace",6:"Overwatch Gauntlet",7:"Western Dusk",8:"Deathly Arsenal"},
        }
        expected = {(d,p) for d in top for p in top[d]}
        self.assertEqual(set(return_gear.PROFILES),expected)
        self.assertEqual(set(rifts.RETURNS.values()),expected-{(4,6),(4,7),(5,6)})
        reached=set()
        for d,p in sorted(expected):
            card = rifts.index(d,p)
            self.assertEqual(return_gear.signature(d,p),top[d][p])
            direct_items = gear.main_gear(d,p)
            self.assertTrue(gear.signature_ids(d,p).issubset(direct_items))
            if d==6:
                self.assertTrue(direct_items)
            pools = [(tier,gear.bonus_gear(d,p,tier)) for tier in gear.bonus_tiers(d,p)]
            if (d,p)==(5,13):
                self.assertEqual(direct_items,[])
                self.assertEqual(pools,[("Mythical",list(gear.KERR_MYTH))])
                continue
            if (d,p)==(6,8):
                self.assertEqual([len(pool) for _,pool in pools],[9,9])
            elif top[d][p].endswith(" Set"):
                self.assertEqual(len(pools[-1][1]),5)
            else:
                self.assertEqual([self.items[j]["Name"] for j in pools[-1][1]],[top[d][p]])
            for tier in ("OtherWorldly","Hero","Legendary"):
                pools.append((tier,[j for j in direct_items if self.items[j]["Rarity"]==tier]))
            for tier,pool in pools:
                suits = defaultdict(set)
                for index in pool:
                    self.assertEqual(index%40,16)
                    if tier in ("Chaos","Mythical"):
                        self.assertEqual(self.items[index]["Rarity"],tier)
                    first=self.items[index]
                    if first["Category"]=="Armor":
                        suits[first["Name"].rsplit(" ",1)[0]].add(first["Type"])
                    for j in range(index,index+15):
                        self.assertNotIn(j,reached)
                        reached.add(j)
                        row = self.items[j]
                        self.assertEqual((row["Name"],row["Grade"],row["Rarity"],row["DropQuestIndex"]),
                                         (return_gear.title(j),str(j-index+16),tier,f"{card}_0"))
                        self.assertEqual(row["Localize"],first["Localize"])
                        self.assertEqual(item_type_num_for_index(j),itemtype_resolver.item_type_num_for_index(j))
                        self.assertNotIn(row["Prefab"],("","None"))
                        self.assertTrue(row["IconName"])
                        compose=int(row["ComposeIndex"])
                        nxt=int(row["UpgradeIndex"])
                        if j==index+14:
                            self.assertEqual((compose,nxt),(0,0))
                        elif int(row["Grade"])%5:
                            self.assertGreater(int(row["UpgradeExp"]),0)
                            self.assertEqual((compose,nxt),(0,j+1))
                        else:
                            self.assertEqual((nxt,recipes[compose]["ResultIndex"]),(0,j+1))
                for slots in suits.values():
                    self.assertEqual(slots,{"Head","Upper","Lower","Gloves","Boots"})
        self.assertEqual(len(reached),152*15)
        historic={j for j in self.tracks if any(return_gear._bank(*old,False)<=j<return_gear._bank(*old,False)+800 for old in return_gear._RETIRED)}
        self.assertEqual(len(historic-reached),23*15)
        for j in historic-reached:
            self.assertEqual(self.items[j]["DropQuestIndex"],"0_0")
        self.assertEqual(reached|historic,self.tracks)

    def test_no_leak_into_ordinary_boxes_or_shop(self):
        from WorldUtilities.item_handler_boxes import pools
        boxes,products = pools(str(ROOT/"DB_Data/SystemData_Item.csv"))
        for favorites in (boxes,products):
            for key,weights in favorites.items():
                for _,pool in weights:
                    if favorites is boxes and key in (97764,97765,97766):
                        if pool == (key,):
                            self.assertIn(key, (97765,97766))
                            continue
                        allowed={97764:("Legendary","Mythical","Chaos"),
                                 97765:("Mythical","Chaos"),97766:("Chaos",)}
                        expected=self.items[pool[0]]["Rarity"]
                        self.assertIn(expected,allowed[key])
                        self.assertTrue(all(self.items[idx]["Rarity"] == expected and
                                            self.items[idx]["Category"] in ("Weapon","Armor") for idx in pool))
                    else:
                        self.assertTrue(self.tracks.isdisjoint(pool))

    @unittest.skipUnless(find_spec("UnityPy"),"Requires UnityPy")
    def test_native_equipment_and_class_floors(self):
        import UnityPy
        base = ROOT/"patch/Android/251"
        bundle = UnityPy.load(str(base/(base/"0/bundle_version.txt").read_text().strip()/"defaultdata.10birds"))
        block = next(obj for obj in bundle.objects if obj.type.name=="MonoBehaviour" and obj.peek_name()=="SystemData_Item")
        items = {row["Index"]:row for row in block.read_typetree()["data"]}
        # BMNet.SkillType slots are physical/Night attack, HP/defence,
        # and critical rate/stamina recovery. 3 reduces stamina cost.
        for tier, jewels in enumerate((gear.KERR_JEWELS, gear.KERR_FINE, gear.KERR_MYTH), 1):
            for j, (primary, secondary) in zip(jewels, ((4,10), (0,5), (6,2))):
                self.assertEqual(items[j]["Category"], 2)
                self.assertEqual([(v["Type"], v["Value"]) for v in items[j]["Lookup"]["SkillPoints"]],
                                 [(primary, 30+2*tier), (secondary, 6+2*tier), (-1, 0)])
        refs = defaultdict(list)
        for item in items.values():
            if item["Category"]==0 and item["Rarity"]=="Legendary":
                refs[item["Type"],item["Grade"]].append(item)
        reference={}
        tally=Counter()
        for j in sorted(self.tracks):
            w=items[j]
            self.assertEqual(w["Lookup"]["Index"],j)
            route = self.items[j]["DropQuestIndex"]
            self.assertEqual(w["DropQuestIndex"],[] if route=="0_0" else [route])
            tier=w["Rarity"]
            plus={"OtherWorldly":3,"Hero":4,"Legendary":5,"Mythical":6,"Chaos":7}[tier]
            self.assertEqual(w["TranscendenceIndex"],plus)
            title=return_gear.title(j)
            if w["Category"]==1:
                if w["Grade"]<30:
                    for key in gear._FIELDS:
                        self.assertLessEqual(gear._raw(w)[key],gear._raw(items[j+1])[key],(j,key))
                continue
            if title=="Western Dusk":
                self.assertEqual(w["Ability"]["ElementType"],3)
                if tier=="Chaos":
                    self.assertGreater(gear._raw(w)["AttackPower"],0)
                else:
                    self.assertEqual(gear._raw(w)["AttackPower"],0)
                self.assertGreater(gear._raw(w)["ElementPower"],0)
            if w["Grade"]<30:
                for capped in (False,True):
                    for n in (0,60):
                        self.assertGreater(direct(items[j+1],n,capped),direct(w,n,capped),j)
            if tier not in ("Mythical","Chaos"):
                continue
            tally[tier]+=1
            scale=10500 if tier=="Mythical" else 11025
            for capped in (False,True):
                for n in range(61):
                    key=(w["Type"],w["Grade"],n,capped)
                    if key not in reference:
                        reference[key]=max(direct(r,n,capped) for r in refs[key[:2]])
                    self.assertGreaterEqual(direct(w,n,capped)*10000,scale*reference[key],(j,n,capped))
        self.assertEqual(tally,{"Mythical":13*15,"Chaos":8*15})
        for profile in range(5,9):
            myth=gear.bonus_gear(6,profile,"Mythical")
            chaos=gear.bonus_gear(6,profile,"Chaos")
            for m,c in zip(myth,chaos):
                self.assertEqual(return_gear.title(m),return_gear.title(c))
                if return_gear.is_armor(m):
                    continue
                for step in range(15):
                    for capped in (False,True):
                        for n in range(66):
                            self.assertGreaterEqual(direct(items[c+step],n,capped)*100,
                                                    direct(items[m+step],n,capped)*105,
                                                    (c+step,n,capped))

    def test_deathly_both_tiers_native_models_and_equip(self):
        c=self.create()
        with self.db.packet():
            self.db.get_player("guest-A")["inven_index"]=1050
        models={self.items[j]["Prefab"] for j in (32400,37400,42400,47400,56800,61800,66800,71800,76800)}
        for tier in ("Mythical","Chaos"):
            pool=gear.bonus_gear(6,8,tier)
            self.assertEqual({self.items[j]["Prefab"] for j in pool},models)
            for j in pool:
                slot=self.db.add_item("guest-A",j)
                equipped=self.send(c,80205,inven_sn=slot["inven_sn"],item_index=j)["item_result"]
                self.assertEqual(equipped["item_index"],j)
            self.db._load()
            active={v["item_index"] for v in self.inventory(c).values() if v.get("item_state")}
            self.assertEqual(len(active.intersection(pool)),6)
            self.assertTrue(set(pool) <= {v["item_index"] for v in self.inventory(c).values()})
            self.assertFalse(self.db.get_player("guest-A").get("honor_trophies"))
