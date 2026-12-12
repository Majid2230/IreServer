"""Interrupted Android-x86 installs. All guest and process I/O is mocked."""
import hashlib
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import device


class InterruptedInstall(unittest.TestCase):
    apk = "/data/app/com.tenbirds.ire-3Qx_A-z==/base.apk"
    stage = device.OBB_DIR + "/.ire-random"
    pending = stage + "/ire.pending"

    def setUp(self):
        self.adb = self.enterContext(patch.object(device, "adb", return_value="package:" + self.apk))
        self.size = self.enterContext(patch.object(device, "expansion_size", return_value="missing"))
        self.read = self.enterContext(patch.object(subprocess, "check_output", return_value=b"test-apk"))
        self.verify = self.enterContext(patch.object(device, "verify"))
        self.enterContext(patch.object(device.secrets, "token_hex", return_value="random"))
        self.enterContext(patch.dict(device.CHECKS, {"client.apk": ("sha256", hashlib.sha256(b"test-apk").hexdigest())}))
        self.enterContext(patch("builtins.print"))

    def test_play_completes_only_the_missing_expansion(self):
        self.size.side_effect = ["missing", device.OBB_SIZE]
        self.adb.side_effect = ["package:" + self.apk, "", "", "", device.OBB_SIZE, "", ""]
        device.check_installation(recover=True)
        self.read.assert_called_once_with(
            ["adb", "-s", "127.0.0.1:5557", "exec-out", "cat", self.apk], timeout=120)
        self.verify.assert_called_once_with("client.obb", "client.obb")
        self.assertEqual(self.adb.call_args_list, [
            call("shell", "pm", "path", device.PACKAGE),
            call("shell", "mkdir", "-p", device.OBB_DIR),
            call("shell", "mkdir", self.stage),
            call("push", "/vm/client.obb", self.pending),
            call("shell", f"wc -c < {self.pending}"),
            call("shell", "mv", "-n", self.pending, device.OBB_PATH),
            call("shell", "rmdir", self.stage),
        ])

    def test_existing_expansion_or_manual_launch_never_touches_files(self):
        self.size.return_value = device.OBB_SIZE
        device.check_installation(recover=True)
        for size, recover in (("0", True), ("invalid", True), ("123", True), ("missing", False)):
            self.size.return_value = size
            with self.assertRaises(ValueError):
                device.check_installation(recover=recover)
        self.assertTrue(all(c == call("shell", "pm", "path", device.PACKAGE) for c in self.adb.call_args_list))
        self.read.assert_not_called()
        self.verify.assert_not_called()

    def test_unrecognized_package_never_gets_an_expansion(self):
        for output in ("", "package:/data/app/other/base.apk",
                       "package:" + self.apk + "\npackage:/other/split.apk", "package:/unexpected;path"):
            self.adb.return_value = output
            with self.assertRaises(ValueError):
                device.check_installation(recover=True)
        self.read.assert_not_called()
        self.adb.return_value = "package:" + self.apk
        self.read.return_value = b"different-apk"
        with self.assertRaisesRegex(ValueError, "differs"):
            device.check_installation(recover=True)
        self.verify.assert_not_called()
        self.assertEqual(self.adb.call_count, 5)

    def test_corrupt_source_or_short_upload_stops_before_publish(self):
        self.verify.side_effect = ValueError("bad hash")
        with self.assertRaisesRegex(ValueError, "bad hash"):
            device.check_installation(recover=True)
        self.adb.assert_called_once_with("shell", "pm", "path", device.PACKAGE)
        self.adb.side_effect = ["", "", "", "42"]
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            device.upload_expansion()
        self.assertEqual(self.adb.call_args, call("shell", f"wc -c < {self.pending}"))

    def test_existing_temporary_directory_prevents_push(self):
        self.adb.side_effect = ["", subprocess.CalledProcessError(1, "mkdir")]
        with self.assertRaises(subprocess.CalledProcessError):
            device.upload_expansion()
        self.assertEqual(self.adb.call_args, call("shell", "mkdir", self.stage))

    def test_new_install_publishes_once_and_refuses_preexisting_files(self):
        with patch.object(device, "upload_expansion") as upload:
            self.adb.side_effect = ["", device.EXPANSION]
            with self.assertRaises(ValueError):
                device.install()
            upload.assert_not_called()
            self.adb.side_effect = ["", "", "Override size: 480x360", "Success"]
            device.install()
            self.assertEqual(self.adb.call_args, call("install", "/vm/client.apk"))
            upload.assert_called_once_with()
