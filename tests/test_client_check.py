"""Synthetic fixture packages only. No device, game files or Android SDK required."""
from io import BytesIO
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import client_check as check


def archive(entries):
    data = BytesIO()
    with ZipFile(data, "w", ZIP_DEFLATED) as handle:
        for key, value in entries.items():
            handle.writestr(key, value)
    return data.getvalue()


def axml(utf8):
    # Android XML header, string pool, root start tag and three attributes.
    labels = ["manifest", "package", "versionName", "versionCode", check.PACKAGE, "2.5.1"]
    offsets = []
    strings = bytearray()
    for label in labels:
        offsets.append(len(strings))
        if utf8:
            strings.extend(bytes((len(label), len(label))) + label.encode() + b"\0")
        else:
            strings.extend(struct.pack("<H", len(label)) + label.encode("utf-16-le") + b"\0\0")
    strings.extend(b"\0" * (-len(strings) % 4))
    start = 28 + len(labels) * 4
    pool = (struct.pack("<HHIIIIII", 1, 28, start + len(strings), len(labels), 0,
                        0x100 if utf8 else 0, start, 0) +
            struct.pack("<6I", *offsets) + strings)
    none = 0xFFFFFFFF
    tag = struct.pack("<HHIIIII6H", 0x102, 16, 96, 1, none, none, 0, 20, 20, 3, 0, 0, 0)
    for key, typ, data in ((1, 3, 4), (2, 3, 5), (3, 16, 32)):
        tag += struct.pack("<IIIHBBI", none, key, none, 8, 0, typ, data)
    return struct.pack("<HHI", 3, 8, len(pool) + len(tag) + 8) + pool + tag


class FileCheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "client"
        self.folder.mkdir()
        self.apk = archive({"AndroidManifest.xml": axml(True), "classes.dex": b"dex",
                            "lib/armeabi-v7a/libunity.so": b"test"})
        self.obb = archive({"assets/bin/Data/level0": b"test"})
        self.payload = b"UnityFS\0\0\0\0\x065.x.x\x005.3.7p4\x00"
        self.payload += struct.pack(">Q", len(self.payload) + 8)
        self.base = self.folder.parent / "Bundles/Android/251/251"
        self.base.mkdir(parents=True)
        (self.base.parent / "bundle_version.txt").write_text("0")
        for name in check.CORE:
            (self.base / name).write_bytes(self.payload)

    def report(self):
        return check.inspect([self.folder], root=self.folder.parent)

    def test_compiled_manifests(self):
        for mode in (True, False):
            self.assertEqual(check.manifest(axml(mode)), {
                "package": check.PACKAGE, "versionName": "2.5.1", "versionCode": "32"})

    def test_xapk_inventory(self):
        path = self.folder / "test.xapk"
        path.write_bytes(archive({"base.apk": self.apk,
                                  "Android/obb/com.tenbirds.ire/main.32.com.tenbirds.ire.obb": self.obb,
                                  "assets/guild.10birds": self.payload}))
        original = path.read_bytes()
        report = self.report()
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["apk"][0]["unity_abis"], ["armeabi-v7a"])
        self.assertEqual(report["cache_candidates"][0]["bundle"], "guild.10birds")
        self.assertIn("guild.10birds", report["server_builds"]["251"]["missing_native_extras"])
        self.assertEqual(list(self.folder.iterdir()), [path])
        self.assertEqual(original, path.read_bytes())

    def test_individual_files_and_cache(self):
        (self.folder / "ire.apk").write_bytes(self.apk)
        (self.folder / "main.32.com.tenbirds.ire.obb").write_bytes(self.obb)
        cache = self.folder / "dungeon.10birds" / "2510"
        cache.mkdir(parents=True)
        (cache / "__data").write_bytes(self.payload)
        report = self.report()
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["cache_candidates"][0]["bundle"], "dungeon.10birds")

    def test_wrong_pair(self):
        (self.folder / "ire.apk").write_bytes(self.apk)
        (self.folder / "main.54.com.tenbirds.ire.obb").write_bytes(self.obb)
        self.assertTrue(any("version code differs" in problem for problem in self.report()["issues"]))

    def test_wrong_package_and_broken_archives(self):
        (self.folder / "other.apk").write_bytes(archive({"AndroidManifest.xml": b'<manifest package="other"/>'}))
        (self.folder / "broken.apk").write_bytes(b"broken archive")
        (self.folder / "broken2.apk").write_bytes(archive({"AndroidManifest.xml": axml(False)[:-3]}))
        report = self.report()
        self.assertTrue(any("Missing base APK" in issue for issue in report["issues"]))
        self.assertEqual(2, sum(issue.startswith("Cannot inspect") for issue in report["issues"]))

    def test_truncated_obb_and_bad_revision(self):
        (self.folder / "ire.apk").write_bytes(self.apk)
        (self.folder / "main.32.com.tenbirds.ire.obb").write_bytes(b"PK")
        (self.base.parent / "bundle_version.txt").write_text("bad")
        report = self.report()
        self.assertIn("bundle_version.txt", report["server_builds"]["251"]["missing_english_campaign"])
        self.assertTrue(any("truncated OBB" in issue for issue in report["issues"]))

    def test_invalid_core_asset(self):
        (self.folder / "ire.apk").write_bytes(self.apk)
        (self.folder / "main.32.com.tenbirds.ire.obb").write_bytes(self.obb)
        (self.base / "localize.en").write_bytes(self.payload[:-1])
        report = self.report()
        self.assertEqual(report["server_builds"]["251"]["missing_english_campaign"], ["localize.en"])
        self.assertTrue(report["issues"])


if __name__ == "__main__":
    unittest.main()
