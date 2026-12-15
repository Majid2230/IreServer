"""Expansion combat checks. Run with unittest on the staged or expanded server.

Optional deep checks:
  IRE_BOSS_AUDIT_DIR=<directory with ire-audit and design-combat> \
    python -m unittest discover -s tests -p test_exp_bosses.py
"""
import csv
from copy import deepcopy
from collections import Counter
import json
import math
import os
from pathlib import Path
import re
import unittest

from expansion import bosses

ROOT = Path(__file__).resolve().parents[1]
PROFILES = bosses.RIFTS + bosses.WORLDS
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
FIELDS = ("AttackPower", "ElementPower", "AbnormalPower", "DefensePower", "CriticalRate", "Stability", "Force",
          "FireResist", "WindResist", "ElectronicResist", "DarknessResist")
DIRECT = ("Level", "MaxHP", "GroggyResist", "StunResist", "PoisonResist",
          "ExplosionResist", "WeakResist")


def records(key):
    with (ROOT / "DB_Data" / ("SystemData_" + key + ".csv")).open(encoding="utf-8-sig") as fd:
        return list(csv.DictReader(fd))


def score_rows():
    src = (ROOT / "expansion" / "BossDance.cs").read_text()
    return re.findall(
        r'new Score\((0x[0-9a-f]+),\s*Route\.(\w+),\s*(-?1),\s*Shape\.(\w+),'
        r'\s*Shape\.(\w+),\s*"([AB1-6]+)",\s*"([AB1-6]+)",\s*"([AB1-6]+)"\)', src)


def make_unity_fixture(row):
    """Represent the nested Unity ability layout even in server-only CI."""
    u = {k: row[k] for k in ("Name", "Resource", "Icon", "Localize", "Group")}
    for k in ("Index",) + DIRECT:
        u[k] = int(row[k])
    u["Ability"] = {k: (int if k in ("Force", "Stability", "CriticalRate") else float)(row[k]) for k in FIELDS}
    u["ElementType"] = bosses._ELEMENTS[row["ElementType"]]
    u["AbnormalType"] = bosses._AILMENTS[row["AbnormalType"]]
    return u


def budget(row, defense_field):
    """Raw hero DPS required in one channel, level 90, under a 600s timer."""
    r = float(row[defense_field])
    reduction = r * 1.06 / (102.5 * 90 + r + 310)
    return float(row["MaxHP"]) / (600 * (1 - max(.1, min(.95, reduction))))


class ExpansionBosses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.csv = records("Monster")
        cls.original = [row for row in cls.csv if not 181000 <= int(row["Index"]) < 182000]
        cls.client = [make_unity_fixture(row) for row in cls.original]
        tables = {"Monster": list(cls.client), "Localize_EN": []}
        server = {"Monster": list(cls.original), "Localize_EN": []}
        detached = deepcopy((tables["Monster"], server["Monster"]))
        bosses.apply(tables, server)
        cls.before = detached
        cls.generated = {int(v["Index"]): v for v in server["Monster"][len(cls.original):]}
        cls.rendered = {v["Index"]: v for v in tables["Monster"][len(cls.client):]}
        cls.server = server
        cls.tables = tables

    def test_generation_exact(self):
        self.assertEqual(len(self.generated), 61)
        self.assertEqual(self.generated.keys(), self.rendered.keys())
        self.assertEqual((self.client, self.original), self.before)
        self.assertEqual(self.server["Localize_EN"], self.tables["Localize_EN"])
        names = {r["Keyword"]: r["Name"] for r in self.tables["Localize_EN"]}
        self.assertEqual(len(set(names.values())), 19)
        self.assertEqual(len(names), 61)
        for index, row in self.generated.items():
            client = self.rendered[index]
            self.assertIn(client["Localize"], names)
            self.assertEqual(row["Localize"], str(index))
            self.assertEqual(client["Name"], row["Name"])
            self.assertEqual(client["Resource"], row["Resource"])
            self.assertEqual(client["ElementType"], bosses._ELEMENTS[row["ElementType"]])
            self.assertEqual(client["AbnormalType"], bosses._AILMENTS[row["AbnormalType"]])
            self.assertEqual(set(client), set(self.client[0]))
            for k in FIELDS:
                self.assertEqual(client["Ability"][k], float(row[k]))
            for k in DIRECT:
                self.assertEqual(client[k], int(row[k]))
            self.assertTrue(all(isinstance(v, str) for v in row.values()))

    def test_collision_is_atomic(self):
        with self.assertRaises(ValueError):
            bosses.apply(self.tables, self.server)
        self.assertEqual(len(self.tables["Localize_EN"]), 61)
        self.assertEqual(len(self.server["Monster"]), len(self.original)+61)

    def test_lookup_and_bounds(self):
        with self.assertRaises(ValueError):
            bosses.rift(3, 0)
        with self.assertRaises(ValueError):
            bosses.rift(6, 5)
        with self.assertRaises(ValueError):
            bosses.world(-1, 1)
        with self.assertRaises(ValueError):
            bosses.world(0, 16)
        with self.assertRaises(ValueError):
            bosses.world_level(2, 0)
        self.assertEqual(bosses.rift(6, 4)[0], 181014)
        self.assertEqual(bosses.world(2, 15)[0], 181155)

    def test_rift_uniqueness_curves_and_routes(self):
        card_ids = {int(x["Index"]) for x in records("Crack")}
        spawn = Counter((x["Resource"], x["Level"]) for x in self.server["Monster"])
        prev = 0
        for depth in (4, 5, 6):
            models, low, high = set(), [], []
            for slot in range(5):
                index, name, description, scene = bosses.rift(depth, slot)
                row = self.generated[index]
                models.add(row["Resource"])
                self.assertIn(scene, card_ids)
                self.assertNotEqual(scene, 175103)
                self.assertEqual(spawn[row["Resource"], row["Level"]], 1)
                self.assertEqual(int(row["Level"]), bosses.rift_level(depth, slot))
                self.assertGreater(len(description), 25)
                group = [row]
                if index == bosses.CROWN:
                    self.assertEqual(name, "The Empty Throne")
                    group.append(self.generated[bosses.VEIL])
                else:
                    self.assertIn(name, {r["Name"] for r in self.tables["Localize_EN"]})
                # Rate a two-body fight as a room. Both must fall before time runs out.
                ratings = [sum(budget(member, k) for member in group) for k in bosses._RESIST.values()]
                self.assertTrue(all(math.isfinite(x) for x in ratings))
                low.append(min(ratings))
                high.append(max(ratings))
                self.assertLess(max(ratings) / min(ratings), 5)
            self.assertEqual(len(models), 5)
            self.assertGreater(min(low), prev)
            self.assertLess(max(high), 28000)
            prev = max(low)

    def test_throne_two_independent_wardens(self):
        names = {r["Keyword"]: r["Name"] for r in self.tables["Localize_EN"]}
        self.assertEqual([names["181012"], names["181018"]], ["Crown","Veil"])
        crown, veil = self.rendered[181012], self.rendered[181018]
        self.assertNotEqual(crown["Resource"], veil["Resource"])
        self.assertEqual(crown["Level"], veil["Level"])
        self.assertEqual(crown["MaxHP"] + veil["MaxHP"], 1556000)
        self.assertGreater(crown["MaxHP"], veil["MaxHP"])
        self.assertGreater(crown["GroggyResist"], veil["GroggyResist"])
        self.assertGreater(crown["Ability"]["Stability"], veil["Ability"]["Stability"])
        self.assertEqual(bosses.counters(crown), (["DARKNESSELEMENTAL","POISONABNORMAL"], ["DEFENSEPOWER"]))
        self.assertEqual(bosses.counters(veil), (["ELECTRONICELEMENTAL","STUNABNORMAL"], ["DARKNESSRESIST"]))
        for a,high,sturdy in ((crown,"ElectronicResist","Stun"),(veil,"DarknessResist","Poison")):
            self.assertEqual(max(bosses._RESIST.values(), key=a["Ability"].get), high)
            self.assertEqual(max(bosses._AILMENTS.keys()-{"None"},key=lambda k:a[k+"Resist"]), sturdy)

    def test_world_no_stat_cliffs(self):
        for slot, template in enumerate((176000,176030,176040)):
            prior = None
            for grade in range(1, 16):
                actor, name, description, scene = bosses.world(slot, grade)
                row = self.generated[actor]
                self.assertEqual(scene, template)
                self.assertEqual(int(row["Level"]), bosses.world_level(slot, grade))
                if prior:
                    self.assertEqual(row["Resource"], prior["Resource"])
                    for key in ("MaxHP", "AttackPower", "Stability", "GroggyResist"):
                        self.assertTrue(1 < int(row[key]) / int(prior[key]) < 1.06)
                    for key in bosses._RESIST.values():
                        self.assertTrue(1 < budget(row, key) / budget(prior, key) < 1.1)
                prior = row

    @unittest.skipUnless((ROOT / "expansion" / "BossDance.cs").is_file(), "Android source only")
    def test_unique_combat_scores(self):
        scores = score_rows()
        self.assertEqual(len(scores), len(PROFILES))
        self.assertEqual(len({r[0] for r in scores}), len(scores))
        self.assertEqual(len({(e.model, r[1:]) for e, r in zip(PROFILES, scores)}), len(scores))
        self.assertEqual(len({r[1] for r in scores}), 8)
        self.assertEqual(len({x for r in scores for x in r[3:5]}), 8)
        self.assertTrue(all(1 <= len(chain) <= 5 for r in scores for chain in r[5:]))

    @unittest.skipUnless(AUDIT, "Set IRE_BOSS_AUDIT_DIR to verify supplied OBB and APK data")
    def test_extracted_client_animations_and_tables(self):
        base = Path(AUDIT)
        data = json.loads((base / "ire-audit/tables.json").read_text())
        trees = json.loads((base / "design-combat/trees.json").read_text())
        templates = {k: data["systemdata_"+k.lower()] for k in ("Monster", "Localize_EN")}
        server = {"Monster": self.original[:], "Localize_EN": []}
        bosses.apply(templates, server)
        self.assertEqual(self.server, server)
        with (base / "design-combat/boss-event-links.csv").open(encoding="utf-8-sig") as fd:
            links = {row["Resource"]:row for row in csv.DictReader(fd)}
        original = {row["Index"]: row for row in templates["Monster"]}
        for encounter, score in zip(PROFILES, score_rows()):
            src = original[encounter.model]
            link = links[src["Resource"]]
            self.assertEqual(link["ActionKey"], src["Name"])
            self.assertEqual(link["MissingNames"], "0")
            chains = set()
            for row in trees[src["Resource"]]:
                if row["task"] != "BM_Attack" or row["BooleanNodeDataDisabled"]:
                    continue
                keys = [row["Commandcommand_"+str(k)] for k in range(1,6)]
                chains.add("".join(k.replace("Attack1", "A").replace("Attack2", "B").replace("Skill","")
                                   for k in keys if k != "None"))
            for command in score[5:]:
                self.assertIn(command, chains, encounter.name)


if __name__ == "__main__":
    unittest.main()

