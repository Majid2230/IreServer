"""Forgotten Relics on native Android tables and their server mirrors. No saves."""
import csv
from importlib.util import find_spec
import json
import unittest

from replay import ROOT
from expansion import forgotten as f, gear


def _csv(name):
    with (ROOT / "DB_Data" / ("SystemData_" + name + ".csv")).open(
            encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _catalog():
    """Use the shipped bundle when present, or generate from native rows in memory."""
    import UnityPy
    from tools.build_expansion import objects, package
    from expansion import return_gear

    patch = ROOT / "patch/Android/251"
    rev = int((patch / "0/bundle_version.txt").read_text().strip())
    server = {table: _csv(table) for table in ("Item", "Localize_EN")}
    tables = {}
    for name, keys in (("defaultdata.10birds", ("Item", "PlayerSkill")),
                       ("localize.en", ("Localize_EN",)),
                       ("inventorydata.10birds", ("Recipe", "Transcendence"))):
        env = UnityPy.load(str(patch / str(rev) / name)) if rev >= 45 else package(name)
        for key, obj in objects(env, keys).items():
            tables[key] = obj.read_typetree()["data"]
    if rev < 45:
        if any(int(row["Index"]) >= gear.BASE for row in server["Item"]):
            raise unittest.SkipTest("Requires an unbuilt catalog or Edition 45 and newer")
        gear.apply(tables, server)
        return_gear.apply(tables, server)
        f.apply(tables, server)
    else:
        recipes = json.loads((ROOT / "DB_Data/SystemData_Recipe.json").read_text())
        if recipes != tables["Recipe"]:
            raise AssertionError("Client and server promotion recipes differ")
    return tables, server


@unittest.skipUnless(find_spec("UnityPy"), "Requires UnityPy for the Android item catalog")
class ForgottenItems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tables, server = _catalog()
        cls.items = {r["Index"]: r for r in tables["Item"]}
        cls.rows = {int(r["Index"]): r for r in server["Item"]}
        cls.names = {r["Keyword"]: r for r in tables["Localize_EN"]}
        cls.export = {r["Keyword"]: r for r in server["Localize_EN"]}
        cls.recipes = {r["Index"]: r for r in tables["Recipe"]}
        cls.skills = {r["Type"]: r for r in tables["PlayerSkill"]}
        cls.caps = {r["Index"]: r["Level"] for r in tables["Transcendence"]}

    def test_lines_and_server_mirrors(self):
        starts = (3200006, 3200110, 3200211, 3200315, 3200401, 3200501,
                  3200601, 3200701, 3200801, 3200901, 3201016)
        self.assertEqual(f.EARLY, (starts[:2], starts[2:4], starts[4:10]))
        self.assertEqual(f.BREAKWATER, starts[-1])
        self.assertEqual(len(set(f.GROUPS)), len(starts))
        self.assertEqual(len(set(f.NAMES)), len(starts))
        reach = set()
        for line, start in enumerate(starts):
            route = ("175600_0", "175601_0", "175602_0", None)[
                0 if line < 2 else 1 if line < 4 else 2 if line < 10 else 3]
            expected = "Normal" if line < 4 else "OtherWorldly" if line < 10 else "Legendary"
            key = f.KEYS[line]
            self.assertEqual(self.names[key], self.export[key])
            self.assertEqual(self.names[key]["Name"], f.NAMES[line])
            self.assertTrue(self.names[key]["Contents"])
            for grade in range(start % 100, (start % 100 if start in (f.CLOAK, f.RING) else 30) + 1):
                uid = start - start % 100 + grade
                reach.add(uid)
                item, row = self.items[uid], self.rows[uid]
                self.assertEqual(item["Group"], f.GROUPS[line])
                self.assertEqual((item["Grade"], item["Localize"], item["Rarity"]), (grade, key, expected))
                self.assertEqual(item["Step"], (grade - 1) % 5 + 1)
                self.assertEqual(item["DropQuestIndex"], [route] if route else [])
                self.assertEqual(row["DropQuestIndex"], route or "0_0")
                self.assertEqual(row["Name"], f.NAMES[line])
                self.assertEqual(item["Lookup"]["Index"], uid)
                if item["Category"] != 2:
                    self.assertEqual(item["Ability"]["Index"], uid)
                    self.assertNotIn(item["Prefab"], ("", "None"))
                self.assertTrue(item["IconName"])
                for field in ("Group", "Grade", "Rarity", "Localize", "UpgradeIndex", "UpgradeExp",
                              "ComposeIndex", "TranscendenceIndex", "MinShardSlot", "MaxShardSlot"):
                    self.assertEqual(str(item[field]), row[field], (uid, field))
        self.assertEqual(len(reach), 242)
        for catalog in (self.items, self.rows):
            self.assertEqual(reach, {uid for uid in catalog if f.BASE <= uid < f.LIMIT})

    def test_promotions_stay_in_own_line_and_reach_max(self):
        for start in (f.FANG, f.HAMMER, f.GUARD, *f.ARMOR, f.BREAKWATER):
            uid = start
            while uid % 100 < 30:
                item = self.items[uid]
                if item["Grade"] % 5:
                    self.assertGreater(item["UpgradeExp"], 0)
                    self.assertEqual(item["UpgradeIndex"], uid + 1)
                    self.assertEqual(item["ComposeIndex"], 0)
                else:
                    self.assertEqual((item["UpgradeIndex"], item["Compose"]), (0, 2))
                    recipe = self.recipes[item["ComposeIndex"]]
                    self.assertEqual(recipe["ResultIndex"], uid + 1)
                    part = 3160000 if start == f.FANG else 3160001 if start == f.HAMMER else 3160002
                    units, wounds = {
                        "Normal": ({10:1, 15:2, 20:3, 25:5}, 1),
                        "OtherWorldly": ({10:1, 15:3, 20:6, 25:9}, 1),
                        "Legendary": ({20:9, 25:14}, 3),
                    }[item["Rarity"]]
                    expected = [] if item["Grade"] == 5 else [
                        dict(Index=part, Value=units[item["Grade"]]),
                        dict(Index=98758+item["Grade"]//5, Value=wounds)]
                    self.assertEqual(recipe["Materials"], expected)
                uid += 1
            cap = 40 if start in (f.FANG, f.HAMMER) else 60 if start == f.BREAKWATER else 50
            self.assertEqual(self.caps[self.items[uid]["TranscendenceIndex"]], cap)
            self.assertEqual((self.items[uid]["UpgradeIndex"], self.items[uid]["ComposeIndex"]), (0, 0))

    def test_native_slots_and_gifts(self):
        for j, kind in ((f.FANG, 1), (f.HAMMER, 4), (f.GUARD, 6), (f.BREAKWATER, 6),
                        (f.CLOAK, 105), (f.RING, 201)):
            item = self.items[j]
            self.assertEqual(item["Type"], kind)
            self.assertIn("%", self.names[item["Localize"]]["Tooltip"])
        self.assertEqual(self.items[f.FANG]["Ability"]["ElementType"], 1)
        self.assertGreater(gear._raw(self.items[f.FANG])["ElementPower"], 0)
        for origin in (f.GUARD, f.BREAKWATER):
            for j in range(origin, origin // 100 * 100 + 31):
                shield = self.items[j]
                self.assertEqual(shield["Ability"]["GuardLevel"], 5)
                self.assertEqual(shield["Ability"]["AbnormalType"], -1)
                self.assertEqual(shield["Lookup"]["BonusAbnormalPower"], 0)
        for j in (f.CLOAK, f.RING):
            self.assertEqual(self.items[j]["ComposeIndex"], 0)
            self.assertEqual(self.items[j]["UpgradeIndex"], 0)
        cloak = self.items[f.CLOAK]
        skills = {}
        for point in cloak["Lookup"]["SkillPoints"]:
            kind = point["Type"]
            if kind >= 0:
                native = self.skills[kind]
                skills[native["IconName"]] = point["Value"] * native["Ability"]["SkillValues"][kind]
        self.assertEqual(skills, {"AddWindResist": 300, "AddRecoveryST": 500})

    def test_plate_tradeoff_and_set_recognition(self):
        for slot, start in enumerate(f.ARMOR):
            for offset in range(30):
                piece = self.items[start + offset]
                self.assertEqual(piece["Type"], 100 + slot)
                self.assertEqual(int(piece["Localize"]) - slot, 3205000)
                raw = gear._raw(piece)
                native = gear._raw(self.items[56400 + 5000 * slot + offset])
                self.assertGreater(raw["DefensePower"], native["DefensePower"])
                for field in ("WindResist", "ElectronicResist", "FireResist", "DarknessResist"):
                    self.assertLess(raw[field], native[field])
