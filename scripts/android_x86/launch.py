"""Run the supplied Ire 2.5.1 client in a Docker-isolated x86 test VM."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import device
import display
import relay

RUNTIME = "ire-android-x86-runtime:local"
SERVER = "ire-android-x86-server:local"
LABEL = "local.ire.x86.profile"


def docker(*command, **opts):
    return subprocess.run(["docker", *command], check=True, **opts)


def require_local_docker():
    # Reject remote contexts before any client files or build contexts are copied.
    endpoint = os.environ.get("DOCKER_HOST")
    if not endpoint or os.environ.get("DOCKER_CONTEXT"):
        endpoint = docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}",
                          capture_output=True, text=True).stdout.strip()
    if not endpoint.startswith("unix:///"):
        raise ValueError("Use a local Docker context with a Unix socket")


def inspect_container(name):
    state = subprocess.run(["docker", "container", "inspect", name], capture_output=True)
    if state.returncode:
        if b"No such" in state.stderr:
            return None
        raise RuntimeError("Docker Desktop is unavailable or cannot inspect containers.")
    return json.loads(state.stdout)[0]


class Sandbox:
    def __init__(self, live):
        self.mode = "live" if live else "private"
        self.vm = "ire-x86-" + self.mode
        self.api = self.vm + "-api"

    def state(self, name):
        info = inspect_container(name)
        if info is None:
            return None
        cfg = info["HostConfig"]
        if ((info["Config"].get("Labels") or {}).get(LABEL) != self.mode or cfg["Privileged"]
                or cfg.get("PortBindings") or (cfg.get("Binds") and name == self.vm)
                or any(m["Type"] == "bind" for m in info["Mounts"])):
            raise ValueError(f"Refusing a foreign or externally connected container named {name}")
        if name == self.vm:
            if cfg["NetworkMode"] != "none" or set(info["NetworkSettings"].get("Networks") or {}) - {"none"}:
                raise ValueError("Guest must have no external network")
        elif cfg["NetworkMode"] not in ("container:" + self.vm, "container:" + self.state(self.vm)["Id"]):
            raise ValueError("Unexpected API network namespace")
        return info

    def prepare(self, iso, apk, obb):
        if self.state(self.vm) is not None:
            raise ValueError(f"{self.vm} already exists. Use start or status to preserve it.")
        files = {"live.iso": iso, "client.apk": apk, "client.obb": obb}
        for dest, path in files.items():
            device.verify(path, dest)
        docker("run", "-d", "--name", self.vm, "--label", LABEL + "=" + self.mode,
               "--network", "none", "--dns", "127.0.0.1", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges", "--memory", "4500m", "--cpus", "6",
               "--pids-limit", "384", "--tmpfs", "/tmp", "--pull=never", RUNTIME)
        files.update({"audio_output.py": HERE / "audio_output.py",
                      "device.py": HERE / "device.py", "display.py": HERE / "display.py", "relay.py": HERE / "relay.py",
                      "emulator_dns.py": ROOT / "emulator_dns.py"})
        for dest, path in files.items():
            docker("cp", str(path.resolve()), self.vm + ":/vm/" + dest)
        print(f"Prepared {self.vm}. No Android app installed.")

    def ensure_vm(self, start=False):
        info = self.state(self.vm)
        if not info:
            raise ValueError("Run prepare first for this profile")
        if not info["State"]["Running"]:
            if not start:
                raise ValueError("Run start first for this profile")
            docker("start", self.vm)
        elif info["State"].get("Paused"):
            if not start:
                raise ValueError("Reopen Play Ire to resume the suspended guest")
            docker("unpause", self.vm)

    def resume_player(self, audio=False):
        """Check the actual VM process before reusing a monitor socket.

        Docker Desktop can reclaim QEMU under memory pressure while keeping
        the container and old sockets alive. Restart the dedicated container
        only when the emulator process is gone. The disk stays in /vm.
        """
        if self.mode != "live":
            raise ValueError("The automatic viewer uses the live guest only")
        self.ensure_vm(start=True)
        probe = """
from pathlib import Path
alive = False
for path in Path('/proc').glob('[0-9]*/cmdline'):
    try:
        if path.read_bytes().split(bytes(1))[0].split(b'/')[-1] == b'qemu-system-i386':
            alive = True
    except FileNotFoundError:
        continue
if alive:
    print('ok' if Path('/tmp/monitor').is_socket() else 'busy')
elif any(Path('/tmp', name).exists() for name in ['monitor','qemu.pid','ire-speaker.wav','adb.0.log']):
    print('stale')
else:
    print('cold')
"""
        status = docker("exec", self.vm, "python", "-c", probe, capture_output=True, text=True).stdout.strip()
        if status == "ok":
            return
        if status == "stale":
            print("Restarting the stopped Android guest from its existing disk.", flush=True)
            docker("restart", "-t", "3", self.vm)
        elif status != "cold":
            raise RuntimeError("Android is running without its display. Wait before reopening the viewer.")
        self.start(audio=audio)

    def start(self, audio=False):
        self.ensure_vm(start=True)
        if self.mode == "private":
            api = self.state(self.api)
            if api is None:
                # Anonymous server volume survives container restarts. No Mac saves are mounted.
                docker("run", "-d", "--name", self.api, "--label", LABEL + "=" + self.mode,
                       "--network", "container:" + self.vm, "--read-only", "--tmpfs", "/tmp",
                       "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-v", "/data",
                       "-e", "IRE_SOLO=1", "-e", "IRE_GUILD_RELOAD=1",
                       "-e", "IRE_CAMPAIGN_GRACE_SECONDS=3600",
                       "-e", "IRE_DB_PATH=/data/test-players.json", "-e", "IRE_TRACE=1", "-e", "IRE_PUBLIC_URL=http://10.0.2.2:8080",
                       "--pull=never", SERVER)
            elif not api["State"]["Running"]:
                docker("start", self.api)
            for _ in range(60):
                if self.state(self.api)["State"]["Health"]["Status"] == "healthy":
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Private server did not become healthy. No game started.")
        else:
            relay.check_server()
        options = ("-e", "IRE_GUEST_AUDIO=1") if audio else ()
        docker("exec", *options, self.vm, "python", "device.py", "start")
        print(f"Started QEMU in {self.vm}. Check frame and status for Android boot progress.")
        if self.mode == "live":
            print("Run --use-live-server connect and keep that terminal open before starting Ire.")

    def connect(self):
        if self.mode != "live":
            raise ValueError("The private profile never connects to the Mac server")
        self.ensure_vm()
        relay.check_server()
        print("Live profile. Gameplay will update saves on 127.0.0.1:8080. Press Ctrl+C to disconnect.", flush=True)
        with subprocess.Popen(["docker", "exec", "-i", self.vm, "python", "relay.py"],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
            try:
                relay.host(process.stdout, process.stdin)
            finally:
                process.stdin.close()
            if process.wait():
                raise RuntimeError("Live relay exited unexpectedly")

    def control(self, action, args):
        self.ensure_vm()
        command = ["exec", self.vm, "python", "device.py", action]
        if action == "view":
            return display.view(self.vm)
        if action == "frame":
            # Use exclusive creation to avoid replacing any user's saved image.
            screen = docker(*command, stdout=subprocess.PIPE).stdout
            if not screen.startswith(b"P6"):
                raise RuntimeError("Guest did not produce a PPM framebuffer")
            with args.output.open("xb") as output:
                output.write(screen)
        else:
            docker(*command, *(str(v) for v in getattr(args, "values", [])))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--use-live-server", action="store_true",
                        help="Separate opt-in guest whose in-game writes reach the existing Mac server")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("build", "start", "status", "view", "connect", "install", "launch", "back"):
        sub.add_parser(name)
    setup = sub.add_parser("prepare")
    for arg in ("--iso", "--apk", "--obb"):
        setup.add_argument(arg, type=Path, required=True)
    sub.add_parser("frame").add_argument("output", type=Path, help="New .ppm file")
    for name, nargs in (("tap", 2), ("swipe", 5)):
        sub.add_parser(name).add_argument("values", nargs=nargs, type=int)
    args = parser.parse_args(argv)
    require_local_docker()
    sandbox = Sandbox(args.use_live_server)
    if args.action == "build":
        # Do not include Mac client files or captures in the runtime build context.
        docker("build", "-t", RUNTIME, "-", input=(HERE / "Dockerfile").read_bytes())
        if not args.use_live_server:
            docker("build", "-t", SERVER, str(ROOT))
    elif args.action == "prepare":
        sandbox.prepare(args.iso, args.apk, args.obb)
    elif args.action == "start":
        sandbox.start()
    elif args.action == "connect":
        sandbox.connect()
    else:
        sandbox.control(args.action, args)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
