"""Deployment and storage checks. All writes are isolated in a temporary directory."""
from pathlib import Path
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

    def test_no_admin_routes_even_if_credentials_provided(self):
        client = self.create()
        before = self.save.read_bytes()
        with patch.dict(os.environ, IRE_ADMIN_TOKEN="for-the-test-only"):
            headers = {"X-Admin-Token":"for-the-test-only"}
            for location in ("/admin", "/adminui", "/admin/players", "/admin/snapshot/guest-A"):
                self.assertEqual(client.get(location, headers=headers).status_code, 404)
            for action in ("quest/flag", "quest/flag/bulk", "tutorial", "currency/set", "currency/adjust",
                           "inventory/add", "inventory/remove", "player/set_name_weapon"):
                res = client.post("/admin/" + action, headers=headers, json=dict(udid="guest-A", gem=9999999))
                self.assertEqual(res.status_code, 404)
        self.assertEqual(before, self.save.read_bytes())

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
