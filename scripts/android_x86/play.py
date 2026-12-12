"""Open the live, offline Ire guest and keep the game-only relay attached."""
import argparse
import fcntl
from contextlib import nullcontext
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

import launch
import audio_output

# device.py allows up to 20 minutes for an individual APK or OBB transfer.
# Give a first installation time to finish even after the viewer closes.
ACTION_SECONDS = {"status": 60, "play": 30 * 60}
DOCKER_GRACE = 30


def game_action(vm, name, **kwargs):
    # Stopping docker exec alone doesn't stop an in-guest command. Bound both
    # sides, letting Debian's timeout finish its process group first.
    seconds = ACTION_SECONDS[name]
    command = ["docker", "exec", vm, "timeout", "--kill-after=10", str(seconds),
               "python", "device.py", name]
    result = subprocess.run(command, timeout=seconds + DOCKER_GRACE, **kwargs)
    if result.returncode == 124:
        raise subprocess.TimeoutExpired(command, seconds)
    return result


def load_game(vm, relay, closed, errors):
    """Wait for Android on first boot. The display stays interactive during setup."""
    try:
        for _ in range(240):
            if closed.is_set():
                return
            if relay.poll() is not None:
                errors.append("The local connection closed. Check the server and close any other Ire window.")
                break
            result = game_action(vm, "status", capture_output=True)
            if closed.is_set():
                return
            if result.returncode == 0:
                print("Android is ready. Checking the local installation.", flush=True)
                if game_action(vm, "play").returncode:
                    errors.append("Could not start the Android app. Review the installation message above.")
                break
            closed.wait(4)
        else:
            errors.append("Android has not finished starting. Check the emulator window.")
    except subprocess.TimeoutExpired:
        errors.append("Android setup timed out. Check Docker Desktop and reopen Play Ire.")
    except OSError as exc:
        errors.append(f"Could not reach Docker Desktop. {exc}")
    for line in errors:
        print(line, file=sys.stderr, flush=True)


def disconnect(connection):
    if connection.poll() is None:
        connection.send_signal(signal.SIGINT)
        try:
            connection.wait(timeout=6)
        except subprocess.TimeoutExpired:
            connection.terminate()
            try:
                connection.wait(timeout=3)
            except subprocess.TimeoutExpired:
                connection.kill()


def play(iso, client):
    state = launch.ROOT / ".runtime"
    state.mkdir(mode=0o700, exist_ok=True)
    with (state / "player.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Play Ire is already open.") from exc
        play_session(iso, client)


def play_session(iso, client):
    launch.require_local_docker()
    live = launch.Sandbox(live=True)
    audio = os.environ.get("IRE_GUEST_AUDIO", "1") == "1" and sys.platform == "darwin"
    if subprocess.run(["./scripts/ire", "status"], cwd=launch.ROOT, capture_output=True).returncode:
        subprocess.run(["./scripts/ire", "resume"], cwd=launch.ROOT, check=True)
    launch.relay.check_server()
    if live.state(live.vm) is None:
        if subprocess.run(["docker", "image", "inspect", launch.RUNTIME], capture_output=True).returncode:
            launch.main(["--use-live-server", "build"])
        live.prepare(iso, client / (launch.device.PACKAGE + ".apk"), client / launch.device.EXPANSION)
    live.resume_player(audio=audio)
    print("Keep this window open while playing. Local rewards are at http://127.0.0.1:8080/local-shop",
          flush=True)
    args = [sys.executable, "-B", str(launch.HERE / "launch.py"), "--use-live-server", "connect"]
    with subprocess.Popen(args) as connection:
        closed = threading.Event()
        errors = []
        loader = None
        try:
            # Only a viewer that attached its own relay may pause the guest.
            for _ in range(20):
                if connection.poll() is not None:
                    raise RuntimeError("Could not attach the game connection. Close any other Ire window.")
                check = subprocess.run(["docker", "exec", live.vm, "python", "-c",
                                        "import relay;relay.check_bootstrap()"], capture_output=True, timeout=45)
                if check.returncode == 0:
                    break
                time.sleep(.2)
            else:
                raise RuntimeError("The Android guest could not reach the local Ire server.")
            loader = threading.Thread(target=load_game, args=(live.vm, connection, closed, errors), daemon=True)
            loader.start()
            with (audio_output.playback(live.vm) if audio else nullcontext()):
                launch.display.view(live.vm)
        finally:
            closed.set()
            try:
                # Stop polling, but keep the relay and player.lock through an
                # in-flight installation or launch so reopening cannot race it.
                if loader and loader.is_alive():
                    loader.join(timeout=1)
                    if loader.is_alive():
                        print("Finishing Android setup. Keep Terminal open until it finishes.", flush=True)
                        loader.join(timeout=ACTION_SECONDS["play"] + DOCKER_GRACE + 5)
                        if loader.is_alive():
                            errors.append("Android setup did not stop. Check Docker Desktop before reopening.")
            finally:
                disconnect(connection)
            if loader and not errors and live.state(live.vm)["State"]["Running"]:
                launch.docker("pause", live.vm, stdout=subprocess.DEVNULL, timeout=15)
                print("Android suspended. Reopen Play Ire to resume.", flush=True)
        if errors:
            raise RuntimeError(errors[0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--client", type=Path, required=True)
    opts = parser.parse_args()
    try:
        play(opts.iso, opts.client)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
