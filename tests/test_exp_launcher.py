"""Dry-only coverage. Nothing launches a container, emulator or audio device."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import call, patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import device
import solo
import solo_device as guest


class EditionBoot(unittest.TestCase):
    def setUp(self):
        guard = redirect_stdout(StringIO())
        guard.__enter__()
        self.addCleanup(guard.__exit__, None, None, None)
        self.manifest = {k: device.CHECKS[v][1] for k, v in guest.FILES.items()}
        self.manifest["client.apk"] = "1" * 64
        self.docker = self.mock(solo, "docker")
        self.inspect = self.mock(solo.launch, "inspect_container")
        self.exec = self.mock(solo, "guest", return_value=SimpleNamespace(returncode=0))
        self.run = self.mock(solo.subprocess, "run", side_effect=AssertionError("Unexpected process"))

    def mock(self, module, name, **kwargs):
        handle = patch.object(module, name, **kwargs)
        self.addCleanup(handle.stop)
        return handle.start()

    def machine(self, api=False):
        return {"Id": "guest-id",
                "Config": {"Labels": {solo.LABEL: "1"}, "Image": solo.IMAGE if api else solo.RUNTIME,
                           "Env": list(solo.ENV) if api else []},
                "HostConfig": {"NetworkMode": "container:guest-id" if api else "none",
                               "CapDrop": ["ALL"], "ReadonlyRootfs": api},
                "NetworkSettings": {"Networks": {} if api else {"none": {}}},
                "Mounts": ([{"Type": "volume", "Name": solo.VOLUME, "Destination": "/data"}]
                           if api else []), "State": {"Running": True}}

    def test_isolated_launch_contract(self):
        vm, api = solo.machine_args(), solo.server_args()
        self.assertEqual(vm[vm.index("--network")+1], "none")
        self.assertEqual(api[api.index("--network")+1], "container:ire-solo-edition")
        self.assertEqual(vm[-1], "ire-solo-graphics:local")
        self.assertEqual(api[-1], "ire-solo-edition-server:local")
        self.assertIn("type=volume,src=ire-solo-edition-saves,dst=/data", api)
        self.assertIn("IRE_EDITION_SOLO=1", api)
        self.assertIn("IRE_SOLO=1", api)
        self.assertIn("IRE_DB_PATH=/data/players.json", api)
        for command in vm, api:
            self.assertIn("--pull=never", command)
            self.assertIn("no-new-privileges", command)
            self.assertEqual(command[command.index("--cap-drop")+1], "ALL")
            self.assertFalse(set(command) & {"-p", "--privileged", "--publish", "-v", "--device"})

    def test_foreign_state_or_wrong_save_cannot_be_used(self):
        vm = self.machine()
        for path, key, value in [("Config", "Labels", {}), ("HostConfig", "NetworkMode", "bridge"),
                                 ("HostConfig", "Privileged", True),
                                 ("HostConfig", "PortBindings", {"8080/tcp": []})]:
            bad = self.machine()
            bad[path][key] = value
            self.inspect.return_value = bad
            with self.assertRaises(ValueError):
                solo.checked_state(solo.VM)
        api = self.machine(api=True)
        api["Mounts"][0]["Name"] = "any-other-save"
        self.inspect.return_value = api
        with self.assertRaises(ValueError):
            solo.checked_state(solo.API, vm)
        self.docker.assert_not_called()

    def test_verified_manifest_uses_relative_payload_without_docker(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            path = folder / "sha256.json"
            path.write_text(json.dumps(self.manifest))
            with patch.object(solo, "EDITION", folder), patch.object(
                    solo, "checksum", side_effect=lambda f:self.manifest[f.name]):
                solo.main(["--check"])
            self.assertFalse((folder / ".runtime").exists())
            self.manifest["client.obb"] = "0" * 64
            path.write_text(json.dumps(self.manifest))
            with self.assertRaises(ValueError):
                guest.manifest(path)
        self.docker.assert_not_called()
        self.run.assert_not_called()

    def test_foreign_volume_is_never_adopted(self):
        self.run.side_effect = None
        for meta in [{"Labels": {}}, {"Options": {"device": "/private"}}, {"Driver": "foreign"}]:
            volume = dict(Name=solo.VOLUME, Driver="local", Options={}, Labels={solo.LABEL: "1"})
            volume.update(meta)
            self.run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps([volume]))
            with self.assertRaises(ValueError):
                solo.check_volume()
        self.docker.assert_not_called()

    def test_cold_start_and_interrupted_copy_recovery(self):
        self.mock(solo, "check_volume")
        verify = self.mock(solo, "verify")
        self.mock(solo, "query", side_effect=["cold", ""])
        self.inspect.side_effect = [None, None, self.machine(), None]
        solo.provision(self.manifest, audio=True)
        verify.assert_called_once_with(self.manifest)
        self.assertIn(call(*solo.machine_args()), self.docker.call_args_list)
        self.assertIn(call(*solo.server_args()), self.docker.call_args_list)
        self.assertIn(call("verify", seconds=600), self.exec.call_args_list)
        self.assertIn(call("start", seconds=300, audio=True), self.exec.call_args_list)
        self.assertIn(call("cp", str(solo.EDITION / "client.obb"),
                           solo.VM + ":/vm/client.obb", timeout=1200), self.docker.call_args_list)

    def test_resuming_an_owned_guest_preserves_disk_and_api(self):
        self.mock(solo, "check_volume")
        self.mock(solo, "query", side_effect=["ready", json.dumps(self.manifest)])
        vm, api = self.machine(), self.machine(api=True)
        vm["State"]["Paused"] = True
        self.inspect.side_effect = [vm, api, vm, api]
        solo.provision(self.manifest, audio=True)
        self.assertIn(call("unpause", solo.VM), self.docker.call_args_list)
        self.assertFalse(any(c.args[0] in ("run", "stop", "restart", "rm")
                             for c in self.docker.call_args_list))
        self.exec.assert_called_once_with("server", capture=True)

    def test_verified_system_ui_freeze_uses_cold_boot(self):
        self.mock(solo, "check_volume")
        self.mock(solo, "query", side_effect=["ready", json.dumps(self.manifest)])
        self.mock(solo.time, "sleep")
        vm, api = self.machine(), self.machine(api=True)
        vm["State"]["Paused"] = True
        off = self.machine(api=True)
        off["State"]["Running"] = False
        self.inspect.side_effect = [vm, api, vm, off]
        self.docker.return_value = "  mCurrentFocus=Window{a6fe94e u0 Application Not Responding: com.android.systemui}\n"
        raw = b'{"players":{"test":{"character_sn":1,"quests":{}}}}'
        self.mock(solo.subprocess, "check_output", return_value=raw)
        with tempfile.TemporaryDirectory() as tmp, patch.object(solo, "EDITION", Path(tmp)):
            solo.provision(self.manifest, audio=True)
            backups = list(Path(tmp, ".runtime", "backups").glob("*.json"))
            self.assertEqual([p.read_bytes() for p in backups], [raw])
        self.assertIn(call("restart", "-t", "3", solo.VM), self.docker.call_args_list)
        self.assertIn(call("start", seconds=300, audio=True), self.exec.call_args_list)
        self.assertFalse(any("rm" in c.args for c in self.docker.call_args_list))

    def test_resumed_activity_is_not_enough_to_reboot(self):
        vm, api = self.machine(), self.machine(api=True)
        vm["State"]["Paused"] = True
        self.mock(solo.time, "sleep")
        block = "mCurrentFocus=Window{a6fe94e u0 Application Not Responding: com.android.systemui}"
        normal = "mCurrentFocus=Window{adcd6fa u0 " + guest.ACTIVITY + "}"
        for screen in [normal, "mCurrentFocus=null", block.replace("systemui","systemui.other"),
                       block.replace("mCurrentFocus","mLastFocus"), block.replace("com.android.systemui",guest.PACKAGE)]:
            self.docker.return_value = screen
            self.assertFalse(solo.blocked_by_system_ui(vm, api))
        self.docker.side_effect = [block, normal]
        self.assertFalse(solo.blocked_by_system_ui(vm, api))
        self.docker.side_effect = None
        self.docker.return_value = block
        with patch.object(solo.subprocess, "check_output") as read:
            for part in ['"battle":{"mode":"rift"}', '"quests":{"active":1}']:
                read.return_value = ('{"players":{"a":{"character_sn":1,' + part + '}}}').encode()
                self.assertFalse(solo.blocked_by_system_ui(vm, api))
            vm["State"]["Paused"] = False
            self.assertFalse(solo.blocked_by_system_ui(vm, api))
            self.assertEqual(read.call_count, 2)
        self.assertFalse(any("sync" in c.args for c in self.docker.call_args_list))

    def test_resume_revalidates_focus_and_the_saved_character_after_sync(self):
        vm, api = self.machine(), self.machine(api=True)
        vm["State"]["Paused"] = True
        block = "mCurrentFocus=Window{abc u0 Application Not Responding: com.android.systemui}"
        raw = b'{"players":{"a":{"character_sn":1}}}'
        battle = b'{"players":{"a":{"character_sn":1,"battle":{"mode":"rift"}}}}'
        self.mock(solo.time, "sleep")
        self.mock(solo, "write_backup", return_value=Mock(read_bytes=Mock(return_value=raw)))
        read = self.mock(solo.subprocess, "check_output", side_effect=[raw, battle, raw, raw])
        self.docker.side_effect = [block,block,"",block,block,block,"","mCurrentFocus=null",
                                   block,block,OSError("sync failed")]
        self.assertFalse(solo.blocked_by_system_ui(vm, api))
        self.assertEqual(read.call_count, 2)
        self.assertFalse(solo.blocked_by_system_ui(vm, api))
        with self.assertRaises(OSError):
            solo.blocked_by_system_ui(vm, api)
        self.assertEqual(read.call_count, 4)
        self.assertFalse(any("restart" in c.args for c in self.docker.call_args_list))

    def test_transient_probe_error_does_not_disable_later_confirmation(self):
        import threading
        closed, retry = Mock(), threading.Event()
        closed.wait.return_value = closed.is_set.return_value = False
        check = self.mock(solo, "blocked_by_system_ui", side_effect=[OSError("timeout"), False, True])
        solo.watch_resume((self.machine(), self.machine(api=True)), closed, retry)
        self.assertEqual(check.call_count, 3)
        self.assertTrue(retry.is_set())

    def test_delayed_dialog_on_resume_is_checked_and_retried_once(self):
        import threading
        vm, api = self.machine(), self.machine(api=True)
        vm["State"]["Paused"] = True
        closed = Mock()
        closed.wait.return_value = closed.is_set.return_value = False
        retry = threading.Event()
        check = self.mock(solo, "blocked_by_system_ui", side_effect=[False, False, True])
        solo.watch_resume((vm, api), closed, retry)
        self.assertEqual(check.call_count, 3)
        self.assertTrue(retry.is_set())
        retry.clear()
        closed.wait.return_value = True
        solo.watch_resume((vm, api), closed, retry)
        self.assertFalse(retry.is_set())
        closed.wait.return_value = False
        check.side_effect = RuntimeError("backup unavailable")
        solo.watch_resume((vm, api), closed, retry)
        self.assertFalse(retry.is_set())

    def test_slow_resume_allows_one_recovery_and_normal_user_close(self):
        provision = self.mock(solo, "provision", return_value=(self.machine(),self.machine(api=True)))
        self.mock(solo, "backup_after_pause")
        self.mock(solo, "watch_resume")
        self.mock(solo, "launch_game")
        view = self.mock(solo.display, "view", side_effect=["recover", None, None])
        self.inspect.return_value = self.machine()
        with patch.dict(solo.os.environ, IRE_GUEST_AUDIO="0"):
            solo.session(self.manifest)
            self.assertEqual(view.call_count,2)
            self.assertEqual(provision.call_count,2)
            self.assertEqual(view.call_args_list[-1],call(solo.VM))
            solo.session(self.manifest)
            self.assertEqual(view.call_count,3)
            self.assertEqual(provision.call_count,3)

    def test_stale_qemu_restarts_only_the_dedicated_guest(self):
        self.mock(solo, "check_volume")
        self.mock(solo, "query", side_effect=["stale", json.dumps(self.manifest)])
        vm, api = self.machine(), self.machine(api=True)
        off = self.machine(api=True)
        off["State"]["Running"] = False
        self.inspect.side_effect = [vm, api, vm, off]
        solo.provision(self.manifest, audio=True)
        self.assertEqual([c for c in self.docker.call_args_list if c.args[0] != "cp"],
                         [call("stop", "-t", "15", solo.API), call("restart", "-t", "3", solo.VM),
                          call("start", solo.API)])

    def test_prepare_no_viewer_and_manual_close_suspends(self):
        provision = self.mock(solo,"provision")
        backup = self.mock(solo, "backup_after_pause")
        view = self.mock(solo.display, "view")
        self.inspect.return_value = self.machine()
        with patch.dict(solo.os.environ, IRE_GUEST_AUDIO="0"):
            solo.session(self.manifest, prepare=True)
            provision.assert_called_once_with(self.manifest, audio=True)
            self.assertIn(call("play", seconds=1800), self.exec.call_args_list)
            view.assert_not_called()
            backup.assert_not_called()
            self.docker.assert_not_called()
            solo.session(self.manifest)
        view.assert_called_once_with(solo.VM)
        self.docker.assert_called_once_with("pause", solo.VM)
        backup.assert_called_once_with()

    def test_edition_obb_and_activity(self):
        for key in ("PACKAGE", "EXPANSION", "OBB_DIR", "OBB_PATH", "CHECKS"):
            self.mock(device, key, new=getattr(device, key))
        guest.configure(self.manifest)
        self.assertEqual(device.OBB_PATH,
                         "/sdcard/Android/obb/local.ire.solo/main.132.local.ire.solo.obb")
        self.mock(device,"require_guest")
        self.mock(guest.relay, "check_server")
        self.mock(device,"expansion_size",return_value=device.OBB_SIZE)
        self.mock(guest.time, "sleep")
        foreground = "mResumedActivity: ActivityRecord{u0 " + guest.ACTIVITY + " t42}"
        adb = self.mock(device,"adb",side_effect=["", "", "", "package:local.ire.solo",
            "package:/data/app/local.ire.solo-QMJ9tw==/base.apk",
            self.manifest["client.apk"] + "  /data/app/local.ire.solo-QMJ9tw==/base.apk",
            "", "", "Status: timeout", foreground, foreground])
        guest.play()
        grants = [c.args for c in adb.call_args_list if c.args[:3] == ("shell", "pm", "grant")]
        self.assertEqual(grants, [("shell", "pm", "grant", "local.ire.solo",
                                   "android.permission.READ_EXTERNAL_STORAGE")])
        self.assertEqual(adb.call_args_list[:3], [
            call("shell", "settings", "put", "system", "screen_off_timeout", "2147483647"),
            call("shell", "input", "keyevent", "KEYCODE_WAKEUP"),
            call("shell", "wm", "dismiss-keyguard")])
        self.assertEqual(adb.call_args_list[8].args[-1],
                         "local.ire.solo/com.unity3d.player.UnityPlayerActivity")

    def test_wake_before_install_and_before_resuming_foreground_app(self):
        self.mock(device, "require_guest")
        self.mock(guest.relay, "check_server")
        self.mock(guest, "check_package")
        self.mock(guest, "foreground", return_value=True)
        install = self.mock(device, "install")
        adb = self.mock(device, "adb", side_effect=["", "", "", "", "", "", "", "",
                                                   "package:local.ire.solo", ""])
        guest.play()
        guest.play()
        install.assert_called_once()
        self.assertEqual(adb.call_args_list[:3], adb.call_args_list[5:8])
        self.assertEqual(adb.call_args_list[6], call("shell", "input", "keyevent", "KEYCODE_WAKEUP"))
        self.assertEqual(adb.call_args_list[7], call("shell", "wm", "dismiss-keyguard"))

    def image_fixture(self, extra_tag=False):
        import io
        import tarfile
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        archive = root / "offline-images.tar.gz"
        rows = [{"RepoTags": [solo.RUNTIME]}, {"RepoTags": ["docker.io/library/" + solo.IMAGE]}]
        if extra_tag:
            rows.append({"RepoTags": ["unrelated:local"]})
        payload = json.dumps(rows).encode()
        with tarfile.open(archive, mode="w:gz") as bundle:
            info = tarfile.TarInfo("manifest.json")
            info.size = len(payload)
            bundle.addfile(info, io.BytesIO(payload))
        ids = ["sha256:" + n*64 for n in ("1", "2")]
        (root / "images.json").write_text(json.dumps(
            {solo.RUNTIME:ids[0], solo.IMAGE:ids[1], "archive": solo.checksum(archive)}))
        self.mock(solo, "EDITION", new=root)
        return ids, archive

    def test_no_archive_access_for_verified_existing_images(self):
        ids, archive = self.image_fixture()
        archive.unlink()
        self.mock(solo, "inspect_image", side_effect=ids)
        digest = self.mock(solo, "checksum")
        solo.ensure_images()
        digest.assert_not_called()
        self.docker.assert_not_called()

    def test_missing_image_verified_offline_load_and_id_recheck(self):
        ids, archive = self.image_fixture()
        absent = [ids[0], None]
        inspect = self.mock(solo, "inspect_image", side_effect=absent + absent + ids)
        solo.ensure_images()
        self.assertEqual(inspect.call_args_list, [call(solo.RUNTIME), call(solo.IMAGE)] * 3)
        self.docker.assert_called_once_with("image", "load", "-i", str(archive), timeout=1200)

    def test_corrupt_archive_or_tag_conflict_never_loaded(self):
        ids, archive = self.image_fixture()
        with patch.object(solo, "inspect_image", side_effect=[None, "sha256:" + "3"*64]):
            with self.assertRaisesRegex(ValueError, "different image"):
                solo.ensure_images()
        with patch.object(solo, "inspect_image", side_effect=[None, ids[1], "wrong"]):
            with self.assertRaisesRegex(ValueError, "different image"):
                solo.ensure_images()
        archive.write_bytes(b"truncated")
        with patch.object(solo, "inspect_image", return_value=None):
            with self.assertRaisesRegex(ValueError, "checksum"):
                solo.ensure_images()
        self.docker.assert_not_called()

    def test_extra_archive_tag_or_bad_engine_never_loaded(self):
        self.image_fixture(extra_tag=True)
        with patch.object(solo, "inspect_image", return_value=None):
            with self.assertRaisesRegex(ValueError, "unexpected image tags"):
                solo.ensure_images()
        self.run.side_effect = [
            SimpleNamespace(returncode=1, stderr="Error response from daemon: No such image: example"),
            SimpleNamespace(returncode=1, stderr="Cannot connect to daemon")]
        self.assertIsNone(solo.inspect_image(solo.IMAGE))
        with self.assertRaises(RuntimeError):
            solo.inspect_image(solo.IMAGE)
        self.docker.assert_not_called()

    def test_restored_id_must_match_before_guest_start(self):
        ids, archive = self.image_fixture()
        with patch.object(solo, "inspect_image", side_effect=[None,None,None,None,ids[0],"wrong"]):
            with self.assertRaisesRegex(ValueError, "different image"):
                solo.ensure_images()
        self.docker.assert_called_once_with("image", "load", "-i", str(archive), timeout=1200)

    def backup_fixture(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.mock(solo, "EDITION", new=root)
        self.raw = b'{"players":{"a":{"character_sn":10001},"old":{"character_sn":0}},"guilds":{}}\n'
        return root / ".runtime" / "backups"

    def test_private_atomic_snapshot_preserves_bytes_without_restoring(self):
        folder = self.backup_fixture()
        folder.mkdir(parents=True, mode=0o755)
        vm, api = self.machine(), self.machine(api=True)
        vm["State"]["Paused"] = True
        api["Id"] = "verified-private-server"
        self.inspect.side_effect = [vm, api]
        volume = self.mock(solo, "check_volume")
        self.run.side_effect = None
        self.run.return_value = SimpleNamespace(stdout=self.raw)
        solo.backup_after_pause()
        volume.assert_called_once_with(required=True)
        self.run.assert_called_once_with(
            ["docker", "exec", api["Id"], "cat", "/data/players.json"],
            capture_output=True, timeout=20, check=True)
        snapshot, = folder.iterdir()
        self.assertRegex(snapshot.name, r"^ire-\d{8}T\d{6}-\d{6}Z-" + solo.checksum(snapshot) + r"\.json$")
        self.assertEqual(snapshot.read_bytes(), self.raw)
        self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        self.docker.assert_not_called()

    def test_first_screen_close_before_database_creation(self):
        folder = self.backup_fixture()
        vm, api = self.machine(), self.machine(api=True)
        vm["State"]["Paused"] = True
        self.inspect.side_effect = [vm, api, vm, api]
        self.mock(solo, "check_volume")
        self.run.side_effect = [
            solo.subprocess.CalledProcessError(1, "cat", stderr=b"cat: /data/players.json: No such file or directory\n"),
            solo.subprocess.CalledProcessError(1, "cat", stderr=b"cat: /data/players.json: Permission denied\n")]
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            solo.backup_after_pause()
            self.assertIn("No character save", out.getvalue())
            self.assertEqual("", err.getvalue())
            solo.backup_after_pause()
        self.assertIn("Could not make", err.getvalue())
        self.assertFalse(folder.exists())

    def test_empty_uncreated_and_ambiguous_backups(self):
        folder = self.backup_fixture()
        for payload in (b"", b" ", b'{"players":{}}', b'{"players":{"test":{"character_sn":0}}}'):
            self.assertIsNone(solo.write_backup(payload))
        for payload in (b"{", b'{"players":{"a":{"character_sn":true}}}',
                        b'{"players":{"one":{"character_sn":1},"two":{"character_sn":2}}}'):
            with self.assertRaises(ValueError):
                solo.write_backup(payload)
        self.assertFalse(folder.exists())

    def test_failed_backup_cleans_partial_file_without_overwriting_or_following_links(self):
        folder = self.backup_fixture()
        prior = solo.write_backup(self.raw)
        for method in ("fsync", "link"):
            with patch.object(solo.os, method, side_effect=OSError("unavailable")):
                with self.assertRaises(OSError):
                    solo.write_backup(self.raw)
            self.assertEqual(list(folder.iterdir()), [prior])
            self.assertEqual(prior.read_bytes(), self.raw)
        renamed = folder.with_name("private")
        folder.rename(renamed)
        folder.symlink_to(renamed, target_is_directory=True)
        with self.assertRaises(OSError):
            solo.write_backup(self.raw)
        self.assertEqual(len(list(renamed.iterdir())), 1)

    def test_failed_pause_skips_backup_and_server_error_is_nonfatal(self):
        folder = self.backup_fixture()
        self.mock(solo,"provision")
        self.mock(solo.display,"view")
        vm = self.machine()
        self.inspect.return_value = vm
        self.docker.side_effect = OSError("cannot pause")
        with patch.dict(solo.os.environ, IRE_GUEST_AUDIO="0"), patch.object(
                solo, "backup_after_pause") as backup:
            with self.assertRaises(OSError):
                solo.session(self.manifest)
            backup.assert_not_called()
        solo.backup_after_pause()
        self.run.assert_not_called()
        vm["State"]["Paused"] = True
        self.inspect.side_effect = [vm, self.machine(api=True)]
        self.mock(solo, "check_volume")
        self.run.side_effect = OSError("private diagnostics")
        messages = StringIO()
        with redirect_stderr(messages):
            solo.backup_after_pause()
        self.assertIn("backup", messages.getvalue())
        self.assertNotIn("private diagnostics", messages.getvalue())
        self.assertFalse(folder.exists())
