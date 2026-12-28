"""Validate Android Expansion shortcuts against the unmodified source catalogs."""
from collections import Counter
import csv
from importlib.util import find_spec
import unittest

from replay import ROOT
from scripts.collection_routes import repair_routes, group_dungeons


SCENES = (215001, 215002, 215003, 215011, 215012, 215013, 215021, 215022, 215023)
HEADINGS = {"215000_0": 60, "215010_0": 60, "215020_0": 56}


def rows(table):
    path = ROOT / "DB_Data" / f"SystemData_{table}.csv"
    if table == "Dungeon":
        path = ROOT / "DaungenFiles/SystemData_Dungeon/Assets/TextAssets/SystemData_Dungeon.txt"
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def source_tables():
    # Check both the repaired offline export and the untouched input bundle.
    return {
        "Item": [dict(Index=int(r["Index"]), DropQuestIndex=r["DropQuestIndex"].split(","))
                 for r in rows("Item")],
        "Dungeon": [dict(Index=int(r["Index"]), QuestIndex=[int(r["QuestIndex"])])
                    for r in rows("Dungeon")],
        "Quest": [dict(Index=int(r["Index"]), QuestType=9, QuestLevel=int(r["QuestLevel"]),
                       Scene=r["Scene"], DropItems=list(map(int, r["DropItems"].split(","))))
                  for r in rows("Quest") if r["QuestType"] == "Dungeon"],
        "Player": [dict(Level=int(r["Level"])) for r in rows("Player")],
    }


class CollectionRoutes(unittest.TestCase):
    def check_expansion(self, tables, repaired=False):
        original = {row["Index"]: list(row["DropQuestIndex"]) for row in tables["Item"]}
        counts = Counter(ref for refs in original.values() for ref in refs if ref.startswith("2150"))
        self.assertEqual(counts, dict(HEADINGS, **{"215020_0":40}) if repaired else HEADINGS)
        if repaired:
            self.assertEqual(original[51200], ["215010_0"])
            self.assertEqual(original[50200], ["215000_0"])
        cap=max(r["Level"] for r in tables["Player"])
        self.assertIn(cap,(90,120,150))
        self.assertEqual(sorted(r["Index"] for r in tables["Dungeon"]), list(SCENES))
        by_scene = {(q["Index"], q["QuestLevel"]): q for q in tables["Quest"] if q["QuestType"] == 9}
        eligible = {}
        for index in SCENES:
            # Every playable grade/scene exists, including the final grade.
            quests = [by_scene[index, grade] for grade in range(1, (23 if cap==150 else cap//6)+1)]
            self.assertTrue(all(q["Scene"] and q["Scene"] != "None" for q in quests))
            eligible[index] = {i for q in quests for i in q["DropItems"] if i}

        self.assertEqual(repair_routes(tables), 480)
        routes = {row["Index"]: list(row["DropQuestIndex"]) for row in tables["Item"]}
        installed = Counter()
        stale = set()
        for item, refs in original.items():
            expected = []
            for ref in refs:
                if ref not in HEADINGS:
                    expected.append(ref)
                    continue
                base = int(ref.split("_")[0])
                valid = [f"{i}_0" for i in range(base+1, base+4) if item in eligible[i]]
                if not valid:
                    stale.add(item)
                installed.update(valid)
                expected.extend(valid)
            self.assertEqual(routes[item], expected, item)
            self.assertFalse(HEADINGS.keys() & set(routes[item]))
        self.assertEqual(stale, set() if repaired else
                         {base + offset for base in range(55000, 55200, 50) for offset in (0, 5, 10, 15)})
        self.assertEqual(installed, {f"{i}_0": 60 if i < 215020 else 40 for i in SCENES})
        self.assertEqual(repair_routes(tables), 0)
        self.assertEqual({r["Index"]: r["DropQuestIndex"] for r in tables["Item"]}, routes)

    def test_all_original_group_references_and_valid_scene_links(self):
        self.check_expansion(source_tables(), repaired=True)
        # The optional patch-builder environment can read the shipped bundles
        # directly. Never generate or write a game asset here.
        if find_spec("UnityPy"):
            import UnityPy
            tables = {}
            for version, name in ((251, "defaultdata"), (250, "dungeon")):
                path = ROOT / f"Bundles/Android/{version}/{version}/{name}.10birds"
                for obj in UnityPy.load(str(path)).objects:
                    if obj.type.name == "MonoBehaviour":
                        key = obj.peek_name().split("_", 1)[1].capitalize()
                        if key in {"Item", "Dungeon", "Quest", "Player"}:
                            tables[key] = obj.read_typetree()["data"]
            self.check_expansion(tables)

    def test_three_expansion_cards_cover_every_playable_scene(self):
        tables = source_tables()
        for row in tables["Dungeon"]:
            row.update(Tab=1, OpenGem=50, WaitingTimeForFreePlay=3600, Exp=250, Gold=660)
        self.assertEqual(group_dungeons(tables), (480, 160))
        self.assertEqual([d["Index"] for d in tables["Dungeon"]], [215000, 215010, 215020])
        self.assertEqual([d["Tab"] for d in tables["Dungeon"]], [1, 1, 1])
        self.assertEqual([d["TitleImage"] for d in tables["Dungeon"]],
                         [name + "_DungeonBoss_01" for name in ("Morgan", "Samurai", "Rector")])
        self.assertEqual(tuple(i for d in tables["Dungeon"] for i in d["QuestIndex"]), SCENES)
        links = Counter(ref for item in tables["Item"] for ref in item["DropQuestIndex"]
                        if ref.startswith("2150"))
        self.assertEqual(links, {"215000_0": 60, "215010_0": 60, "215020_0": 40})

    def test_exclude_missing_scenes_and_inaccessible_grades(self):
        item = dict(Index=50000, DropQuestIndex=["20001_1", "215000_0", "215000_0", "20002_2"])
        tables = source_tables()
        tables["Item"] = [item]
        tables["Player"] = tables["Player"][:90]
        # An item confined to grade 16 cannot be found even by a level 90
        # player. Missing scenes and duplicate group links must not leak in.
        for q in tables["Quest"]:
            if q["Index"] == 215001:
                q["DropItems"] = [50000] if q["QuestLevel"] == 16 else []
            if q["Index"] == 215002:
                q["Scene"] = "None"
        self.assertEqual(repair_routes(tables), 1)
        self.assertEqual(item["DropQuestIndex"], ["20001_1", "215003_0", "20002_2"])
