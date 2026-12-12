"""Exercise viewer shutdown without Docker, Android or a live server."""
from contextlib import redirect_stderr, redirect_stdout
import fcntl
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import play


class PlayerShutdown(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))
        self.enterContext(patch.dict(play.os.environ, IRE_GUEST_AUDIO="0"))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.lock = root / ".runtime" / "player.lock"
        self.enterContext(patch.object(play.launch, "ROOT", root))
        self.enterContext(patch.object(play.launch, "require_local_docker"))
        self.enterContext(patch.object(play.launch.relay, "check_server"))
        self.live = self.enterContext(patch.object(play.launch, "Sandbox")).return_value
        self.live.vm = "ire-x86-live"
        self.live.state.return_value = {"State": {"Running": True}}
        self.run = self.enterContext(patch.object(play.subprocess, "run"))
        self.run.return_value = SimpleNamespace(returncode=0)
        proc = self.enterContext(patch.object(play.subprocess, "Popen"))
        self.relay = proc.return_value.__enter__.return_value
        self.relay.poll.return_value = None
        self.view = self.enterContext(patch.object(play.launch.display, "view"))
        self.docker = self.enterContext(patch.object(play.launch, "docker"))

    def close_during(self, action):
        # Model a command that outlasts the initial short wait. The real
        # loader thread is released only during the second join.
        started = threading.Event()
        finish = threading.Event()
        events = []
        case = self

        class SlowLoader(threading.Thread):
            def join(self, timeout=None):
                case.assertIsNotNone(timeout)
                if timeout == 1:
                    return
                case.relay.send_signal.assert_not_called()
                with case.lock.open("a") as other:
                    with case.assertRaises(BlockingIOError):
                        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                finish.set()
                super().join(timeout=3)

        def run(command, **kwargs):
            if command[-2] == "device.py":
                events.append(command[-1])
                if command[-1] == action:
                    started.set()
                    if finish.wait(3):
                        events.append("finished")
            return SimpleNamespace(returncode=0)

        self.run.side_effect = run
        self.view.side_effect = lambda vm: self.assertTrue(started.wait(3))
        self.relay.send_signal.side_effect = lambda sig: events.append("disconnect")
        self.docker.side_effect = lambda name, *args, **kwargs: events.append(name)
        fake_threads = SimpleNamespace(Thread=SlowLoader, Event=threading.Event)
        with patch.object(play, "threading", fake_threads):
            try:
                play.play(None, None)
            finally:
                finish.set()
        with self.lock.open("a") as other:
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.assertIn("Keep Terminal open", self.log.getvalue())
        return events

    def test_early_close_keeps_lock_and_relay_until_install_finishes(self):
        self.assertEqual(self.close_during("play"),
                         ["status", "play", "finished", "disconnect", "pause"])

    def test_close_during_readiness_does_not_start_an_install(self):
        self.assertEqual(self.close_during("status"), ["status", "finished", "disconnect", "pause"])

    def test_guest_and_host_deadlines_report_failure_without_false_suspension(self):
        started = threading.Event()

        def run(command, **kwargs):
            if command[-1] == "play":
                started.set()
                raise subprocess.TimeoutExpired(command, kwargs["timeout"])
            return SimpleNamespace(returncode=0)

        self.run.side_effect = run
        self.view.side_effect = lambda vm: self.assertTrue(started.wait(3))
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            play.play(None, None)
        self.relay.send_signal.assert_called_once()
        self.docker.assert_not_called()
        for action in ("status", "play"):
            call = next(c for c in self.run.call_args_list if c.args[0][-2:] == ["device.py", action])
            self.assertEqual(call.args[0][3:6], ["timeout", "--kill-after=10", str(play.ACTION_SECONDS[action])])
            self.assertGreater(call.kwargs["timeout"], play.ACTION_SECONDS[action] + 10)
        self.run.side_effect = None
        self.run.return_value = SimpleNamespace(returncode=124)
        with self.assertRaises(subprocess.TimeoutExpired):
            play.game_action(self.live.vm, "play")

    def test_bootstrap_failure_reaps_stuck_relay_without_pausing_guest(self):
        timeout = subprocess.TimeoutExpired("probe", 45)
        self.run.side_effect = [SimpleNamespace(returncode=0), timeout]
        self.relay.wait.side_effect = timeout
        with self.assertRaises(subprocess.TimeoutExpired):
            play.play(None, None)
        self.view.assert_not_called()
        self.docker.assert_not_called()
        self.relay.send_signal.assert_called_once()
        self.relay.terminate.assert_called_once()
        self.relay.kill.assert_called_once()
