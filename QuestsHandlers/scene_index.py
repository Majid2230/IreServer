"""Compile and read the build-132 spawner supplement.

Regenerate with Python, UnityPy 1.25.2 and the original local 2.5.1 APK,
OBB and scene audit JSON. UnityPy is not required at server runtime.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
from zipfile import ZipFile


DEFAULT = Path(__file__).resolve().parents[1] / "DB_Data" / "Android251_Spawners.json"
COLUMNS = ["object_id", "script", "uid", "active", "name", "parent"]
KINDS = {
    "MonsterSpawner": "Monster", "BossSpawner": "Boss", "ItemSpawner": "Item",
    "CorruptSpawner": "Corrupt", "QuestCompanionSpawner": "Companion",
    "CrackCompanionSpawner": "Companion", "DespairCompanionSpawner": "Companion",
    "PlunderCompanionSpawner": "Companion", "PlunderSpawner": "Object",
    "SealStoneSpawner": "Object", "FairySpawner": "Fairy",
}


def levels(path=DEFAULT):
    """Choose the first build entry for a repeated scene. Bind a UID once per script.

    Several Despair scenes include an inactive copy of floor 4. On floor 44
    three *live* seal stones share a single UID. The client matches each local
    component against the same SpawnObjectData, so this needs only one packet row.
    """
    path = Path(path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["versionCode"] != 132 or data["columns"] != COLUMNS:
        raise ValueError("Unexpected Ire scene index format")
    result = {}
    for build, name, rows in data["levels"]:
        if name in result:
            continue
        scene = result[name] = []
        seen = set()
        for oid, script, uid, active, obj, parent in rows:
            if not active or script not in KINDS or (script, uid) in seen:
                continue
            seen.add((script, uid))
            scene.append(dict(guid=uid, type=KINDS[script], script=script, name=obj, parent=parent,
                              build_index=build, local_object_id=oid))
    return result


def _unity_file(archive, name):
    key = "assets/bin/Data/" + name
    if key in archive.NameToInfo:
        return archive.read(key)
    parts = []
    while (suffix := key + ".split" + str(len(parts))) in archive.NameToInfo:
        parts.append(archive.read(suffix))
    if not parts:
        raise ValueError(f"Missing Unity data for {name}")
    return b"".join(parts)


def _component(obj, objects, names):
    raw = obj.get_raw_data()
    file_id, script_id, size = struct.unpack_from("<iqI", raw, 16)
    if file_id != 1 or script_id not in names:
        raise ValueError(f"Unresolved component {obj.path_id}")
    start = (32 + size + 3) & ~3
    if struct.unpack_from("<I", raw, start)[0] != 36:
        raise ValueError(f"Missing UID on component {obj.path_id}")
    uid = raw[start+4:start+40].decode("ascii")
    game_id = struct.unpack_from("<q", raw, 4)[0]
    hierarchy = []
    active = bool(raw[12])  # MonoBehaviour.m_Enabled
    while game_id:
        game = objects[game_id].read_typetree()
        active &= bool(game["m_IsActive"])
        hierarchy.append(game["m_Name"])
        transform = objects[game["m_Component"][0][1]["m_PathID"]].read_typetree()
        parent = transform["m_Father"]["m_PathID"]
        game_id = objects[parent].read_typetree()["m_GameObject"]["m_PathID"] if parent else 0
    return [obj.path_id, names[script_id], uid, active, hierarchy[0], (hierarchy + [""])[1]]


def compile_index(apk, obb, audit, dest):
    import UnityPy
    evidence = json.loads(audit.read_text())
    if evidence["versionCode"] != 132:
        raise ValueError("Expected Ire Android version code 132")
    hashes = {}
    for src in (apk, obb):
        with src.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != evidence["sha256"][src.name]:
            raise ValueError(f"Input differs from audit: {src.name}")
        hashes[src.name] = digest
    original = json.loads((DEFAULT.parent / "QuestIndex_Spawners.json").read_text())
    result = []
    with ZipFile(apk) as app, ZipFile(obb) as content:
        game = UnityPy.load(_unity_file(app, "globalgamemanagers"))
        scenes = next(s.read_typetree()["scenes"] for s in game.objects if s.type.name == "BuildSettings")
        scripts = UnityPy.load(_unity_file(app, "globalgamemanagers.assets"))
        names = {}
        for obj in scripts.objects:
            if obj.type.name == "MonoScript":
                cls = obj.read()
                if cls.m_Namespace == "Ire" and cls.m_AssemblyName == "Assembly-CSharp.dll":
                    names[obj.path_id] = cls.m_ClassName
        for i, info in enumerate(evidence["levels"]):
            if i != info["build_index"] or scenes[i] != info["scene_path"]:
                raise ValueError(f"Build list mismatch for level {i}")
            scene = UnityPy.load(_unity_file(app if i == 0 else content, f"level{i}"))
            objects = {o.path_id: o for o in scene.objects}
            rows = []
            for record in info["candidates"]:
                obj = objects[record["local_object_id"]]
                row = _component(obj, objects, names)
                if row[1:3] != [record["class"], record["uid"]]:
                    raise ValueError(f"Script or UID mismatch at {i}/{obj.path_id}")
                rows.append(row)
            legacy = original.get(f"level{i}_export", {})
            older = Counter((z["type"], z["guid"]) for group in legacy.values() for z in group)
            actual = Counter((KINDS[z[1]], z[2]) for z in rows if z[1] in ("BossSpawner", "MonsterSpawner"))
            if actual != older:
                raise ValueError(f"Legacy monster spawners differ at level {i}")
            result.append([i, Path(scenes[i]).stem, rows])
    if len(result) != len(scenes):
        raise ValueError("Incomplete scene audit")
    metadata = dict(versionCode=132, sha256=hashes, columns=COLUMNS)
    body = ",\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in result)
    dest.write_text(json.dumps(metadata)[:-1] + ', "levels": [\n' + body + '\n]}\n', encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("apk", "obb", "audit"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--out", type=Path, default=DEFAULT)
    args = parser.parse_args()
    compile_index(args.apk, args.obb, args.audit, args.out)
