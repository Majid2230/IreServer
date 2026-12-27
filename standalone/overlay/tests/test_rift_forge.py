"""Carving and forging on the solo protocol with a disposable character."""
import csv
import json
import os
import unittest
from unittest.mock import patch
from expansion import gear, rifts, rift_forge, returns, bosses
from replay import ROOT
from test_server import EncryptedBMNet


class Carving(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.items = {int(row["Index"]): row for row in csv.DictReader(f)}
        if 3160000 not in cls.items:
            raise unittest.SkipTest("Requires the Edition 33 catalog")
        cls.recipes = {r["Index"]:r for r in json.loads((ROOT / "DB_Data/SystemData_Recipe.json").read_bytes())}
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gold=100_000_000)
        with self.db.packet():
            player = self.db.get_player("guest-A")
            player["inven_index"] = 1050
            player["quests"]["cleared_map"].update({"20063:5":True, "20035:6":True, "20063:6":True})

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")

    def test_break_pickup_then_forge_every_card(self):
        self.assertEqual(len(rifts.ALL_CARDS), 28)
        for card, (d, p) in rifts.ALL_CARDS.items():
            with self.subTest(card=card):
                part = rift_forge.BREAKS[card]
                self.assertNotEqual(part, 96200)
                self.db.add_item("guest-A", rifts.offering(d, p), 1)
                self.send(self.c, 82005, crack_index=card, is_gem=False)
                req = dict(crack_index=card, crack_level=1)
                start = self.send(self.c, 82009, **req)["boss_data"]
                main, = [row for row in start if row["index"] not in (returns.RIDER, returns.SON,183592,183593,183506,183507,183526,bosses.VEIL)]
                for n in range(1, 4):
                    item = main[f"parts{n}_item"]
                    self.assertEqual((item["item_index"], item["item_type"], item["item_count"]), (part, 300, 1))
                self.reload()
                self.assertEqual(self.send(self.c, 82009, **req)["boss_data"], start)
                # Kerr can have three ordinary seals plus three carve slots.
                # Count all legal copies even in rooms with several actors.
                budget = 1 + sum(i["item_count"] for actor in start
                                 for i in [*actor["drop_items"], *(actor[f"parts{k}_item"] for k in (1,2,3))]
                                 if i["item_index"] == part)
                self.assert_rejected(self.c, 82015, 306, items_drop=[dict(item, item_count=budget)])
                with patch.object(rifts, "randrange", return_value=99):
                    win = self.send(self.c, 82015, items_drop=[item])
                offered = [i for a in start for i in a["drop_items"]]
                self.assertIn(item,win["get_items_drop"])
                count = sum(i["item_count"] for i in offered if i["item_index"]==part)
                self.assertEqual([(x["item_index"],x["item_count"]) for x in win["get_quest_Items"]],
                                 [(96200,{4:14,5:17,6:25}[d])])
                self.assert_rejected(self.c, 82015, 9997, items_drop=[item])
                self.reload()
                material, = [x for x in self.inventory(self.c).values() if x["item_index"] == part]
                self.assertEqual(material["item_count"], max(1,count) if len(start)>1 else 1)
                # Every routable primary and reward track, including all
                # five armour pieces and both banks of Mot's collection.
                loot = gear.main_gear(d, p) + [j for tier in gear.bonus_tiers(d,p) for j in gear.bonus_gear(d,p,tier)]
                if card==returns.KERR:
                    self.assertEqual(set(loot),set(gear.KERR_MYTH))
                    self.assertEqual(part,gear.SEAL)
                    self.assertTrue(all(self.items[j]["Type"] in ("Ring","Necklace","Bracelet","Cape") for j in loot))
                    self.db.add_item("guest-A",part,gear.ACCESSORY_COST - 1)
                    mat=next(v for v in self.inventory(self.c).values() if v["item_index"]==part)
                    result=self.send(self.c,82325,compose_main=dict(mat,item_count=1),
                                compose_material=[dict(mat,item_count=gear.ACCESSORY_COST - 1)])["compose_result"]
                    self.assertEqual(result["item_index"],gear.SEAL_BOX)
                    prize=self.send(self.c,80239,item_index=gear.SEAL_BOX,inven_sn=result["inven_sn"])["get_item"]
                    self.assertIn(prize["item_index"],gear.KERR_MYTH)
                    self.assertEqual(len(prize["items_socket"]),7)
                    continue
                required = {j:part for j in loot}
                for m,idx in {175305:((6,97303),(7,97306)),175405:((6,97312),)}.get(card,()):
                    required.update({j:idx for j in gear.main_gear(d,m)+gear.bonus_gear(d,m,gear.BONUS_TIERS[d][0])})
                costs = {"Normal":(5,1), "OtherWorldly":(9,1), "Hero":(12,2),
                         "Legendary":(14,3), "Mythical":(16,4), "Chaos":(27,5)}
                for j in required:
                    final = j//40*40+25
                    rec = self.recipes[int(self.items[final]["ComposeIndex"])]
                    units, wounds = costs[self.items[final]["Rarity"]]
                    self.assertEqual(rec["Materials"], [dict(Index=required[j], Value=units), dict(Index=98763, Value=wounds)])
                    self.assertEqual(rec["ResultIndex"], final+1)
                final = loot[-1]//40*40+25
                main_item = self.db.add_item("guest-A", final)
                spare = self.db.add_item("guest-A", final)
                args = dict(compose_main=main_item, compose_sub=[spare])
                wrong = self.db.add_item("guest-A", 97200)
                self.assert_rejected(self.c, 82325, 839, **args, compose_material=[dict(wrong, item_count=1)])
                units, wounds = costs[self.items[final]["Rarity"]]
                wound = dict(self.db.add_item("guest-A", 98763, wounds), item_count=wounds)
                self.assert_rejected(self.c, 82325, 839, **args, compose_material=[material, wound])
                # Multi-boss battles can recover two or more identical parts.
                material = self.db.add_item("guest-A", part, units - material["item_count"])
                self.assertEqual(material["item_count"], units)
                result = self.send(self.c, 82325, **args, compose_material=[material, wound])["compose_result"]
                self.assertEqual(result["item_index"], final+1)
                self.assertEqual(result["inven_sn"], main_item["inven_sn"])
                self.reload()
                bag = self.inventory(self.c)
                self.assertEqual(bag[result["inven_sn"]]["item_index"], final+1)
                self.assertNotIn(material["inven_sn"], bag)
                self.assertNotIn(spare["inven_sn"], bag)

    def test_builtin_socket_ladder(self):
        for i, item in self.items.items():
            if not 3000000 <= i < 3140000 or int(item["Grade"]) < 21 or item["Category"] not in ("Armor","Weapon","Accessory"):
                continue
            if item["Rarity"] not in ("Legendary", "Mythical", "Chaos"):
                continue
            count = {"Legendary":6, "Mythical":7, "Chaos":8}[item["Rarity"]]
            self.assertEqual(int(item["MinShardSlot"]), count, i)
            self.assertEqual(int(item["MaxShardSlot"]), count, i)
            self.assertLessEqual(count, int(item["LimitShardSlot"]))


class PowerLimits(unittest.TestCase):
    def test_power_limits_and_tooltips(self):
        base = ROOT / "patch/Android/251"
        revision = (base / "0/bundle_version.txt").read_text().strip()
        if int(revision) < 34:
            self.skipTest("Generate the Edition 34 catalogs")
        try:
            import UnityPy
        except ImportError:
            self.skipTest("Requires bundled client table reader")

        def read(name, table):
            env = UnityPy.load(str(base / revision / name))
            obj, = [obj for obj in env.objects if obj.type.name=="MonoBehaviour"
                    and obj.peek_name()=="SystemData_"+table]
            return obj.read_typetree()["data"]

        with (ROOT / "DB_Data/SystemData_PlayerSkill.csv").open(encoding="utf-8-sig") as f:
            rows = {r["Type"]:r for r in csv.DictReader(f)}
        limits = {4, 7, 8, 9, 10, 16, 17, 18, 19}
        active = {r["Type"]:r for r in read("defaultdata.10birds","PlayerSkill")}
        for k in limits:
            skill = active[k]
            name = skill["IconName"]
            self.assertEqual((skill["MaxValue"], int(rows[name]["MaxValue"])), (334,334))
            self.assertEqual((skill["Ability"]["SkillValues"][k], int(rows[name][name])), (30,30))
        for k,limit in {0:150, 5:150, 6:150, 11:150, 15:150, 20:75, 26:200, 28:100, 33:130}.items():
            self.assertEqual(active[k]["MaxValue"], limit)
        for filename in ("localize.en","localize.fallback"):
            words = {r["Keyword"]:r for r in read(filename, "Localize_EN")}
            for n in limits:
                for suffix in ("", "Deactivate"):
                    row = words[active[n]["IconName"]+suffix]
                    self.assertIn("max 100%", row["Contents"])
                    self.assertNotIn("max 45%", row["Contents"]+row["Tooltip"])
            self.assertIn("max 45%", words["AddDefensePower"]["Contents"])
            self.assertIn("max 30%", words["AddCriticalRate"]["Contents"])
