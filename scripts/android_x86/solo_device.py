"""Guest-side operations for the isolated edition. Run inside /vm only."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

import device
import relay

PACKAGE = "local.ire.solo"
ACTIVITY = PACKAGE + "/com.unity3d.player.UnityPlayerActivity"
ISO = "android-x86-9.0-r2.iso"
FILES = {ISO: "live.iso", "client.apk": "client.apk", "client.obb": "client.obb"}


def manifest(path):
    values = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(values, dict) or any(not isinstance(values.get(k), str) or
            not re.fullmatch("[a-f0-9]{64}", values[k]) for k in FILES):
        raise ValueError("Missing or invalid edition checksum list")
    for k in (ISO, "client.obb"):
        if values[k] != device.CHECKS[FILES[k]][1]:
            raise ValueError("This edition expects the supplied Android image and expansion")
    return {k: values[k] for k in FILES}


def configure(values):
    # Keep the shared device module untouched outside this process.
    device.PACKAGE = PACKAGE
    device.EXPANSION = "main.132." + PACKAGE + ".obb"
    device.OBB_DIR = "/sdcard/Android/obb/" + PACKAGE
    device.OBB_PATH = device.OBB_DIR + "/" + device.EXPANSION
    device.CHECKS = {dest: ("sha256", values[name]) for name, dest in FILES.items()}


def probe():
    """A monitor file alone can outlive QEMU if Docker runs low on memory."""
    for path in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            program = path.read_bytes().split(b"\0", 1)[0].rsplit(b"/", 1)[-1]
        except FileNotFoundError:
            continue
        if program == b"qemu-system-i386":
            return "ready" if Path("/tmp/monitor").is_socket() else "busy"
    leftovers = ("monitor", "qemu.pid", "ire-speaker.wav", "adb.0.log")
    return "stale" if any(Path("/tmp", f).exists() for f in leftovers) else "cold"


def foreground():
    state = device.adb("shell", "dumpsys", "activity", "activities")
    return any("mResumedActivity:" in line and ACTIVITY in line for line in state.splitlines())


def check_package():
    # pm path may contain multiple lines for a split package. This build is
    # a single APK. Verify it before completing an interrupted expansion push.
    path = device.adb("shell", "pm", "path", PACKAGE)
    match = re.fullmatch(r"package:(/data/app/local\.ire\.solo-[A-Za-z0-9_=-]+/base\.apk)", path)
    if not match:
        raise ValueError("Unexpected Android package layout. Existing app data was preserved.")
    apk = match.group(1)
    try:
        digest = device.adb("shell", "sha256sum", apk).split()[0]
    except (IndexError, subprocess.CalledProcessError):
        raw = subprocess.check_output(["adb", "-s", "127.0.0.1:5557", "exec-out", "cat", apk],
                                      timeout=120)
        digest = hashlib.sha256(raw).hexdigest()
    if digest != device.CHECKS["client.apk"][1]:
        raise ValueError("Installed app differs from this edition. Existing app data was preserved.")
    size = device.expansion_size()
    if size == "missing":
        device.verify("client.obb", "client.obb")
        print("Finishing the interrupted installation. Keep the player open.", flush=True)
        device.upload_expansion()
    elif size != device.OBB_SIZE:
        raise ValueError("Unexpected expansion size. Existing Android files were preserved.")


def restore_display():
    # Old performance trials set wm overrides that persist over cold boots.
    # Restore only that exact pair on the dedicated 800x600 display.
    import graphics
    if (graphics.WIDTH,graphics.HEIGHT)!=(800,600):
        return
    sizes=device.adb("shell","wm","size").splitlines()
    density=device.adb("shell","wm","density").splitlines()
    if "Override size: 400x300" in sizes and "Override density: 92" in density:
        device.adb("shell","wm","size","reset")
        device.adb("shell","wm","density","reset")


def play():
    device.require_guest()
    relay.check_server()
    # Only this dedicated Android VM is changed. Keep the display awake
    # through cold installations and wake a previously suspended session.
    device.adb("shell", "settings", "put", "system", "screen_off_timeout", "2147483647")
    device.adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    device.adb("shell", "wm", "dismiss-keyguard")
    installed = device.adb("shell", "pm", "list", "packages", "-u", PACKAGE)
    if not installed:
        print("Installing the private copy. The first start may take several minutes.", flush=True)
        device.install()
    check_package()
    # This private Android 9 guest needs read access to the expansion on
    # emulated storage. No host path or other Android permission is used.
    device.adb("shell", "pm", "grant", PACKAGE, "android.permission.READ_EXTERNAL_STORAGE")
    if foreground():
        print("Resumed Ire.", flush=True)
        return
    restore_display()
    result = device.adb("shell", "am", "start", "-W", "-a", "android.intent.action.MAIN",
                        "-c", "android.intent.category.LAUNCHER", "-n", ACTIVITY)
    if "Error:" in result or not any(s in result for s in ("Status: ok", "Status: timeout")):
        raise RuntimeError("Android could not open the private player. " + result)
    for _ in range(60):
        if foreground():
            time.sleep(2)
            if foreground():
                print("Ire is in the foreground.", flush=True)
                return
        time.sleep(2)
    raise RuntimeError("Android started, but the game did not reach the foreground.")


def main(action):
    if not Path("/.dockerenv").is_file() or not device.loopback_only() or Path.cwd() != Path("/vm"):
        raise RuntimeError("This command requires the isolated Ire guest")
    if action == "probe":
        print(probe())
        return
    if action == "staged":
        path = Path("sha256.json")
        if path.is_file():
            print(json.dumps(manifest(path)))
        return
    if action == "verify":
        configure(manifest("pending.json"))
        for name in FILES.values():
            device.verify(name, name)
        Path("pending.json").replace("sha256.json")
        return
    configure(manifest("sha256.json"))
    if action == "start":
        return device.start()
    if action == "server":
        return relay.check_server()
    if action == "play":
        return play()
    if action == "status":
        return device.require_guest()
    raise ValueError("Unknown edition action")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
