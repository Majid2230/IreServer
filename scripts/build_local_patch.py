#!/usr/bin/env python3
"""Regenerate the local Unity 5.3 data bundles, without editing the Android app.

From the repository root, with UnityPy==1.25.2 installed in a build-only venv:
python scripts/build_local_patch.py path/to/com.tenbirds.ire.apk
The APK supplies the actual Unity MonoScript identities. Ire_Game.zip supplies
field types, and the repository provides the Unity 5.3.7p4 bundle templates.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid
from zipfile import ZipFile

import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from local_tables import load
from local_offers import update_descriptions
from collection_routes import group_dungeons

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "Bundles/Android/251/251"
OUT = ROOT / "patch/Android/251/8"
GROUPS = {
    "attendance": ["AttendanceEvent"],
    "inventorydata": ["Transcendence", "BonusPassiveUpgrade", "Recipe", "PresetSlot", "InventorySlot"],
    "collectionbooks": ["Collection"],
    "dungeon": ["Dungeon"],
    "despair": ["Despair", "DespairRank"],
    "arenadata": ["Arena"],
    "salvation": ["CorruptHunt"],
    "bloodmemory": ["BloodMemory"],
    "guild": ["GuildLevel", "GuildMemberLimit", "GuildRank", "GuildRaid", "GuildRaidReward"],
    "policy": ["Policy"],
}


def objects(env, kind):
    return [o for o in env.objects if o.type.name == kind]


def metadata(apk):
    with ZipFile(apk) as z:
        env = UnityPy.load(z.read("assets/bin/Data/globalgamemanagers.assets"))
    return {r["m_ClassName"].removeprefix("SystemData_"): r for o in objects(env, "MonoScript")
            if (r := o.read_typetree())["m_Namespace"] == "Ire" and r["m_ClassName"].startswith("SystemData_")}


def schema(z, key):
    name = "SData" + ("Attendance" if key == "AttendanceEvent" else key)
    paths = {n.lower(): n for n in z.namelist()}
    cs = z.read(paths[f"ire_dll/{name}.cs".lower()]).decode("utf-8-sig")
    fields = re.findall(r"public\s+([\w.\[\]]+)\s+(\w+)\s*;", cs.split("public class Material")[0].split("public struct Material")[0])
    # System.DateTime is not a Unity serialized primitive. UpdateGUI consumes Index only.
    return name, [(kind, field) for kind, field in fields if kind != "DateTime"]


def copy_node(source, **kw):
    values = source.to_dict()
    values["m_Children"] = [copy_node(c) for c in source.m_Children]
    values.update(kw)
    return TypeTreeNode(**values)


def field(parent, name):
    return next(c for c in parent.m_Children if c.m_Name == name)


def prototypes():
    result = {}
    for fname, name in [("defaultdata", "Quest"), ("inventorydata", "Recipe")]:
        env = UnityPy.load(str(BASE / (fname + ".10birds")))
        script = next(o for o in objects(env, "MonoBehaviour") if o.peek_name() == "SystemData_" + name)
        tree = script.serialized_type.node
        data = field(tree, "data")
        row = data.m_Children[0].m_Children[1]
        if name == "Quest":
            result.update(data=data, csv=field(tree, "csv"), int=field(row, "Index"),
                          string=field(row, "Scene"), bool=field(row, "EnableAutoFight"))
            result.update({"int[]": field(row, "Monsters"), "string[]": field(row, "RecommendAttack")})
        else:
            result["Material"] = field(row, "Materials")
    return result


def shape(tree, proto, name, layout):
    # Preserve the base ScriptableObject header. All matching original data
    # bundles include an editor CSV pointer before the runtime array.
    data = copy_node(proto["data"], m_Type=name)
    array = data.m_Children[0]
    row = array.m_Children[1]
    cols = []
    for kind, key in layout:
        if kind.endswith(".Material[]"):
            col = copy_node(proto["Material"], m_Name=key)
            if name == "SDataBonusPassiveUpgrade":
                field(col.m_Children[0].m_Children[1], "Value").m_Name = "Amount"
        else:
            if kind not in proto and kind not in {
                "SkillType", "RecipeType", "MatchType", "SalvationLeagueType", "ItemCategory", "RewardType"
            }:
                raise ValueError((name, key, kind))
            col = copy_node(proto.get(kind, proto["int"]), m_Name=key)
        cols.append(col)
    row.m_Children = cols
    row.m_ByteSize = -1 if any(c.m_ByteSize == -1 for c in cols) else sum(c.m_ByteSize for c in cols)
    flag = 34816 if any(c.m_MetaFlag & 0xc000 for c in cols) else 2048
    for node in (data, array, row):
        node.m_MetaFlag = flag
    tree.m_Children = tree.m_Children[:4] + [copy_node(proto["csv"]), data]
    for i, node in enumerate(tree.traverse()):
        node.m_Index = i


def install(obj, script, key, rows, meta, proto, sources):
    name, fields = schema(sources, key)
    for r in rows:
        expected = {k for _, k in fields}
        if set(r) != expected:
            raise ValueError((name, "field difference", expected ^ set(r)))
    old = obj.read_typetree()
    old.update(m_Name="SystemData_" + key, data=rows)
    old.setdefault("csv", {"m_FileID": 0, "m_PathID": 0})
    st = obj.serialized_type
    shape(st.node, proto, name, fields)
    if script.peek_name() != old["m_Name"]:
        # Editor GUIDs for absent bundles were never supplied. Allocate a
        # deterministic local identifier, leaving existing GUIDs alone.
        st.script_id = uuid.uuid5(uuid.NAMESPACE_URL, "ire-local/" + old["m_Name"]).bytes
    script.save_typetree(meta[key])
    st.old_type_hash = bytes(meta[key]["m_PropertiesHash"].values())
    obj.save_typetree(old)


def assemble(name, keys, tables, meta, proto, sources):
    env = UnityPy.load(str(BASE / "inventorydata.10birds"))
    sf = next(iter(env.file.files.values()))
    asset = objects(env, "AssetBundle")[0]
    header = asset.read_typetree()
    header.update(m_Name=name + ".10birds", m_AssetBundleName=name + ".10birds",
                  m_Container=[], m_PreloadTable=[])
    used = {asset.path_id}
    ids = []
    for obj, key in zip(sorted(objects(env, "MonoBehaviour"), key=lambda o: -o.type_id), keys, strict=False):
        ref = obj.read_typetree()["m_Script"]
        script = sf.objects[ref["m_PathID"]]
        ids.append(sf.script_types[obj.serialized_type.script_type_index])
        assert ids[-1].local_identifier_in_file == script.path_id
        obj.serialized_type.script_type_index = len(ids)-1
        install(obj, script, key, tables[key], meta, proto, sources)
        used.update((obj.path_id, script.path_id))
        path = f"assets/bm_root/systemdata/asset/systemdata_{key.lower()}.asset"
        ptr = {"m_FileID": 0, "m_PathID": obj.path_id}
        header["m_Container"].append((path, {"preloadIndex": len(header["m_PreloadTable"]),
                                              "preloadSize": 2, "asset": ptr}))
        header["m_PreloadTable"].extend([ref, ptr])
    assert len(ids) == len(keys)
    sf.objects = {i: o for i, o in sf.objects.items() if i in used}
    sf.script_types = ids
    sf.types = [st for st in sf.types if st.class_id >= -len(keys)]
    header["m_Container"].sort()
    asset.save_typetree(header)
    # Separate internal CAB paths prevent simultaneous loads from colliding.
    sf.name = "CAB-" + hashlib.sha256(("ire-local-251/" + name).encode()).hexdigest()[:32]
    env.file.files = {sf.name: sf}
    return env


def validate(blob, keys, tables, meta):
    env = UnityPy.load(blob)
    assert env.file.version_engine == "5.3.7p4"
    found = set()
    for obj in objects(env, "MonoBehaviour"):
        r = obj.read_typetree()
        key = r["m_Name"].removeprefix("SystemData_")
        if key not in keys:
            continue
        script = obj.assets_file.objects[r["m_Script"]["m_PathID"]].read_typetree()
        assert script == meta[key], key
        assert r["data"] == tables[key], key
        found.add(key)
    assert found == set(keys), (found, keys)


SOLO_STRINGS = {
    "GOOGLEGUESTLOGINWARNING": ("Local save", "Solo save on this Mac. Close the blank panel with ×."),
    "USER_SESSION_END": ("Reload local character", "Continue to load your character with the latest guild changes."),
    "GUILDINTRO": ("Introduction", "A private guild for one champion."),
}


def english_data(revision=OUT.name):
    env = UnityPy.load(str(BASE / "localize.en"))
    obj, = objects(env, "MonoBehaviour")
    table = obj.read_typetree()
    by_key = {r["Keyword"]: r for r in table["data"]}
    for key, (name, text) in SOLO_STRINGS.items():
        by_key[key].update(Name=name, Contents=text)
    if int(revision) >= 7:
        by_key["SUMMONGUILDMEMBER"].update(
            Name="NPC helpers", Contents="15 attempts per raid. Choose up to two NPC helpers each time.")
        by_key["SUMMONGUILDMEMBERCOUNT"].update(Name="Summon", Contents="NPC helpers {0} / 2")
    if int(revision) >= 6:
        update_descriptions(by_key)
    obj.save_typetree(table)
    return env


def offline_guide():
    env = UnityPy.load(str(BASE / "ingameguide.10birds"))
    obj, = objects(env, "MonoBehaviour")
    table = obj.read_typetree()
    for row in table["data"]:
        row.update(KR=0, EN=0, JP=0)
    obj.save_typetree(table)
    return env.file.save(packer="lz4")


def english_fallback(revision=OUT.name):
    """Keep one English table, indexed under all other selectable locale names."""
    env = english_data(revision)
    obj = objects(env, "AssetBundle")[0]
    data = obj.read_typetree()
    original, ptr = data["m_Container"][0]
    keys = "kr de es fr it pt br ru th vn cs ct jp".split()
    data["m_Container"] = sorted((original.replace("_en.asset", "_" + k + ".asset"), ptr) for k in keys)
    data.update(m_Name="localize.fallback", m_AssetBundleName="localize.fallback")
    obj.save_typetree(data)
    sf = next(iter(env.file.files.values()))
    sf.name = "CAB-" + hashlib.sha256(b"ire-local-251/locale-fallback").hexdigest()[:32]
    env.file.files = {sf.name: sf}
    blob = env.file.save(packer="lz4")
    check = UnityPy.load(blob)
    assert objects(check, "AssetBundle")[0].read_typetree()["m_Container"] == data["m_Container"]
    assert len(objects(check, "MonoBehaviour")[0].read_typetree()["data"]) == 3707
    return blob


def solo_config(tables):
    # CampMgr consults this built-in switch before opening the Photon lobby.
    # Keep the catalog, solo challenges and single-member guild enabled.
    env = UnityPy.load(str(BASE / "defaultdata.10birds"))
    obj, = (o for o in objects(env, "TextAsset") if o.peek_name() == "Config")
    asset = obj.read_typetree()
    flags = json.loads(asset["m_Script"])
    flags["arena"] = False
    asset["m_Script"] = json.dumps(flags)
    obj.save_typetree(asset)
    inventory, = (o for o in objects(env, "MonoBehaviour") if o.peek_name() == "SystemData_Item")
    data = inventory.read_typetree()
    data["data"] = tables["Item"]
    inventory.save_typetree(data)
    blob = env.file.save(packer="lz4")
    stored, = (o for o in objects(UnityPy.load(blob), "MonoBehaviour") if o.peek_name() == "SystemData_Item")
    assert stored.read_typetree()["data"] == tables["Item"]
    config, = (o for o in objects(UnityPy.load(blob), "TextAsset") if o.peek_name() == "Config")
    assert json.loads(config.read_typetree()["m_Script"]) == flags
    return blob


def build(apk, output):
    meta = metadata(apk)
    proto = prototypes()
    tables = {}
    for bundle in ("defaultdata", "inventorydata", "collectionbooks", "attendance", "gamedata", "premiumshop", "dungeon"):
        base = BASE if bundle != "dungeon" else ROOT / "Bundles/Android/250/250"
        env = UnityPy.load(str(base / (bundle + ".10birds")))
        for obj in objects(env, "MonoBehaviour"):
            key = obj.peek_name().split("_", 1)[1]
            if key == "dungeon":
                key = "Dungeon"
            if key in {"Quest", "Item", "Player", "NPC", "PremiumShop", "Transcendence", "BonusPassiveUpgrade",
                       "InventorySlot", "PresetSlot", "AttendanceEvent", "Dungeon"}:
                tables[key] = obj.read_typetree()["data"]
    load(tables, solo_raid=int(output.name) >= 7, item_labels=int(output.name) >= 8)
    installed = group_dungeons(tables)
    if installed != (480, 160):
        raise ValueError(f"Review changed source items before publishing {installed} Expansion links")
    payloads = {"localize.fallback": english_fallback(output.name), "defaultdata.10birds": solo_config(tables),
                "localize.en": english_data(output.name).file.save(packer="lz4"),
                "ingameguide.10birds": offline_guide()}
    with ZipFile(ROOT / "Ire_Game.zip") as sources:
        for name, keys in {**GROUPS, "gamedata": ["NPC"], "premiumshop": ["PremiumShop"]}.items():
            if name in GROUPS:
                env = assemble(name, keys, tables, meta, proto, sources)
            else:
                env = UnityPy.load(str(BASE / (name + ".10birds")))
                key = keys[0]
                obj = next(o for o in objects(env, "MonoBehaviour") if o.peek_name() == "SystemData_" + key)
                row = obj.read_typetree()
                if name == "gamedata":
                    script = obj.assets_file.objects[row["m_Script"]["m_PathID"]]
                    install(obj, script, key, tables[key], meta, proto, sources)
                else:
                    row["data"] = tables[key]
                    obj.save_typetree(row)
            blob = env.file.save(packer="lz4")
            validate(blob, keys, tables, meta)
            print(name, len(blob), {k: len(tables[k]) for k in keys})
            payloads[name + ".10birds"] = blob
    output.mkdir(parents=True, exist_ok=True)
    for name, data in payloads.items():
        (output / name).write_bytes(data)
    marker = output.parent / "0/bundle_version.txt"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_bytes(output.name.encode("ascii"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("apk", type=Path)
    p.add_argument("--output", type=Path, default=OUT)
    args = p.parse_args()
    if not args.output.name.isdigit():
        p.error("The output folder name must be a numeric cache revision.")
    build(args.apk, args.output)
