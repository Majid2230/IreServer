"""Preflight or start Ire on one named, dedicated, English-language Android Virtual Device.

Run the emulator Compose profile first. Provide your own unmodified standalone APK and OBB.
The default performs only local checks. Add --start --install once, then use --start on
subsequent runs. No global DNS settings, application data or emulator snapshots are reset.

Emulator flags: https://developer.android.com/studio/run/emulator-commandline
ADB selection: https://developer.android.com/tools/adb
"""
import argparse
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from client_check import inspect, CORE, OBB, PACKAGE
from emulator_dns import SERVICE


def require(ok, message):
    if not ok:
        raise ValueError(message)


def local_get(port, path):
    # Direct loopback requests only. Do not follow redirects or use an HTTP proxy.
    conn = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("GET", path)
        res = conn.getresponse()
        require(res.status == 200, f"HTTP {res.status} for {path} on port {port}")
        return res.read(32768).decode("utf-8")
    finally:
        conn.close()


def verify_profile(version, server_port):
    health = json.loads(local_get(server_port, "/healthz"))
    require(health.get("solo") is True, "Rebuild the local server with ./scripts/ire start to enable solo play")
    build = version.replace(".", "")
    require(health["status"] == "ready" and build in health["android_builds"],
            f"Server is missing build {build}")
    missing = set(health["assets"][build]["missing"]).intersection(CORE)
    require(not missing, f"Missing campaign data {sorted(missing)}")
    require(local_get(80, "/service/serviceCheck") == "0", "Invalid service check")
    endpoint = local_get(80, f"/svr_info/Android/svr_{version}.txt")
    require(endpoint == f"http://10.0.2.2:{server_port}/patch/",
            "Start Docker Compose with compose.yaml and compose.emulator.yaml")
    # Verify the isolated Ire-only resolver without changing host DNS.
    query = struct.pack("!6H", secrets.randbits(16), 0x0100, 1, 0, 0, 0) + SERVICE + b"\0\x01\0\x01"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as dns:
        dns.settimeout(3)
        dns.connect(("127.0.0.1", 53))
        dns.send(query)
        reply = dns.recv(1232)
    require(reply[:2] == query[:2] and reply[6:8] == b"\x00\x01" and reply[12:len(query)] == query[12:]
            and reply.endswith(socket.inet_aton("10.0.2.2")), "Local emulator DNS response did not match")


def find_tool(name, folder):
    sdk = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT") or Path.home() / "Library/Android/sdk"
    path = shutil.which(str(Path(sdk) / folder / name)) or shutil.which(name)
    require(path, f"Cannot find {name} in the Android SDK or PATH")
    return path


def execute(*cmd, timeout=30, check=True):
    result = subprocess.run(cmd, timeout=timeout, capture_output=True, text=True)
    if check and result.returncode:
        raise ValueError(f"{cmd[0]} failed. {(result.stderr or result.stdout).strip()[:300]}")
    return result.stdout.strip() if not result.returncode else ""


def boot(args, emulator, adb):
    avds = execute(emulator, "-list-avds").splitlines()
    require(args.avd in avds, f"No configured AVD named {args.avd}")
    for port in (args.port, args.port + 1):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))  # Refuse an occupied AVD or ADB port.
    child = subprocess.Popen([emulator, "-avd", args.avd, "-port", str(args.port),
                              "-dns-server", "127.0.0.1", "-no-snapshot"], start_new_session=True)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        require(child.poll() is None, "The emulator exited before boot completed")
        if adb("shell", "getprop", "sys.boot_completed", timeout=10, check=False) == "1":
            name = adb("emu", "avd", "name").splitlines()
            require(name and name[0] == args.avd, "AVD name mismatch. No app changes made.")
            return
        time.sleep(2)
    raise ValueError("Timed out waiting for the dedicated AVD")


def prepare_app(args, app, adb):
    folder = f"/sdcard/Android/obb/{PACKAGE}"
    expansion = f"{folder}/{args.obb.name}"
    packages = adb("shell", "pm", "list", "packages", "-u", PACKAGE).splitlines()
    installed = f"package:{PACKAGE}" in packages
    if args.install:
        require(not installed, "Package or saved app data already exists. Installation refused.")
        entries = adb("shell", f"if [ -e {folder} ]; then ls -A {folder}; fi")
        require(not entries, "OBB directory already contains files. Installation refused.")
        abis = adb("shell", "getprop", "ro.product.cpu.abilist").split(",")
        require(set(abis).intersection(app["unity_abis"]), "The emulator does not advertise a matching Unity ABI")
        # The package manager's -R flag refuses replacement, even if a competing install wins a race.
        result = adb("install", "-R", str(args.apk), timeout=300)
        require("Success" in result.splitlines(), f"APK installation failed. {result[:200]}")
        adb("shell", "mkdir", "-p", folder)
        staged = f"{folder}/.ire-{secrets.token_hex(8)}"
        adb("push", str(args.obb), staged, timeout=900)
        require(adb("shell", f"wc -c < {staged}").strip() == str(args.obb.stat().st_size),
                "OBB upload size mismatch")
        adb("shell", "mv", "-n", staged, expansion)
    else:
        require(installed, "No installation found. Use --start --install on a new dedicated AVD.")
    info = adb("shell", "dumpsys", "package", PACKAGE)
    code = re.search(r"\bversionCode=(\d+)\b", info)
    require(code and code[1] == app["versionCode"], "Installed package version does not match the APK")
    require(adb("shell", f"wc -c < {expansion}").strip() == str(args.obb.stat().st_size),
            "The matching OBB is absent or its length differs. No files replaced.")
    intent = ("-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER")
    target = ("-p", PACKAGE)
    resolved = adb("shell", "cmd", "package", "resolve-activity", "--brief",
                   *intent, *target, check=False).splitlines()
    if resolved and re.fullmatch(re.escape(PACKAGE) + r"/[A-Za-z_.$0-9]+", resolved[-1]):
        target = ("-n", resolved[-1])
    launch = adb("shell", "am", "start", "-W", *intent, *target, timeout=90)
    require("Status: ok" in launch, f"Android did not confirm the activity launch. {launch[:200]}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--avd", required=True, help="Existing dedicated test AVD, currently shut down")
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--obb", required=True, type=Path)
    parser.add_argument("--port", type=int, default=5556, help="Unused even emulator console port")
    parser.add_argument("--server-port", type=int, default=8080, help="Host port of the Ire game server")
    parser.add_argument("--start", action="store_true", help="Start this AVD and open Ire")
    parser.add_argument("--install", action="store_true", help="Install once on an empty test AVD, requires --start")
    args = parser.parse_args(argv)
    try:
        require(not args.install or args.start, "--install requires --start")
        require(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", args.avd), "Invalid AVD name")
        require(5554 <= args.port <= 5682 and args.port % 2 == 0, "Use an even port from 5554 to 5682")
        require(1 <= args.server_port <= 65535, "Invalid server port")
        require(args.apk.is_file() and args.apk.suffix.lower() == ".apk", "Supply a standalone APK file")
        require(args.obb.is_file() and OBB.fullmatch(args.obb.name), "Supply the matching main OBB file")
        args.apk, args.obb = args.apk.absolute(), args.obb.absolute()
        report = inspect([args.apk, args.obb])
        require(not report["issues"], " / ".join(report["issues"]))
        app = report["apk"][0]
        require(app.get("versionName") in ("2.5.0", "2.5.1") and app.get("versionCode"),
                "Expected a 2.5.0 or 2.5.1 package with a version code")
        for note in report["notes"]:
            print("Note", note)
        verify_profile(app["versionName"], args.server_port)
        emulator, tool = find_tool("emulator", "emulator"), find_tool("adb", "platform-tools")
        serial = f"emulator-{args.port}"
        require(not any(os.getenv(name) for name in ("ADB_SERVER_SOCKET", "ANDROID_ADB_SERVER_ADDRESS",
                                                       "ANDROID_ADB_SERVER_PORT")),
                "Use the default local ADB server for this test")

        def adb(*command, **kwargs):
            return execute(tool, "-s", serial, *command, **kwargs)

        if not args.start:
            require(args.avd in execute(emulator, "-list-avds").splitlines(), "Dedicated AVD not found")
            print(f"Preflight passed for {args.avd} ({serial}). No emulator started or app installed.")
            return 0
        boot(args, emulator, adb)
        prepare_app(args, app, adb)
        print(f"Android started Ire on {args.avd} ({serial}). Check the title screen and guest login.")
        return 0
    except (OSError, HTTPException, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"Stopped. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
