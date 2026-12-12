"""No Docker side effects, external downloads or Android devices in the test suite."""
from base64 import b64encode
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import launch
import device
import relay


class X86Launcher(unittest.TestCase):
    def setUp(self):
        stdout = redirect_stdout(StringIO())
        stdout.__enter__()
        self.addCleanup(stdout.__exit__, None, None, None)
        self.runner = launch.Sandbox(False)
        self.vm = self.runner.vm
        self.live = launch.Sandbox(True)
        self.docker = self.mock(launch, "docker")
        self.inspect = self.mock(launch, "inspect_container", return_value=None)

    def mock(self, obj, attr, **kwargs):
        p = patch.object(obj, attr, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def guest(self, mode="private"):
        return {"Id": "guest-id", "Config": {"Labels": {launch.LABEL: mode}},
                "HostConfig": {"Privileged": False, "NetworkMode": "none"}, "Mounts": [],
                "NetworkSettings": {"Networks": {"none": {}}},
                "State": {"Running": True, "Health": {"Status": "healthy"}}}

    def test_dormant_interfaces_are_ok_but_external_interfaces_or_routes_are_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            network = Path(tmp) / "net"
            routes = Path(tmp) / "route"
            for name, flags in (("lo", "0x9"), ("sit0", "0x80"), ("eth0", "0x1002")):
                folder = network / name
                folder.mkdir(parents=True)
                (folder / "flags").write_text(flags)
            (network / "bonding_masters").touch()
            routes.write_text("Iface Destination Gateway\n")
            self.assertTrue(device.loopback_only(network, routes))
            routes.write_text("Iface Destination Gateway\neth0 00000000 010011AC\n")
            self.assertFalse(device.loopback_only(network, routes))
            routes.write_text("Iface Destination Gateway\n")
            (network / "eth0" / "flags").write_text("0x1003")
            self.assertFalse(device.loopback_only(network, routes))
            (network / "lo" / "flags").write_text("0x8")
            self.assertFalse(device.loopback_only(network, routes))

    def test_resume_only_on_explicit_start(self):
        info = self.guest("live")
        info["State"]["Paused"] = True
        self.inspect.return_value = info
        with self.assertRaises(ValueError):
            self.live.ensure_vm()
        self.live.ensure_vm(start=True)
        self.docker.assert_called_once_with("unpause", self.live.vm)

    def test_stale_monitor_recovery_only_when_qemu_is_gone(self):
        self.inspect.return_value = self.guest("live")
        with patch.object(self.live, "start") as start:
            for result in ("ok", "busy", "stale", "cold"):
                start.reset_mock()
                self.docker.reset_mock()
                self.docker.return_value.stdout = result
                if result == "busy":
                    with self.assertRaises(RuntimeError):
                        self.live.resume_player()
                else:
                    self.live.resume_player()
                actions = [call.args[0] for call in self.docker.call_args_list]
                self.assertEqual("restart" in actions, result == "stale")
                self.assertEqual(start.called, result in ("cold", "stale"))
        with self.assertRaises(ValueError):
            self.runner.resume_player()

    def test_both_profiles_are_offline_and_separate(self):
        self.assertNotEqual(self.live.vm, self.vm)
        with patch.object(device, "verify") as check:
            for sandbox in (self.runner, self.live):
                sandbox.prepare(Path("os"), Path("apk"), Path("obb"))
        self.assertEqual(check.call_count, 6)
        calls = [c.args for c in self.docker.call_args_list if c.args[0] == "run"]
        self.assertEqual(len(calls), 2)
        for args in calls:
            self.assertEqual(args[args.index("--network") + 1], "none")
            self.assertEqual(args[args.index("--dns") + 1], "127.0.0.1")
            self.assertTrue(set(args).isdisjoint({"-v", "--mount", "-p", "--privileged", "--device"}))

    def test_no_remote_docker_context_or_upload(self):
        with patch.dict(launch.os.environ, {"DOCKER_HOST": "ssh://example.org", "DOCKER_CONTEXT": ""}):
            with self.assertRaises(ValueError):
                launch.main(["build"])
        self.docker.assert_not_called()

    def test_foreign_or_connected_vm_is_refused(self):
        for variant in ("privileged", "network", "mount", "profile"):
            info = self.guest()
            if variant == "privileged":
                info["HostConfig"]["Privileged"] = True
            elif variant == "network":
                info["HostConfig"]["NetworkMode"] = "bridge"
            elif variant == "mount":
                info["Mounts"] = [{"Type": "bind"}]
            else:
                info["Config"]["Labels"] = {}
            self.inspect.return_value = info
            with self.assertRaises(ValueError):
                self.runner.start()
        self.docker.assert_not_called()

    def test_private_api_has_its_own_anonymous_save_volume(self):
        api = self.guest()
        api["HostConfig"]["NetworkMode"] = "container:guest-id"
        self.inspect.side_effect = [self.guest(), None, api, self.guest()]
        self.runner.start()
        server = self.docker.call_args_list[0].args
        self.assertEqual(server[server.index("-v") + 1], "/data")
        self.assertEqual(server[server.index("--network") + 1], "container:" + self.vm)
        self.assertNotIn("ireserver_saves", " ".join(server))
        with self.assertRaises(ValueError):
            self.runner.connect()

    def test_live_server_check_is_explicit_and_never_starts_api(self):
        self.inspect.return_value = self.guest("live")
        with patch.object(relay, "check_server") as check:
            self.live.start()
        check.assert_called_once_with()
        self.docker.assert_called_once_with("exec", self.live.vm, "python", "device.py", "start")

    def test_check_failure_stops_before_new_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "fake.iso"
            fake.write_bytes(b"not the official image")
            with self.assertRaises(ValueError):
                self.runner.prepare(fake, fake, fake)
        self.docker.assert_not_called()

    def test_start_resolves_and_uses_the_apks_launcher(self):
        component = device.PACKAGE + "/com.inca.security.DexProtect.LauncherActivity"
        for result in ("Status: ok", "Status: timeout"):
            with patch.object(device, "adb", side_effect=["priority=0\n" + component, result]) as adb:
                device.launch_app()
                self.assertEqual(adb.call_args.args[-2:], ("-n", component))
        with patch.object(device, "adb", return_value="other.pkg/.Main") as adb:
            with self.assertRaises(ValueError):
                device.launch_app()
            self.assertEqual(adb.call_count, 1)
        with patch.object(device, "adb", side_effect=[component, "Error: Activity not started"]):
            with self.assertRaises(RuntimeError):
                device.launch_app()

    def test_existing_install_never_gets_replaced(self):
        with patch.object(device, "verify"), patch.object(device, "adb") as adb:
            adb.return_value = "package:" + device.PACKAGE
            with self.assertRaises(ValueError):
                device.install()
            adb.assert_called_once_with("shell", "pm", "list", "packages", "-u", device.PACKAGE)

    def test_frame_does_not_overwrite_an_existing_file(self):
        self.inspect.return_value = self.guest()
        self.docker.return_value.stdout = b"P6\n1 1\n255\nabc"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "saved.ppm"
            output.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                self.runner.control("frame", SimpleNamespace(output=output))
            self.assertEqual(output.read_bytes(), b"existing")


class GameRelay(unittest.TestCase):
    def test_only_original_game_paths(self):
        for path in (relay.BOOT, relay.VERSION, "/patch/Android/251/bundle_version.txt",
                     "/patch/Android/251/0/localize.en", "/patch/Android/251/12/guild.10birds"):
            self.assertTrue(relay.allowed("GET", path))
        for method, path in (("GET", "/admin/players"), ("POST", "/admin/currency/adjust"),
                             ("GET", "/patch/Android/251/%2e%2e/admin"), ("POST", relay.BOOT),
                             ("CONNECT", "example.org:443"), ("GET", "http://example.org/"),
                             ("GET", "/patch/Android/251/0/file.exe"), ("GET", "/healthz")):
            self.assertFalse(relay.allowed(method, path))

    def test_relay_keeps_cookie_and_rejects_non_game_headers_and_routes(self):
        packet = ["POST", "/patch/", {"Cookie": "IREUD=sample", "X-Admin-Token": "denied",
                                     "Host": "example.org", "Authorization": "denied"},
                  b64encode(b"payload=test").decode()]
        denied = ["GET", "/admin", {}, ""]
        reader = BytesIO(b"".join(json.dumps(m).encode() + b"\n" for m in (packet, denied)))
        writer = BytesIO()
        with patch.object(relay, "upstream", return_value=(200, {"Set-Cookie": "IREUD=x"}, b"ok")) as send:
            relay.host(reader, writer)
        send.assert_called_once_with("POST", "/patch/", b"payload=test", {"Cookie": "IREUD=sample"})
        results = list(map(json.loads, writer.getvalue().splitlines()))
        self.assertEqual(results[0], [200, {"Set-Cookie": "IREUD=x"}, "b2s="])
        self.assertEqual(results[1][0], 502)

    def test_guest_preflight_uses_only_relayed_routes(self):
        def answer(method, path):
            self.assertTrue(relay.allowed(method, path))
            return 200, {}, {relay.BOOT: b"0", relay.VERSION: relay.PUBLIC}[path]
        with patch.object(relay, "upstream", side_effect=answer):
            relay.check_bootstrap()

    def test_wrong_profile_rejected(self):
        with patch.object(relay, "upstream", side_effect=[(200, {}, b"0"), (200, {}, b"http://127.0.0.1:8080/patch/")]):
            with self.assertRaises(ValueError):
                relay.check_server()


class GuestScreen(unittest.TestCase):
    def test_joystick_shares_the_screen_with_action_taps(self):
        first, move = device.display.joystick(set(), {"Up"})
        self.assertEqual(first[2:], [True, 1])
        self.assertEqual(move[2:], [None, 1])
        self.assertLess(move[1], first[1])
        self.assertEqual(device.display.joystick({"Up"}, {"Up"}), [])
        self.assertEqual(device.display.joystick({"Up"}, set())[0][2:], [False, 1])
        events = device.display.pointer_events(150, 400, False, 0, other_active=True)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["slot"], 0)

    def test_touchscreen_and_keyboard(self):
        events = device.display.pointer_events(0, 32767, True)
        self.assertEqual([e["type"] for e in events], ["btn", "mtt", "mtt", "mtt"])
        self.assertEqual(events[0]["data"], {"button": "touch", "down": True})
        self.assertEqual(events[1]["data"]["type"], "begin")
        self.assertEqual(events[-1]["data"]["value"], 32767)
        self.assertEqual(len(device.display.pointer_events(42, 227, None)), 3)
        end = device.display.pointer_events(42, 227, False, 1, other_active=True)
        self.assertEqual(len(end), 1)
        self.assertEqual(end[0]["data"]["tracking-id"], -1)
        self.assertEqual(device.display.key_codes("A"), ["shift", "a"])
        with self.assertRaises(ValueError):
            device.display.key_codes("F12")
        with self.assertRaises(ValueError):
            device.display.pointer_events(32768, 10, True)
        with self.assertRaises(ValueError):
            device.display.pointer_events(10, -1, None)

    def test_qmp_handles_asynchronous_messages(self):
        from unittest.mock import Mock
        stream = Mock()
        stream.readline.side_effect = [b'{"event":"RESUME"}\n', b'{"return":{}}\n']
        self.assertEqual(device.display.qmp(stream, "qmp_capabilities"), {})
        msg = json.loads(stream.write.call_args.args[0])
        self.assertEqual(msg["execute"], "qmp_capabilities")
        stream.readline.side_effect = [b'{"error":{"desc":"no screen"}}\n']
        with self.assertRaisesRegex(RuntimeError, "no screen"):
            device.display.qmp(stream, "screendump")


class LoopbackProtocol(unittest.TestCase):
    def test_real_http_game_path_round_trip_over_relay_pipe(self):
        # Use ephemeral loopback and an in-memory response in place of a live account.
        import http.client
        from http.server import ThreadingHTTPServer
        import io
        from threading import Thread
        source = SimpleNamespace(buffer=BytesIO(b'[200,{"Set-Cookie":"IREUD=test"},"T0s="]\n'))
        wire = io.StringIO()
        with ThreadingHTTPServer(("127.0.0.1", 0), relay.GameHandler) as server:
            worker = Thread(target=server.handle_request, daemon=True)
            with patch.object(sys, "stdin", source), patch.object(sys, "stdout", wire):
                worker.start()
                connection = http.client.HTTPConnection(*server.server_address, timeout=3)
                try:
                    connection.request("POST", "/patch/", b"payload=fixture",
                                       {"Cookie": "IREUD=test", "Authorization": "redacted"})
                    result = connection.getresponse()
                    self.assertEqual((result.status, result.read(), result.getheader("Set-Cookie")),
                                     (200, b"OK", "IREUD=test"))
                finally:
                    connection.close()
                worker.join(2)
        self.assertEqual(json.loads(wire.getvalue()), [
            "POST", "/patch/", {"Cookie":"IREUD=test"}, b64encode(b"payload=fixture").decode()])
