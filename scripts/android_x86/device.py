"""Guest controls that run inside the dedicated Docker network namespace only."""
import hashlib
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import time

import relay
import audio_output
import display

PACKAGE = "com.tenbirds.ire"
EXPANSION = f"main.132.{PACKAGE}.obb"
OBB_DIR = f"/sdcard/Android/obb/{PACKAGE}"
OBB_PATH = f"{OBB_DIR}/{EXPANSION}"
OBB_SIZE = "868860847"
CHECKS = {
    "live.iso": ("sha256", "91cedb534ba095a0c9b3eceede4147967fd27beea9bba640776f787dc3555021"),
    "client.apk": ("sha256", "a9b35c16b458a0fee14722ba1cdfedb5ae01a93d3be8528d6a5fd081cc60af3f"),
    "client.obb": ("sha256", "a2745b72c729911707d2a30b9679f356e2b5a79f81d13cced0b6892f565d6415"),
}


def verify(path, kind):
    algo, expected = CHECKS[kind]
    with Path(path).open("rb") as stream:
        result = hashlib.file_digest(stream, algo).hexdigest()
    if result != expected:
        raise ValueError(f"{path} differs from the expected Android-x86 release or original Ire 2.5.1 files")


def geometry():
    # Only the private edition uses VirGL. The shared Android-x86 runtime
    # has no X server and keeps its existing VESA boot options.
    if PACKAGE == "local.ire.solo":
        import graphics
        return ("8", graphics.prepare(),
                f"video={graphics.WIDTH}x{graphics.HEIGHT} DPI={graphics.DPI}")
    return "6", ["-vga", "std", "-display", "none"], "nomodeset xforcevesa vga=0x343 DPI=160"


def start():
    if Path("/tmp/monitor").exists():
        raise ValueError("This QEMU instance already has a monitor. Check status before starting again.")
    verify("live.iso", "live.iso")
    for member in ("kernel", "initrd.img"):
        with open(member, "wb") as output:
            subprocess.run(["bsdtar", "-xOf", "live.iso", member], stdout=output, check=True)
    disk = Path("android-data.img")
    if not disk.exists():
        # Format a new file only. Never reformat an existing Android data disk.
        with open("new-disk.tmp", "xb") as out:
            out.truncate(5 * 1024**3)
        subprocess.run(["mkfs.ext4", "-q", "-F", "-L", "/data", "-O", "^metadata_csum_seed,^orphan_file",
                        "new-disk.tmp"], check=True)
        Path("new-disk.tmp").rename(disk)
    # The UDP resolver answers only the game's name, with no upstream.
    for name, command in (
        ("dns", ["python", "device.py", "dns"]),
        ("bootstrap", ["socat", "TCP-LISTEN:80,bind=127.0.0.1,reuseaddr,fork", "TCP:127.0.0.1:8080"]),
    ):
        with open(name + ".log", "a") as log:
            proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
                                    stderr=log, start_new_session=True)
            time.sleep(0.2)
            if proc.poll() is not None:
                raise RuntimeError(f"Could not start {name}. Check {name}.log.")
    subprocess.run(["adb", "start-server"], check=True)
    sound = audio_output.prepare() if os.environ.get("IRE_GUEST_AUDIO") == "1" else []
    cores, video, mode = geometry()
    subprocess.run([
        "qemu-system-i386", "-name", "ire-test", "-machine", "pc", "-accel", "tcg,thread=multi",
        "-cpu", "Nehalem,-lm", "-smp", cores, "-m", "2048",
        "-nic", "user,model=e1000,hostfwd=tcp:127.0.0.1:5557-:5555",
        "-drive", "file=android-data.img,format=raw,if=ide,index=0",
        "-drive", "file=live.iso,format=raw,media=cdrom,if=ide,index=2,readonly=on",
        *sound, "-device", "virtio-multitouch-pci,id=iretouch", *video,
        "-qmp", "unix:/tmp/monitor,server=on,wait=off", "-serial", "file:boot.log", "-no-reboot",
        "-pidfile", "/tmp/qemu.pid", "-daemonize", "-kernel", "kernel", "-initrd", "initrd.img",
        "-append", "root=/dev/ram0 vmalloc=192M console=tty0 console=ttyS0,115200 DATA=sda VIRT_WIFI=0 " + mode
    ], check=True)


def dns():
    from emulator_dns import answer

    with socket.socket(type=socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 53))
        while True:
            query, addr = sock.recvfrom(1232)
            reply = answer(query)
            if reply is not None:
                sock.sendto(reply, addr)


def adb(*command):
    return subprocess.check_output(["adb", "-s", "127.0.0.1:5557", *command],
                                   text=True, timeout=1200).strip()


def require_guest():
    subprocess.run(["adb", "connect", "127.0.0.1:5557"], capture_output=True, timeout=15, check=True)
    check = subprocess.run(["adb", "-s", "127.0.0.1:5557", "get-state"],
                           capture_output=True, text=True, timeout=12)
    if check.returncode or check.stdout.strip() != "device":
        subprocess.run(["adb", "disconnect", "127.0.0.1:5557"], capture_output=True, timeout=12)
        raise RuntimeError("Waiting for Android's local debugging service")
    if adb("shell", "getprop", "sys.boot_completed") != "1":
        raise RuntimeError("The guest has not finished booting")
    if "x86" not in adb("shell", "getprop", "ro.product.cpu.abilist").split(","):
        raise RuntimeError("Ire requires the guest to advertise the 32-bit x86 ABI")


def launch_app():
    # Android 9 on this image resolves the correct launcher with cmd package,
    # while am start -p fails to dispatch the same implicit intent.
    intent = ("-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER")
    resolved = adb("shell", "cmd", "package", "resolve-activity", "--brief", *intent, "-p", PACKAGE)
    component = resolved.splitlines()[-1] if resolved else ""
    if component != PACKAGE + "/com.inca.security.DexProtect.LauncherActivity":
        raise ValueError("Could not confirm the supplied APK's launcher")
    result = adb("shell", "am", "start", "-W", *intent, "-n", component)
    # The first launch in software emulation can exceed ActivityManager's
    # ten second wait even though the normal launcher is still working.
    if "Error:" in result or not any(line in result for line in ("Status: ok", "Status: timeout")):
        raise RuntimeError("Android could not start Ire: " + result)
    if "Status: timeout" in result:
        print("Android is still starting Ire. The first launch can take several minutes.")
    else:
        print(result)


def expansion_size():
    return adb("shell", f"if [ -f {OBB_PATH} ]; then wc -c < {OBB_PATH}; "
                        f"elif [ -e {OBB_PATH} ] || [ -L {OBB_PATH} ]; then echo invalid; "
                        "else echo missing; fi")


def upload_expansion():
    # A stopped upload may have left ire.pending behind. Use a new, exclusive
    # directory even on retries, and never replace a final expansion.
    adb("shell", "mkdir", "-p", OBB_DIR)
    stage = f"{OBB_DIR}/.ire-{secrets.token_hex(12)}"
    adb("shell", "mkdir", stage)
    pending = stage + "/ire.pending"
    adb("push", "/vm/client.obb", pending)
    if adb("shell", f"wc -c < {pending}") != OBB_SIZE:
        raise RuntimeError("Expansion upload incomplete")
    adb("shell", "mv", "-n", pending, OBB_PATH)
    # mv -n may report success even if another file appeared. Only an empty
    # directory can be removed, and a failed move leaves the new file intact.
    adb("shell", "rmdir", stage)
    if expansion_size() != OBB_SIZE:
        raise RuntimeError("Android could not confirm the expansion")


def check_installation(recover=False):
    installed = adb("shell", "pm", "path", PACKAGE)
    if not installed.startswith("package:"):
        raise ValueError("Run install first")
    size = expansion_size()
    if size == OBB_SIZE:
        return
    if not recover or size != "missing":
        raise ValueError("Missing or incomplete expansion. Existing files were preserved.")
    # Only recover the known, unmodified standalone 2.5.1 APK on Android 9.
    # An interrupted first install can leave the package without its OBB.
    apk = installed.removeprefix("package:")
    if not re.fullmatch(r"/data/app/com\.tenbirds\.ire-[A-Za-z0-9_=-]+/base\.apk", apk):
        raise ValueError("Cannot verify the installed Ire package. No files changed.")
    raw = subprocess.check_output(["adb", "-s", "127.0.0.1:5557", "exec-out", "cat", apk], timeout=120)
    if hashlib.sha256(raw).hexdigest() != CHECKS["client.apk"][1]:
        raise ValueError("Installed APK differs from the supplied client. No files changed.")
    verify("client.obb", "client.obb")
    print("Completing the interrupted expansion upload. Keep the viewer open.", flush=True)
    upload_expansion()


def install():
    verify("client.apk", "client.apk")
    verify("client.obb", "client.obb")
    if adb("shell", "pm", "list", "packages", "-u", PACKAGE):
        raise ValueError("Package or app data already present. Keeping the existing installation.")
    if adb("shell", f"if [ -e {OBB_DIR} ]; then ls -A {OBB_DIR}; fi"):
        raise ValueError("Refusing to replace expansion files")
    # Choose a cheaper render size on this dedicated guest before the first
    # launch. Changing size while Unity is running can restart the app.
    if PACKAGE != "local.ire.solo" and "Override size:" not in adb("shell", "wm", "size"):
        adb("shell", "wm", "size", "480x360")
        adb("shell", "wm", "density", "110")
    if "Success" not in adb("install", "/vm/client.apk").splitlines():
        raise RuntimeError("Android did not confirm the installation")
    upload_expansion()


def loopback_only(network=Path("/sys/class/net"), routes=Path("/proc/net/route")):
    # Docker Desktop lists dormant tunnel devices and a bonding_masters
    # control file in --network none containers. Check IFF_UP and routes.
    active = {p.parent.name for p in network.glob("*/flags") if int(p.read_text(), 0) & 1}
    return active == {"lo"} and all(row.split()[0] == "lo" for row in routes.read_text().splitlines()[1:] if row.strip())


def main(action, *values):
    if not Path("/.dockerenv").is_file() or not loopback_only() or Path.cwd() != Path("/vm"):
        raise RuntimeError("Run through launch.py in the network-isolated test container")
    if action == "dns":
        return dns()
    if action == "start":
        return start()
    if action in ("frame", "view"):
        return display.console(single=(action == "frame"))
    require_guest()
    if action == "status":
        print("Dedicated x86 Android guest booted")
    elif action == "install":
        relay.check_bootstrap()
        install()
    elif action in ("play", "launch"):
        relay.check_bootstrap()
        if action == "play" and not adb("shell", "pm", "list", "packages", "-u", PACKAGE):
            install()
        check_installation(recover=action == "play")
        if action == "play" and any(
            "mResumedActivity:" in line and PACKAGE + "/" in line
            for line in adb("shell", "dumpsys", "activity", "activities").splitlines()
        ):
            print("Ire is already in the foreground.")
            return
        launch_app()
    elif action in ("tap", "swipe"):
        if len(values) != (2 if action == "tap" else 5) or not all(v.isdecimal() for v in values):
            raise ValueError("Invalid input coordinates")
        adb("shell", "input", action, *values)
    elif action == "back":
        adb("shell", "input", "keyevent", "KEYCODE_BACK")
    else:
        raise ValueError("Unsupported guest action")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
