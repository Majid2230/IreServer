"""Simulate SDK commands. Tests never launch an emulator or contact a device."""
import contextlib
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import launch_emulator as runner
from emulator_dns import answer


class EmulatorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.apk = Path(tmp.name, "test.apk")
        self.obb = Path(tmp.name, "main.32.com.tenbirds.ire.obb")
        self.apk.write_bytes(b"test")
        self.obb.write_bytes(b"payload")
        self.argv = ["--avd", "Dedicated", "--apk", str(self.apk), "--obb", str(self.obb)]
        self.calls = []
        self.installed = False
        self.target_name = "Dedicated"
        self.files = ""
        self.profile = "http://10.0.2.2:8080/patch/"
        self.state = {"status": "ready", "solo": True, "android_builds": ["251"], "assets": {"251": {"missing": []}}}
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(mock.patch.dict(os.environ, {}, clear=True))
        self.stack.enter_context(contextlib.redirect_stdout(StringIO()))
        self.stack.enter_context(contextlib.redirect_stderr(StringIO()))
        app = {"versionName": "2.5.1", "versionCode": "32", "unity_abis": ["armeabi-v7a"]}
        self.patch("inspect", return_value={"apk": [app], "issues": [], "notes": []})
        self.patch("find_tool", side_effect=lambda name, folder: name)
        self.patch("execute", side_effect=self.command)
        self.patch("local_get", side_effect=self.get)
        self.child = self.stack.enter_context(mock.patch("subprocess.Popen"))
        self.child.return_value.poll.return_value = None
        self.socket = self.stack.enter_context(mock.patch("socket.socket"))
        sock = self.socket.return_value.__enter__.return_value
        sock.recv.side_effect = lambda _: answer(sock.send.call_args.args[0])

    def patch(self, key, **kwargs):
        return self.stack.enter_context(mock.patch.object(runner, key, **kwargs))

    def get(self, port, path):
        return {(8080, "/healthz"): json.dumps(self.state), (80, "/service/serviceCheck"): "0",
                (80, "/svr_info/Android/svr_2.5.1.txt"): self.profile}[port, path]

    def command(self, *cmd, **kwargs):
        if cmd == ("emulator", "-list-avds"):
            return "Dedicated\nAnother"
        self.assertEqual(cmd[:3], ("adb", "-s", "emulator-5556"))
        command = cmd[3:]
        self.calls.append(command)
        if command == ("shell", "getprop", "sys.boot_completed"):
            return "1"
        if command == ("emu", "avd", "name"):
            return self.target_name + "\nOK"
        if command[:4] == ("shell", "pm", "list", "packages"):
            return "package:com.tenbirds.ire" if self.installed else ""
        if command[1].startswith("if [ -e "):
            return self.files
        if command == ("shell", "getprop", "ro.product.cpu.abilist"):
            return "arm64-v8a,armeabi-v7a"
        if command[0] == "install":
            self.assertEqual(command[1], "-R")
            self.installed = True
            return "Success"
        if command[:3] == ("shell", "dumpsys", "package"):
            return "versionCode=32 minSdk=18"
        if command[1].startswith("wc -c"):
            return "7"
        if command[:4] == ("shell", "cmd", "package", "resolve-activity"):
            return "priority=0\ncom.tenbirds.ire/.Main"
        if command[:3] == ("shell", "am", "start"):
            self.assertEqual(command[-2:], ("-n", "com.tenbirds.ire/.Main"))
            return "Status: ok"
        if command[0] == "push" or command[:2] in (("shell", "mkdir"), ("shell", "mv")):
            return ""
        self.fail(f"Unexpected command {command}")

    def test_default_preflight_and_explicit_flags(self):
        self.assertEqual(0, runner.main(self.argv))
        self.assertEqual(1, runner.main(self.argv + ["--install"]))
        self.child.assert_not_called()
        self.assertFalse(self.calls)

    def test_old_or_non_solo_server_stops_before_boot(self):
        for state in (False, None):
            self.state["solo"] = state
            self.assertEqual(1, runner.main(self.argv + ["--start", "--install"]))
        self.child.assert_not_called()
        self.assertFalse(self.calls)

    def test_profile_failure_stops_before_boot(self):
        self.profile = "http://127.0.0.1:8080/patch/"
        self.assertEqual(1, runner.main(self.argv + ["--start", "--install"]))
        self.child.assert_not_called()

    def test_installs_only_on_dedicated_emulator(self):
        self.assertEqual(0, runner.main(self.argv + ["--start", "--install"]))
        self.assertEqual(self.child.call_args.args[0], ["emulator", "-avd", "Dedicated", "-port", "5556",
                                                       "-dns-server", "127.0.0.1", "-no-snapshot"])
        self.assertTrue(any(cmd[0] == "install" for cmd in self.calls))
        self.assertEqual(self.calls[-1][:3], ("shell", "am", "start"))

    def test_wrong_avd_no_mutations(self):
        self.target_name = "Another"
        self.assertEqual(1, runner.main(self.argv + ["--start", "--install"]))
        self.assertEqual(self.calls[-1], ("emu", "avd", "name"))

    def test_existing_obb_or_package_prevents_install(self):
        self.files = self.obb.name
        self.assertEqual(1, runner.main(self.argv + ["--start", "--install"]))
        self.files = ""
        self.installed = True
        self.assertEqual(1, runner.main(self.argv + ["--start", "--install"]))
        self.assertFalse(any(cmd[0] in ("install", "push") for cmd in self.calls))

    def test_existing_install_resume(self):
        self.installed = True
        self.assertEqual(0, runner.main(self.argv + ["--start"]))
        self.assertFalse(any(cmd[0] in ("install", "push") for cmd in self.calls))
        self.assertEqual(self.calls[-1][:3], ("shell", "am", "start"))


if __name__ == "__main__":
    unittest.main()
