"""Deployment and storage checks. All writes are isolated in a temporary directory."""
from pathlib import Path
from copy import deepcopy
import json
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class OperatingChecks(EncryptedBMNet):
    def test_native_android_boot_and_partial_download(self):
        client = self.server.app.test_client()
        self.assertEqual(client.get("/service/serviceCheck").data, b"0")
        for version in ("2.5.0", "2.5.1"):
            info = client.get(f"/svr_info/Android/svr_{version}.txt")
            self.assertEqual(info.data.decode(), self.server.PATCH_URL)
            build = version.replace(".", "")
            with client.get(f"/patch/Android/{build}/bundle_version.txt") as marker:
                revision = marker.data.decode()
            for item in self.server.CORE:
                with client.get(f"/patch/Android/{build}/{revision}/{item}",
                                headers={"Range": "bytes=0-6"}) as reply:
                    self.assertEqual(reply.status_code, 206)
                    self.assertEqual(reply.data, b"UnityFS")
        self.assertEqual(client.get("/patch/Android/251/0/ire_players.json").status_code, 404)

    def test_corrupt_patch_override_reports_unready(self):
        folder = Path(self.save.parent, "patch/Android/251/0")
        folder.mkdir(parents=True)
        (folder / "defaultdata.10birds").write_bytes(b"incomplete")
        with patch.object(self.server, "EXTRA_BUNDLES", str(Path(self.save.parent, "patch"))):
            report = self.server.app.test_client().get("/healthz")
            self.assertEqual(report.status_code, 503)
            self.assertIn("defaultdata.10birds", report.json["assets"]["251"]["missing"])

    def test_external_load_error_cannot_overwrite_save(self):
        self.create()
        before = self.db.data.copy()
        self.save.write_bytes(b"damaged")
        os.utime(self.save, (1800000000, 1800000000))
        with self.assertRaises(ValueError):
            with self.db.packet():
                self.fail("Damaged database accepted")
        self.assertEqual(self.save.read_bytes(), b"damaged")
        self.assertEqual(self.db.data, before)

    def test_external_replace_during_transaction_preserves_restored_save(self):
        self.create()
        before = deepcopy(self.db.data)
        restored = deepcopy(before)
        restored["players"]["guest-A"]["character_name"] = "Restored"
        stamp = self.save.stat().st_mtime_ns
        other = self.save.with_name("restored.json")
        other.write_text(json.dumps(restored), encoding="utf-8")
        os.utime(other, ns=(stamp, stamp))
        with self.assertRaises(OSError):
            with self.db.packet():
                self.db.data["players"]["guest-A"]["character_name"] = "Pending"
                os.replace(other, self.save)
        self.assertEqual(self.db.data, before)
        self.assertEqual(json.loads(self.save.read_text()), restored)
        with self.db.packet():
            self.assertEqual(self.db.data, restored)

    def test_nested_packet_cannot_publish_outer_changes(self):
        self.create()
        before = self.save.read_bytes()
        with self.assertRaises(RuntimeError):
            with self.db.packet():
                self.db.data["players"]["guest-A"]["character_name"] = "Pending"
                with self.db.packet():
                    self.fail("Nested write accepted")
        self.assertEqual(self.save.read_bytes(), before)

    def test_bundle_revalidation_and_revision_marker(self):
        client = self.server.app.test_client()
        marker = client.get("/patch/Android/251/bundle_version.txt")
        self.assertEqual(marker.headers["Cache-Control"], "no-store")
        path = "/patch/Android/251/"+marker.data.decode()+"/defaultdata.10birds"
        with client.head(path) as first:
            self.assertEqual(first.status_code, 200)
            self.assertIn("no-cache", first.headers["Cache-Control"])
            tag = first.headers["ETag"]
        with client.get(path, headers={"If-None-Match": tag}) as cached:
            self.assertEqual(cached.status_code, 304)
            self.assertEqual(cached.data, b"")
        with client.get("/healthz") as ready:
            self.assertIn(ready.status_code, (200, 503))

    def test_admin_requires_explicit_opt_in_and_authentication(self):
        client = self.server.app.test_client()
        with patch.object(self.server, "ADMIN_TOKEN", ""):
            self.assertEqual(client.get("/admin/players").status_code, 404)
        with patch.object(self.server, "ADMIN_TOKEN", "for-the-test-only"):
            self.assertEqual(client.get("/admin/players").status_code, 401)
            self.assertEqual(client.get("/admin/players", headers={
                "X-Admin-Token": "for-the-test-only"}).status_code, 200)

    def test_backup_can_be_opened_in_isolation(self):
        from scripts.save_check import inspect_save, snapshot, rehearse
        self.create()
        original = self.save.read_bytes()
        backup = snapshot(original, self.save.parent / "backups")
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(rehearse(backup.read_bytes())["characters"], 1)
        self.assertEqual(self.save.read_bytes(), original)
        self.assertEqual(backup.read_bytes(), original)
        with self.assertRaises(ValueError):
            inspect_save(b'{"players": []}')
