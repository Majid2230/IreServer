"""Read-only Ire Android package and patch inventory. No installation or network access."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import struct
import xml.etree.ElementTree as xml
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parent
PACKAGE = "com.tenbirds.ire"
OBB = re.compile(r"main\.(\d+)\.com\.tenbirds\.ire\.obb")
BUILDS = ("250", "251")
LOCAL_REVISIONS = ("1", "2", "3", "4", "5", "6", "7", "8") + tuple(map(str, range(9, 100)))
# UpdateGUI.LoadAllAssetBundle, CampMgr.LoadCampData and LoadingGUI.LoadGameData.
CORE = ("defaultdata.10birds", "premiumshop.10birds", "localize.en",
        "worldboss.10birds", "expedition.10birds", "ingameguide.10birds", "gamedata.10birds")
MODES = tuple(key + ".10birds" for key in (
    "arenadata", "attendance", "bloodmemory", "collectionbooks", "crack", "despair",
    "dungeon", "guild", "inventorydata", "package", "policy", "salvation"))
FIELDS = ("package", "versionName", "versionCode", "split")


def pool_string(pool, index):
    """Decode just the referenced string from an Android binary XML string pool."""
    header, count, _, flags, start = struct.unpack_from("<H4xIIII", pool, 2)
    if index >= count:
        raise ValueError("invalid manifest string index")
    pos = start + struct.unpack_from("<I", pool, header + 4 * index)[0]
    if flags & 0x100:
        # UTF-8 entries have a UTF-16 character count followed by a byte count.
        pos += 2 if pool[pos] & 128 else 1
        n = pool[pos]
        pos += 1
        if n & 128:
            n = ((n & 127) << 8) | pool[pos]
            pos += 1
        codec = "utf-8"
    else:
        n = struct.unpack_from("<H", pool, pos)[0]
        pos += 2
        if n & 32768:
            n = ((n & 32767) << 16) | struct.unpack_from("<H", pool, pos)[0]
            pos += 2
        n *= 2
        codec = "utf-16-le"
    if n > 4096 or pos + n > len(pool):
        raise ValueError("invalid manifest string length")
    return pool[pos:pos+n].decode(codec)


def manifest(data):
    if data.lstrip().startswith(b"<"):
        root = xml.fromstring(data)
        if root.tag != "manifest":
            raise ValueError("expected Android manifest")
        return {k.split("}")[-1]: v for k, v in root.attrib.items() if k.split("}")[-1] in FIELDS}

    kind, pos, end = struct.unpack_from("<HHI", data)
    if kind != 3 or pos < 8 or end > len(data):
        raise ValueError("invalid Android binary XML")
    pool = None
    while pos < end:
        kind, head, size = struct.unpack_from("<HHI", data, pos)
        if size < head or head < 8 or pos + size > end:
            raise ValueError("invalid XML chunk")
        if kind == 1:
            pool = data[pos:pos+size]
        if kind == 0x102 and pool is not None:  # START_ELEMENT
            node = pos + head
            name, offset, stride, count = struct.unpack_from("<IHHH", data, node + 4)
            if pool_string(pool, name) != "manifest" or stride < 20 or node + offset + stride * count > pos + size:
                raise ValueError("invalid manifest root")
            attrs = {}
            for i in range(count):
                key, raw, typ, val = struct.unpack_from("<II3xBI", data, node + offset + i * stride + 4)
                key = pool_string(pool, key)
                if key not in FIELDS:
                    continue
                if raw != 0xFFFFFFFF or typ == 3:
                    attrs[key] = pool_string(pool, val if raw == 0xFFFFFFFF else raw)
                elif typ in (16, 17):
                    attrs[key] = str(val)
            return attrs
        pos += size
    raise ValueError("missing manifest element")


def apk_info(source, name):
    with ZipFile(source) as apk:
        info = apk.getinfo("AndroidManifest.xml")
        if info.file_size > 4 * 1024 * 1024:
            raise ValueError("unusually large Android manifest")
        app = manifest(apk.read(info))
        app["file"] = name
        app["unity_abis"] = sorted({match[1] for entry in apk.namelist()
                                    if (match := re.fullmatch(r"lib/([^/]+)/libunity\.so", entry))})
        app["dex"] = "classes.dex" in apk.namelist()
        return app


def unity_header(header, size):
    if not header.startswith(b"UnityFS\0") or len(header) < 24:
        return False
    try:
        # Signature, format version, two NUL-terminated strings, declared file size.
        end = header.index(b"\x00", header.index(b"\x00", 12) + 1) + 1
        return struct.unpack_from(">Q", header, end)[0] == size
    except (ValueError, struct.error):
        return False


def bundle_name(path):
    # Unity disk caches sometimes store payloads as <bundle>/<hash>/__data.
    parts = PurePosixPath(path).parts
    if not parts:
        return None
    for component in reversed(parts[-3:] if parts[-1] == "__data" else parts[-1:]):
        if component in CORE + MODES or component.startswith("localize."):
            return component


def bundle_report(build, root):
    """Match the server's native file layout without treating the 250 fallback as a 251 file."""
    roots = (root / "patch" / "Android" / build, root / "Bundles" / "Android" / build)
    missing = []
    marker = next((base / "bundle_version.txt" for revision in ("0", build, "")
                   for root_dir in roots if (base := root_dir / revision).joinpath("bundle_version.txt").is_file()), None)
    revision_text = b""
    if marker:
        with marker.open("rb") as stream:
            revision_text = stream.read(32)
    if not revision_text.isdigit() or int(build.encode() + revision_text) > 2**31 - 1:
        missing.append("bundle_version.txt")
        revision_text = b"0"
    version = revision_text.decode("ascii")
    revisions = (version, build, "") if version in ("0", build) or (build == "251" and version in LOCAL_REVISIONS) else (version,)
    for name in CORE + MODES:
        path = next((p for revision in revisions for base in roots
                     if (p := base / revision / name).is_file()), None)
        if path:
            with path.open("rb") as stream:
                if unity_header(stream.read(128), path.stat().st_size):
                    continue
        missing.append(name)
    return {"missing_english_campaign": [n for n in missing if n not in MODES],
            "missing_native_extras": [n for n in missing if n in MODES]}


def inspect(paths, build=None, root=ROOT):
    apks, obbs, cache, issues, notes = [], [], [], [], []

    def record(name, size, stream):
        if OBB.fullmatch(PurePosixPath(name).name):
            header = stream.read(30)
            if len(header) < 30:
                issues.append(f"Empty or truncated OBB {name}")
                return
            zip_header = header.startswith(b"PK\x03\x04")
            if zip_header:
                filename_size, extra_size = struct.unpack_from("<HH", header, 26)
                if not filename_size or size < 30 + filename_size + extra_size + 22:
                    issues.append(f"Invalid OBB ZIP header {name}")
                    return
            obbs.append({"file": name, "bytes": size, "zip_header": zip_header})
        elif (key := bundle_name(name)) and unity_header(stream.read(128), size):
            cache.append({"bundle": key, "file": name})

    for path in sorted({p for arg in paths for p in (arg.rglob("*") if arg.is_dir() else [arg])}):
        if not path.is_file():
            if not path.exists():
                notes.append(f"No input at {path}")
            continue
        ext = path.suffix.lower()
        try:
            if ext == ".apk":
                apks.append(apk_info(path, str(path)))
            elif ext in (".xapk", ".apks", ".zip"):
                with ZipFile(path) as archive:
                    for member in archive.infolist():
                        name = member.filename
                        label = f"{path}!/{name}"
                        if name.lower().endswith(".apk"):
                            if member.file_size > 256 * 1024 * 1024:
                                raise ValueError("large nested APK, supply the APK separately")
                            with archive.open(member) as stream:
                                apks.append(apk_info(stream, label))
                        elif OBB.fullmatch(PurePosixPath(name).name) or bundle_name(name):
                            with archive.open(member) as stream:
                                record(label, member.file_size, stream)
            elif ext == ".obb" or bundle_name(str(path)):
                with path.open("rb") as stream:
                    record(str(path), path.stat().st_size, stream)
        except (OSError, ValueError, IndexError, KeyError, BadZipFile, RuntimeError, struct.error, xml.ParseError) as exc:
            issues.append(f"Cannot inspect {path} ({exc})")

    base = [a for a in apks if a.get("package") == PACKAGE and not a.get("split")]
    if not base:
        issues.append(f"Missing base APK for {PACKAGE}")
    elif len(base) > 1:
        issues.append("Multiple Ire base APKs. Select one version for the check.")
    else:
        app = base[0]
        if not app["dex"]:
            issues.append("No classes.dex in the base APK")
        same_version = [a for a in apks if a.get("package") == PACKAGE
                        and a.get("versionCode") == app.get("versionCode")]
        if not any(a["unity_abis"] for a in same_version):
            issues.append("No libunity.so found. Include the matching native APK split.")
        version = app.get("versionName", "").replace(".", "")
        if version in BUILDS:
            if build and build != version:
                issues.append("Requested build disagrees with the APK version name")
            build = version
        else:
            notes.append("Unity scene bundle version is unknown. Check the requested svr_*.txt path.")
            if not build:
                issues.append("Select --build 250 or --build 251 after confirming the client build")
        if obbs and app.get("versionCode") and not any(
                PurePosixPath(o["file"]).name == f"main.{app['versionCode']}.{PACKAGE}.obb" for o in obbs):
            issues.append("OBB version code differs from the APK. Verify the original pairing.")
    if not obbs:
        issues.append(f"Missing main.<versionCode>.{PACKAGE}.obb")
    elif not all(o["zip_header"] for o in obbs):
        notes.append("Non-ZIP OBB found. Its contents could not be checked.")
    bundles = {key: bundle_report(key, root) for key in ([build] if build else BUILDS)}
    if build and bundles[build]["missing_english_campaign"]:
        issues.append("English campaign files missing or invalid")
    return {"apk": apks, "obb": obbs, "cache_candidates": cache, "server_builds": bundles,
            "issues": issues, "notes": notes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, default=[ROOT / "client"],
                        help="Local APK, OBB, XAPK, collection ZIP or folder, including an optional patch cache")
    parser.add_argument("--build", choices=BUILDS, help="Unity build when unavailable from the APK")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = inspect(args.paths, args.build)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("Local file inventory only. This does not verify signatures, OBB contents or gameplay.")
        for apk in result["apk"]:
            print("APK", apk["file"], apk.get("package"), apk.get("versionName"), apk.get("versionCode"),
                  "Unity ABIs", ", ".join(apk["unity_abis"]) or "none")
        for obb in result["obb"]:
            print("OBB", obb["file"], obb["bytes"], "bytes")
        for build, files in result["server_builds"].items():
            print(build, "English campaign missing", ", ".join(files["missing_english_campaign"]) or "none")
            print(build, "Native extras missing", ", ".join(files["missing_native_extras"]) or "none")
        for asset in result["cache_candidates"]:
            print("Cache candidate", asset["bundle"], asset["file"])
        for note in result["notes"]:
            print("Note", note)
        for problem in result["issues"]:
            print("Check", problem)
    return int(bool(result["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
