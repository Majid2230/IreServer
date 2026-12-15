#!/usr/bin/env python3
"""Read-only 2.5.1 patch audit using the supplied APK and loopback HTTP service.

Build dependencies: UnityPy==1.25.2 and dnfile. This checks data, paths and
serialized references. A successful audit is separate from an Android playtest.
"""
import argparse
import csv
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import dnfile
import UnityPy

from build_local_patch import BASE, ROOT, SOLO_STRINGS, metadata, objects
from local_tables import load_rules
from local_offers import audit_descriptions
from collection_routes import PORTRAITS
sys.path.insert(0, str(ROOT))
from client_check import CORE, MODES, unity_header


def check(value, message):
    if not value:
        raise ValueError(message)


def download(port, name):
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request("GET", "/patch/Android/251/" + name)
        r = connection.getresponse()
        check(r.status == 200, f"{name} returned HTTP {r.status}")
        return r.read()
    finally:
        connection.close()


def audit(apk, port):
    meta = metadata(apk)
    with ZipFile(apk) as z:
        assembly = z.read("assets/bin/Data/Managed/Assembly-CSharp.dll")
    dotnet = dnfile.dnPE(data=assembly, clr_lazy_load=True)
    fields = {str(t.TypeName): [str(x.row.Name) for x in t.FieldList
                               if x.row.Flags.fdPublic and not x.row.Flags.fdStatic]
              for t in dotnet.net.mdtables.TypeDef
              if str(t.TypeNamespace) == "Ire" and str(t.TypeName).startswith("SData")}
    revision = download(port, "bundle_version.txt").decode("ascii")
    check(revision.isdecimal(), "non-numeric revision")
    report = dict(build=251, revision=revision, bundles=[], checked_scripts=0, field_notes=[])
    tables = {}
    for filename in CORE + MODES:
        raw = download(port, revision + "/" + filename)
        check(unity_header(raw[:128], len(raw)), f"{filename} header")
        env = UnityPy.load(raw)
        check(env.file.version_engine == "5.3.7p4", f"{filename} engine")
        bundle = objects(env, "AssetBundle")[0].read_typetree()
        paths = {(Path(path).stem.lower(), ptr["asset"]["m_PathID"]) for path, ptr in bundle["m_Container"]}
        entry = dict(name=filename, sha256=hashlib.sha256(raw).hexdigest(), tables={})
        if filename == "defaultdata.10birds":
            config, = (o for o in objects(env, "TextAsset") if o.peek_name() == "Config")
            flags = json.loads(config.read_typetree()["m_Script"])
            check(flags["arena"] is False and all(flags[x] for x in (
                "salvation", "despair", "guild", "bloodmemory")), "solo menu settings")
            report["arena_enabled"] = flags["arena"]
        for obj in objects(env, "MonoBehaviour"):
            r = obj.read_typetree()
            check((r["m_Name"].lower(), obj.path_id) in paths, f"{filename} object missing from directory")
            script = obj.assets_file.objects[r["m_Script"]["m_PathID"]].read_typetree()
            key = script["m_ClassName"].removeprefix("SystemData_")
            expected = meta[key]
            for attr in ["m_AssemblyName", "m_Namespace", "m_ClassName", "m_PropertiesHash"]:
                check(script[attr] == expected[attr], f"{filename} {key} {attr}")
            check(bytes(expected["m_PropertiesHash"].values()) == obj.serialized_type.old_type_hash,
                  f"{filename} {key} type hash")
            check(key not in tables and r["data"], f"{key} missing rows or duplicate")
            tables[key] = r["data"]
            entry["tables"][key] = len(r["data"])
            report["checked_scripts"] += 1
            tree = next(n for n in obj.serialized_type.node.m_Children if n.m_Name == "data")
            declared = fields[tree.m_Type]
            actual = list(r["data"][0])
            if key == "Policy" and declared == ["Index", "Date"] and actual == ["Index"]:
                report["field_notes"].append("Policy contains the local index only. DateTime is not serialized.")
            elif actual != declared:
                report["field_notes"].append(f"{key} serialization differs from public fields: "
                    + ", ".join(sorted(set(actual) ^ set(declared)) or ["order"]))
        report["bundles"].append(entry)
    items = {r["Index"]: r for r in tables["Item"]}
    # Client rank labels omit the material argument if the league pays none.
    # Check the actual Unity strings against the exact argument counts.
    strings = {r["Keyword"]: r["Contents"] for r in tables["Localize"]}
    if int(revision) >= 3:
        check(items[96002]["BuyPrice"] == 0, "Hunt retry requires extra shards")
        report["hunt_client_minimum"] = items[96002]["BuyPrice"]
        for key, (_, text) in SOLO_STRINGS.items():
            check(strings[key] == text, f"offline message {key}")
        check(all(not any(r[lang] for lang in ("KR", "EN", "JP"))
                  for r in tables["InGameGuide"]), "offline guide links")
        quests = {(r["Index"], r["QuestLevel"]): r for r in tables["Quest"]}
        dungeons = {r["Index"]: r for r in tables["Dungeon"]}
        grouped = int(revision) >= 4
        if grouped:
            check(len(tables["Dungeon"]) == 3 and dungeons.keys() == PORTRAITS.keys(), "Expansion cards")
            for group, portrait in PORTRAITS.items():
                card = dungeons[group]
                check(card["Tab"] == 1 and card["TitleImage"] == portrait, f"card portrait {group}")
                check(card["QuestIndex"] == list(range(group+1, group+4)), f"scene queue {group}")
                check(card["OpenGem"] == 50 and card["WaitingTimeForFreePlay"] == 3600, "entry terms")
            report["expansion"] = {str(k): r["QuestIndex"] for k, r in dungeons.items()}
        scene_matches = 0
        max_grade = (max(r["Level"] for r in tables["Player"]) - 1) // 6 + 1
        routes = {"campaign": 0, "rift": 0, "dungeon": 0}
        for item in items.values():
            for token in item["DropQuestIndex"]:
                index, difficulty = map(int, token.split("_"))
                q = quests[index, difficulty or 1]
                kind = {0: "campaign", 3: "rift", 9: "dungeon"}[q["QuestType"]]
                routes[kind] += 1
                if kind == "dungeon":
                    check(index in dungeons and difficulty == 0, f"missing dungeon shortcut {token}")
                    matches = sum(any(item["Index"] in quests[scene, level]["DropItems"]
                                      for level in range(1, max_grade + 1))
                                  for scene in dungeons[index]["QuestIndex"])
                    check(matches, f"unavailable dungeon item {token}")
                    scene_matches += matches
                else:
                    check(item["Index"] in q["DropItems"], f"wrong item route {token}")
        check(routes == {"campaign": 1874, "rift": 215, "dungeon": 160 if grouped else 480}, "incomplete collection routes")
        check(scene_matches == 480, "incomplete Expansion scene matches")
        report["expansion_scene_matches"] = scene_matches
        report["collection_routes"] = routes
    expected = load_rules("leagues")["leagues"]()
    for key, prefix in (("DespairRank", "DESPAIR"), ("CorruptHunt", "")):
        check(tables[key] == expected, f"{key} prizes differ from server")
        for row in tables[key]:
            for group in range(1, 7):
                label = strings[f"{prefix}REWARDGROUP{group}"]
                count = 3 if row[f"PeroniaRewardGroup{group}"] else 2
                check(set(re.findall(r"\{(\d+)\}", label)) == set(map(str, range(count))),
                      f"{key} rank label {group}")
    packages = {r["Index"]: r for r in tables["Package"]}
    package_id = load_rules("despair_prizes")["package_id"]
    league_count = 8 if int(revision) >= 46 else 5
    if int(revision) >= 5:
        # The result screen takes the first higher Name in the same league.
        for league in range(1, league_count + 1):
            floors = [(r["Name"], r["QuestIndex"]) for r in tables["Despair"]
                      if r["QuestLevel"] == league]
            check(floors == [(i, 270000+i) for i in range(1, 51)], f"Despair league {league} floors")
        # DespairUIMgr selects a floor's league by its position in the array.
        check([(r["Name"], r["QuestLevel"]) for r in tables["Despair"]] == [
            (floor, league) for floor in range(1, 51) for league in range(1, league_count + 1)
        ], "Bridge floor or league order")
        report["despair_floors"] = len(tables["Despair"])
    awards = set()
    for row in tables["Despair"]:
        package = package_id(row["QuestIndex"], row["QuestLevel"])
        check(row["RewardItemIndex"] == package and row["RewardItemAmount"] == int(bool(package)),
              "Despair milestone")
        if package:
            item = packages[package]
            check(item["ItemIndex"] in items and item["RewardAmount"] > 0, f"package {package}")
            awards.add(package)
    check(len(awards) == league_count * 10, "missing Despair prizes")
    report["despair_packages"] = len(awards)
    recipes = {r["Index"]: r for r in tables["Recipe"]}
    check(len(recipes) == len(tables["Recipe"]), "duplicate recipe ID")
    for key in ("ComposeIndex", "BonusReset"):
        needed = {r[key] for r in items.values() if r[key] > 0}
        check(needed <= recipes.keys(), f"orphan {key}")
    for recipe in recipes.values():
        check(recipe["ResultIndex"] in items and recipe["ResultCount"] > 0, f"recipe {recipe['Index']}")
        check(all(m["Index"] in items and m["Value"] > 0 for m in recipe["Materials"]), "recipe input")
    groups = {(r["Group"], r["Category"], r["Grade"]) for r in items.values()}
    for book in tables["Collection"]:
        check(all((g, book["Category"], book["InfoGrade"]) in groups for g in book["CollectItemGroup"]),
              f"broken collection {book['Index']}")
    if int(revision) >= 8:
        memories = tables["BloodMemory"]
        check(len(memories) == 10, "memory count")
        for row in memories:
            check(row["WinnerReward"] == 97200 and row["WinnerReward"] in items, "memory winner")
            for group in range(1, 4):
                key = f"RankGroup{group}Reward"
                check(row[key+"Type"] == 4 and row[key+"Index"] == row["WinnerReward"]
                      and row[key+"Amount"] == row[f"GuildFameRewardGroup{group+1}"] == 0,
                      f"memory rank label {row['Index']} group {group}")
        report["solo_memory_rank_labels"] = len(memories) * 3
    for row in tables["BloodMemory"]:
        check(sum(1 for x in items.values() if x["Group"] == row["ItemGroup"]) == 6, "memory equipment")
    with (ROOT / "DB_Data/SystemData_PremiumShop.csv").open(encoding="utf-8-sig", newline="") as f:
        products = {int(r["Index"]) for r in csv.DictReader(f) if r["BuyType"] == "Pay"}
    shop = {r["Index"]: r for r in tables["PremiumShop"]}
    check(len(products) == 92 and not any(r["BuyType"] == 3 for r in shop.values()), "billing products")
    for idx in products:
        r = shop[idx]
        check(r["BuyType"] == 1 and r["BuyPrice"] == r["EventBuyPrice"] == 0 and r["Sell"] == 1,
              f"paid product {idx} is not a free local offer")
    report["local_offers"] = len(products)
    if int(revision) >= 7:
        raids = tables["GuildRaid"]
        check(len(raids) == 3 and all(r["LimitBattleCount"] == r["LimitHelpChance"] == 15
                                      and r["TotalHealthPoint"] == 100000 for r in raids),
              "solo guild raid attempts")
        check("15 attempts" in strings["SUMMONGUILDMEMBER"]
              and strings["SUMMONGUILDMEMBERCOUNT"] == "NPC helpers {0} / 2", "raid labels")
        report["solo_raid_attempts"] = raids[0]["LimitBattleCount"]
    if int(revision) >= 6:
        by_key = {r["Keyword"]: r for r in tables["Localize"]}
        report["local_offer_labels"] = audit_descriptions(by_key, shop, tables["Package"])
    report["collection_books"] = len({r["Index"] for r in tables["Collection"]})
    for locale in "kr de es fr it pt br ru th vn cs ct jp".split():
        data = download(port, revision + "/localize." + locale)
        env = UnityPy.load(data)
        fallbacks = objects(env, "AssetBundle")[0].read_typetree()["m_Container"]
        check(any(Path(path).stem == "systemdata_localize_" + locale for path, _ in fallbacks), locale)
    report["fallback_languages"] = 13
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--port", type=int, default=8080)
    result = audit(**vars(parser.parse_args()))
    print(json.dumps(result, indent=2))
