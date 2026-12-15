"""Launch or resume the private offline edition. No original profile is opened."""
import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import re
import secrets
import tarfile
from pathlib import Path
import subprocess
import sys
import threading
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SERVER = HERE.parents[1]
EDITION = SERVER.parent
sys.path.insert(0, str(HERE))
import audio_output
import display
import launch
from solo_device import FILES, manifest

VM = "ire-solo-edition"
API = VM + "-api"
VOLUME = VM + "-saves"
IMAGE = VM + "-server:local"
LABEL = "local.ire.solo.edition"
RUNTIME = "ire-solo-graphics:local"
LABEL_ARG = LABEL + "=1"
GUEST_FILES = ("device.py", "solo_device.py", "relay.py", "audio_output.py", "display.py", "graphics.py")
NETWORK = "container:" + VM
ENV = ("IRE_SOLO=1", "IRE_EDITION_SOLO=1", "IRE_GUILD_RELOAD=1", "IRE_CAMPAIGN_GRACE_SECONDS=3600",
       "IRE_DB_PATH=/data/players.json", "IRE_PUBLIC_URL=http://10.0.2.2:8080")


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4*1024*1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(values):
    for filename in FILES:
        if checksum(EDITION / filename) != values[filename]:
            raise ValueError(f"{filename} does not match this edition. No installation was attempted.")


def docker(*args, timeout=120):
    return launch.docker(*args, timeout=timeout, text=True, stdout=subprocess.PIPE).stdout.strip()


def image_ids():
    metadata = json.loads((EDITION / "images.json").read_text(encoding="utf-8"))
    names = (RUNTIME, IMAGE)
    if (not isinstance(metadata, dict) or set(metadata) != {*names, "archive"} or
            not all(isinstance(metadata[k], str) for k in metadata) or
            not re.fullmatch("[0-9a-f]{64}", metadata["archive"]) or
            not all(re.fullmatch("sha256:[0-9a-f]{64}", metadata[k]) for k in names)):
        raise ValueError("Incomplete offline image metadata.")
    return metadata


def inspect_image(name):
    result = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", name],
                            capture_output=True, text=True, timeout=40)
    if result.returncode:
        if "no such image" in result.stderr.lower() or "no such object" in result.stderr.lower():
            return None
        raise RuntimeError(f"Docker cannot inspect the local image {name}.")
    return result.stdout.strip()


def archive_tags(archive):
    # Read Docker's own table without extracting any layers into the host.
    # This is needed only when one of the two edition images is missing.
    with tarfile.open(archive, mode="r|gz") as bundle:
        for member in bundle:
            if member.name not in ("manifest.json", "./manifest.json"):
                continue
            if not member.isfile() or member.size > 1024 * 1024:
                break
            rows = json.loads(bundle.extractfile(member).read())
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                break
            return {tag.removeprefix("docker.io/library/") for row in rows
                    for tag in (row.get("RepoTags") or [])}
    raise ValueError("The offline archive lacks a Docker image manifest.")


def ensure_images():
    metadata = image_ids()
    names = (RUNTIME, IMAGE)

    def missing():
        absent = False
        for name in names:
            local = inspect_image(name)
            if local is None:
                absent = True
            elif local != metadata[name]:
                raise ValueError(f"The tag {name} already belongs to a different image. It was preserved.")
        return absent

    if not missing():
        return
    print("Checking bundled offline images…", flush=True)
    archive = EDITION / "offline-images.tar.gz"
    if checksum(archive) != metadata["archive"]:
        raise ValueError("The offline image archive failed its checksum. Nothing was loaded.")
    if archive_tags(archive) != set(names):
        raise ValueError("The offline archive contains unexpected image tags. Nothing was loaded.")
    # Recheck after reading the large archive in case another local builder
    # has used a formerly vacant tag in the meantime.
    if missing():
        print("Restoring the two local images…", flush=True)
        docker("image", "load", "-i", str(archive), timeout=1200)
    if missing():
        raise RuntimeError("The offline images could not be restored.")


def local_engine():
    launch.require_local_docker()
    if subprocess.run(["docker", "info"], capture_output=True, timeout=40).returncode:
        if sys.platform != "darwin":
            raise RuntimeError("Docker Desktop is not running.")
        print("Starting Docker Desktop…", flush=True)
        docker("desktop", "start", "--timeout", "120", timeout=135)
        launch.require_local_docker()
    # Never pull from a registry or send a build context.
    ensure_images()


def checked_state(name, vm=None):
    if name not in (VM, API):
        raise ValueError("Unexpected player name")
    info = launch.inspect_container(name)
    if info is None:
        return None
    config, host = info["Config"], info["HostConfig"]
    mounts = [m for m in info.get("Mounts") or []
              if not (m.get("Type") == "tmpfs" and m.get("Destination") == "/tmp")]
    if ((config.get("Labels") or {}).get(LABEL) != "1" or
            config.get("Image") != (RUNTIME if name == VM else IMAGE) or
            host.get("Privileged") or host.get("CapAdd") or host.get("PortBindings") or
            "ALL" not in (host.get("CapDrop") or []) or host.get("Devices") or
            any(m["Type"] == "bind" for m in mounts)):
        raise ValueError(f"Refusing unrelated or externally connected container {name}")
    if name == VM:
        networks = info.get("NetworkSettings", {}).get("Networks") or {}
        if host.get("NetworkMode") != "none" or set(networks)-{"none"} or mounts:
            raise ValueError("The private player must remain offline and unmounted")
    elif (not vm or host.get("NetworkMode") not in (NETWORK, "container:" + vm["Id"]) or
          not host.get("ReadonlyRootfs") or len(mounts) != 1 or
          (mounts[0]["Type"], mounts[0].get("Name"), mounts[0]["Destination"]) !=
          ("volume", VOLUME, "/data") or not set(ENV).issubset(config.get("Env") or [])):
        raise ValueError("Unexpected server or save volume. No profile was opened.")
    return info


def check_volume(required=False):
    result = subprocess.run(["docker", "volume", "inspect", VOLUME],
                            capture_output=True, text=True, timeout=30)
    if result.returncode:
        if required or "no such volume" not in result.stderr.lower():
            raise RuntimeError("Cannot confirm the private save volume.")
        docker("volume", "create", "--label", LABEL_ARG, VOLUME)
        return check_volume(required=True)
    info, = json.loads(result.stdout)
    if (info["Name"] != VOLUME or info["Driver"] != "local" or info.get("Options") or
            (info.get("Labels") or {}).get(LABEL) != "1"):
        raise ValueError("The edition save volume name is already used by another profile.")


def machine_args():
    return ("run", "-d", "--name", VM, "--label", LABEL_ARG, "--pull=never",
            "--network", "none", "--dns", "127.0.0.1", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--memory", "4500m", "--cpus", "12",
            "--pids-limit", "384", "--tmpfs", "/tmp", RUNTIME)


def server_args():
    args = ["run", "-d", "--name", API, "--label", LABEL_ARG, "--pull=never",
            "--network", NETWORK, "--read-only", "--tmpfs", "/tmp",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--mount", "type=volume,src=" + VOLUME + ",dst=/data"]
    for value in ENV:
        args.extend(("-e", value))
    return (*args, IMAGE)


def guest(action, seconds=60, *, capture=False, audio=False):
    opts = ["-e", "IRE_GUEST_AUDIO=1"] if audio else []
    if action == "start" and os.getenv("IRE_MAC_SCREEN", "800") == "800":
        opts += ["-e", "IRE_MAC_SCREEN=800"]
    # Bound the child inside the guest as well as docker exec on the Mac.
    return subprocess.run(["docker", "exec", *opts, VM, "timeout", "--kill-after=10",
                           str(seconds), "python", "-u", "solo_device.py", action],
                          capture_output=capture, text=True, timeout=seconds+30, check=not capture)


def query(action):
    result = guest(action, capture=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "The offline player did not respond.")
    return result.stdout.strip()


def resume(name, info):
    if info["State"].get("Paused"):
        docker("unpause", name)
    elif not info["State"]["Running"]:
        docker("start", name)


def blocked_by_system_ui(vm, api):
    """Only recover a suspended guest with a persistent System UI timeout."""
    if not (vm and vm["State"].get("Paused") and api and api["State"].get("Running")
            and not api["State"].get("Paused")):
        return False
    # Android can still report Unity as the resumed activity while a
    # different window owns input. Neither a black frame nor a slow load
    # alone is a reason to restart a guest.
    adb = ("exec", vm["Id"], "adb", "-s", "127.0.0.1:5557", "shell")
    dialog = re.compile(r"(?m)^\s*mCurrentFocus=Window\{[0-9a-f]+ u0 "
                        r"Application Not Responding: com\.android\.systemui\}\s*$")
    def blocked():
        windows = docker(*adb, "dumpsys", "window", "windows", timeout=6)
        return isinstance(windows, str) and dialog.search(windows)
    try:
        if not blocked():
            return False
        time.sleep(0.6)
        if not blocked():
            return False
    except (OSError, subprocess.SubprocessError):
        return False
    command = ["docker", "exec", api["Id"], "cat", "/data/players.json"]
    raw = subprocess.check_output(command, timeout=15)
    save = json.loads(raw)
    if any(p.get("battle") or (p.get("quests") or {}).get("active")
           for p in save["players"].values()):
        print("Android is blocked. Preserving the suspended fight.", flush=True)
        return False
    backup = write_backup(raw)
    if not backup or backup.read_bytes() != raw:
        raise RuntimeError("Android is blocked and a save backup could not be verified. The disk was preserved.")
    docker(*adb, "sync", timeout=20)
    # The player may have recovered while the disk was being flushed.
    if not blocked():
        return False
    # A phone can enter a battle or change the save during the guest sync.
    # Defer recovery until a fresh, idle snapshot is confirmed.
    if subprocess.check_output(command, timeout=15) != raw:
        return False
    print("Android System UI stopped responding. The save backup is verified.", flush=True)
    return True


def provision(values, audio):
    vm = checked_state(VM)
    api = checked_state(API, vm)
    if vm is None:
        print("Checking the private game files…", flush=True)
        verify(values)
    check_volume(required=api is not None)
    if vm is None:
        docker(*machine_args())
    else:
        resume(VM, vm)
    for filename in GUEST_FILES:
        docker("cp", str(HERE / filename), VM + ":/vm/" + filename)
    docker("cp", str(SERVER / "emulator_dns.py"), VM + ":/vm/emulator_dns.py")
    state = query("probe")
    installed = query("staged")
    if installed:
        if json.loads(installed) != values:
            raise ValueError("This guest contains another edition. Its app and saves were preserved.")
    else:
        if state == "ready":
            raise RuntimeError("A running guest has no verified edition. Its files were preserved.")
        if vm is not None:
            verify(values)
        print("Preparing the isolated player…", flush=True)
        for source, dest in FILES.items():
            docker("cp", str(EDITION / source), VM + ":/vm/" + dest, timeout=1200)
        docker("cp", str(EDITION / "sha256.json"), VM + ":/vm/pending.json")
        guest("verify", seconds=600)
    if state == "ready" and blocked_by_system_ui(vm, api):
        state = "stale"
    if state == "stale":
        print("Recovering the stopped player from its private disk…", flush=True)
        if api and api["State"]["Running"]:
            if api["State"].get("Paused"):
                docker("unpause", API)
            docker("stop", "-t", "15", API)
        docker("restart", "-t", "3", VM)
        state = "cold"
    if state not in ("ready", "cold"):
        raise RuntimeError("The emulator is starting. Wait briefly before reopening the player.")
    api = checked_state(API, checked_state(VM))
    if not api:
        docker(*server_args())
    else:
        resume(API, api)
    for _ in range(60):
        if guest("server", capture=True).returncode == 0:
            break
        time.sleep(1)
    else:
        raise RuntimeError("The private server did not become ready.")
    if state == "cold":
        print("Starting Android. A cold start can take several minutes.", flush=True)
        guest("start", seconds=300, audio=audio)
    else:
        print("Connecting to the private player…", flush=True)
        if vm and vm["State"].get("Paused"):
            return (vm,api)


def launch_game(closed):
    for _ in range(240):
        if closed.is_set():
            return
        if guest("status", capture=True).returncode == 0:
            if not closed.is_set():
                guest("play", seconds=1800)
            return
        closed.wait(4)
    raise RuntimeError("Android is taking longer than expected. Reopen the player to continue.")


def write_backup(raw):
    """Publish a complete, restorable database only for one created character."""
    if not raw.strip():
        return
    data = json.loads(raw)
    players = data.get("players") if isinstance(data, dict) else None
    if not isinstance(players, dict):
        raise ValueError("Invalid save")
    created = 0
    for account, player in players.items():
        if not account or not isinstance(player, dict):
            raise ValueError("Invalid player")
        serial = player.get("character_sn", 0)
        if isinstance(serial, str) and serial.isdecimal():
            serial = int(serial)
        if type(serial) is not int or serial < 0:
            raise ValueError("Invalid character identifier")
        created += serial > 0
    if not created:
        return
    if created != 1:
        raise ValueError("Multiple characters in the edition save")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S-%fZ")
    filename = f"ire-{stamp}-{hashlib.sha256(raw).hexdigest()}.json"
    runtime = EDITION / ".runtime"
    runtime.mkdir(mode=0o700, exist_ok=True)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    base = os.open(runtime, flags)
    try:
        try:
            os.mkdir("backups", mode=0o700, dir_fd=base)
        except FileExistsError:
            pass
        folder = os.open("backups", flags, dir_fd=base)
    finally:
        os.close(base)
    try:
        os.fchmod(folder, 0o700)
        temp = ".pending-" + secrets.token_hex(12)
        fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=folder)
        try:
            with os.fdopen(fd, "wb") as out:
                os.fchmod(out.fileno(), 0o600)
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            # Atomic publication without ever replacing an earlier snapshot.
            os.link(temp, filename, src_dir_fd=folder, dst_dir_fd=folder)
        finally:
            os.unlink(temp, dir_fd=folder)
    finally:
        os.close(folder)
    return runtime / "backups" / filename


def backup_after_pause():
    """Best effort, read only. The API stays online while Android is paused."""
    try:
        vm = checked_state(VM)
        if not vm or not vm["State"].get("Paused"):
            return
        api = checked_state(API, vm)
        if not api or not api["State"]["Running"] or api["State"].get("Paused"):
            raise RuntimeError("Edition server is unavailable")
        check_volume(required=True)
        # Pin the inspected container ID. The server commits by atomic rename,
        # so even a concurrent write cannot expose a partially saved request.
        try:
            result = subprocess.run(["docker", "exec", api["Id"], "cat", "/data/players.json"],
                                    capture_output=True, timeout=20, check=True)
        except subprocess.CalledProcessError as exc:
            # The first selection screen can open before the server has a file.
            # A missing Docker service or an unreadable save must still warn.
            if (exc.returncode == 1 and (exc.stderr or b"").strip() ==
                    b"cat: /data/players.json: No such file or directory"):
                print("No character save to back up yet.", flush=True)
                return
            raise
        if write_backup(result.stdout):
            print("Local save backup complete.", flush=True)
    except Exception:
        # Keep player data and Docker diagnostics out of the terminal.
        print("Could not make a local backup. The server save was left untouched.",
              file=sys.stderr, flush=True)


def watch_resume(previous, closed, retry):
    """A delayed TIME_TICK can freeze Android well after Unity resumes."""
    vm, api = previous
    for _ in range(25):
        if closed.wait(5):
            return
        try:
            # Requires two matching foreground dialogs, no active fight, a
            # verified snapshot, and a final foreground check after disk sync.
            if blocked_by_system_ui(vm, api) and not closed.is_set():
                retry.set()
                return
        except (OSError, subprocess.SubprocessError):
            # A transient timeout must not disable later checks.
            continue
        except (ValueError, RuntimeError):
            # A failed probe never authorizes a restart.
            return


def session(values, prepare=False, allow_retry=True):
    audio = sys.platform == "darwin" and os.getenv("IRE_GUEST_AUDIO", "1") == "1"
    # Keep the emulated output device available even during headless setup.
    # Muting host playback must not remove Unity's Android audio backend.
    previous = provision(values, audio=True)
    closed = threading.Event()
    if prepare:
        launch_game(closed)
        print("Private player ready. The guest is running without a viewer.", flush=True)
        return
    failures = []

    def load():
        try:
            launch_game(closed)
        except Exception as exc:
            failures.append(exc)
            print(f"Could not open Ire. {exc}", file=sys.stderr, flush=True)

    print("Keep Terminal open while playing. Close the game window to suspend.", flush=True)
    loader = threading.Thread(target=load, name="Ire setup", daemon=True)
    loader.start()
    watcher = None
    retry = threading.Event()
    if allow_retry and isinstance(previous, tuple) and len(previous) == 2:
        watcher = threading.Thread(target=watch_resume, args=(previous, closed, retry),
                                   name="Ire resume check", daemon=True)
        watcher.start()
    again = False
    try:
        with audio_output.playback(VM) if audio else nullcontext():
            if watcher is None:
                display.view(VM)
            else:
                again = display.view(VM, retry) == "recover"
    finally:
        closed.set()
        if watcher is not None:
            watcher.join()
        loader.join(timeout=1)
        if loader.is_alive():
            print("Finishing the current setup step before suspending…", flush=True)
            loader.join()
        state = checked_state(VM)
        if state and state["State"]["Running"] and not state["State"].get("Paused"):
            docker("pause", VM)
            backup_after_pause()
            if not again:
                print("Player suspended. Reopen Play Ire Expansion to resume.", flush=True)
    if again and allow_retry:
        # The ordinary provisioning path verifies ownership, rechecks the
        # live save and dialog, and preserves any battle opened in the interim.
        print("Reconnecting the private player after an Android timeout…", flush=True)
        return session(values, allow_retry=False)
    if failures:
        raise RuntimeError(str(failures[0]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Start and confirm the app without opening a window")
    mode.add_argument("--check", action="store_true", help="Verify packaged files without Docker or Android")
    opts = parser.parse_args(argv)
    values = manifest(EDITION / "sha256.json")
    if opts.check:
        verify(values)
        print("Edition file checksums match.")
        return
    runtime = EDITION / ".runtime"
    runtime.mkdir(mode=0o700, exist_ok=True)
    with (runtime / "player.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("The expansion player is already open.") from None
        local_engine()
        session(values, prepare=opts.prepare)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
