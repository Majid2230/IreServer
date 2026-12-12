"""Private QEMU framebuffer and touchscreen viewer. No network listener."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


def qmp(stream, name, **arguments):
    request = {"execute": name, "arguments": arguments}
    stream.write(json.dumps(request).encode() + b"\n")
    stream.flush()
    while True:
        line = stream.readline()
        if not line:
            raise RuntimeError("QEMU closed the monitor")
        result = json.loads(line)
        if "error" in result:
            raise RuntimeError(result["error"]["desc"])
        if "return" in result:
            return result["return"]


@contextmanager
def monitor():
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(10)
        sock.connect("/tmp/monitor")
        with sock.makefile("rwb") as stream:
            if "QMP" not in json.loads(stream.readline()):
                raise RuntimeError("No QEMU greeting")
            qmp(stream, "qmp_capabilities")
            yield stream


def capture(stream):
    screen = Path("/tmp/ire-screen.ppm")
    qmp(stream, "screendump", filename=str(screen))
    return screen.read_bytes()


def pointer_events(x, y, pressed, slot=0, other_active=False):
    """QEMU maps these events to Android's multitouch input device."""
    if (type(x) is not int or type(y) is not int or not 0 <= x <= 32767 or not 0 <= y <= 32767
            or type(slot) is not int or slot not in (0, 1)
            or pressed is not None and type(pressed) is not bool):
        raise ValueError("Invalid pointer event")

    def contact(kind, axis="x", value=0):
        return {"type": "mtt", "data": {
            "type": kind, "slot": slot, "tracking-id": -1 if kind == "end" else slot + 1,
            "axis": axis, "value": value}}

    state = {"type": "btn", "data": {"button": "touch", "down": pressed}}
    if pressed is False:
        return [contact("end")] + ([] if other_active else [state])
    events = [state] if pressed and not other_active else []
    events.extend((contact("begin" if pressed else "update"), contact("data", "x", x), contact("data", "y", y)))
    return events


def key_codes(char):
    special = {"Return": "ret", "BackSpace": "backspace", "Escape": "esc", "space": "spc"}
    if char in special:
        return [special[char]]
    if isinstance(char, str) and len(char) == 1 and char.isascii() and char.isalnum():
        return (["shift"] if char.isupper() else []) + [char.lower()]
    raise ValueError("Unsupported key")


def send_input(stream, event, active):
    if isinstance(event, str):
        keys = [{"type": "qcode", "data": name} for name in key_codes(event)]
        qmp(stream, "send-key", keys=keys, **{"hold-time": 35})
        time.sleep(.04)
        return
    x, y, pressed, slot = event
    events = pointer_events(x, y, pressed, slot, other_active=bool(active.keys() - {slot}))
    if pressed is True:
        if slot in active:
            return
        active[slot] = time.monotonic()
    elif slot not in active:
        return
    elif pressed is False:
        # A click can arrive in the same batch as the press. Give the guest
        # time to register it, even while the software renderer is busy.
        time.sleep(max(0, .09 - (time.monotonic() - active.pop(slot))))
    qmp(stream, "input-send-event", events=events)


def console(single=False):
    """Inside the sandbox, handle only the local display and input devices."""
    with monitor() as stream:
        if single:
            sys.stdout.buffer.write(capture(stream))
            return
        active = {}
        try:
            for line in sys.stdin.buffer:
                for event in json.loads(line):
                    send_input(stream, event, active)
                data = capture(stream)
                sys.stdout.buffer.write(len(data).to_bytes(4) + data)
                sys.stdout.buffer.flush()
        finally:
            for slot in list(active):
                send_input(stream, [0, 0, False, slot], active)


DIRECTIONS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}

# Centers on the guest's 800x600 framebuffer, including Aker's Memory.
# The skill button moves slightly with the HUD. This point hits both layouts.
COMBAT_KEYS = {
    "a": ("Green attack", 735, 484),
    "s": ("Red attack", 620, 537),
    "d": ("Dodge", 729, 376),
    "f": ("Guard", 624, 428),
    "q": ("Skill", 500, 540),
    "w": ("Potion", 520, 449),
    "e": ("Target", 729, 272),
}


def joystick(previous, keys):
    """A second contact, centered on the movement stick at 4:3."""
    if keys == previous:
        return []
    center = [157 * 32767 // 799, 443 * 32767 // 599]
    if not keys:
        return [[*center, False, 1]]
    dx = sum(DIRECTIONS[k][0] for k in keys)
    dy = sum(DIRECTIONS[k][1] for k in keys)
    start = [] if previous else [[*center, True, 1]]
    return start + [[center[0] + dx * 2730, center[1] + dy * 3640, None, 1]]


class ViewerControls:
    """Translate Mac input to the existing two-finger guest protocol."""
    def __init__(self):
        self.combat = False
        self.queue = []
        self.arrows = set()
        self.held = set()
        self.owner = None  # Slot 0 belongs to a single key or the mouse.
        self.pending_release = None

    def move(self, arrows):
        self.queue.extend(joystick(self.arrows, arrows))
        self.arrows = arrows

    def release_button(self):
        if self.owner is not None:
            self.queue.append([0, 0, False, 0])
            self.owner = None

    def flush_release(self):
        if self.pending_release:
            name, _ = self.pending_release
            self.pending_release = None
            self.held.discard(name)
            if self.owner == name:
                self.release_button()

    def key(self, keysym, down, char="", timestamp=None, state=0):
        # Tk can change case between keydown and keyup when Shift is released.
        name = "tab" if keysym in ("ISO_Left_Tab", "BackTab") else keysym.lower()
        # Leave Control and Mac Command shortcuts such as ⌘W to the host.
        # Always honor keyup, even if a modifier was pressed in the meantime.
        if down and state & 0x0C and (name == "tab" or self.combat and name in COMBAT_KEYS):
            return
        # Some Tk builds repeat as an adjacent up/down pair at the same time.
        # Defer the up until the next event or frame to recognize that pair.
        if down and timestamp and self.pending_release == (name, timestamp):
            self.pending_release = None
            return
        self.flush_release()
        if keysym in DIRECTIONS:
            self.move(self.arrows | {keysym} if down else self.arrows - {keysym})
        elif not down:
            if name in self.held:
                self.pending_release = (name, timestamp)
        elif name in self.held:
            return
        elif name == "tab":
            self.held.add(name)
            self.release_button()
            self.combat = not self.combat
        elif self.combat and name in COMBAT_KEYS:
            self.held.add(name)
            if self.owner != "mouse":
                self.release_button()
                _, x, y = COMBAT_KEYS[name]
                self.owner = name
                self.queue.append([x * 32767 // 799, y * 32767 // 599, True, 0])
        else:
            text = char if len(char) == 1 and char.isalnum() else keysym
            try:
                key_codes(text)
            except ValueError:
                return
            self.queue.append(text)

    def pointer(self, x, y, down):
        self.flush_release()
        if down is True and self.owner is None:
            self.owner = "mouse"
            self.queue.append([x, y, True, 0])
        elif self.owner == "mouse":
            if down is False:
                self.release_button()
            elif down is None:
                if self.queue and isinstance(self.queue[-1], list) and self.queue[-1][2:] == [None, 0]:
                    self.queue.pop()
                self.queue.append([x, y, None, 0])

    def unfocus(self):
        self.pending_release = None
        self.held.clear()
        self.move(set())
        self.release_button()

    def drain(self):
        self.flush_release()
        events, self.queue = self.queue, []
        return events


# This helper runs once per viewer in the edition's private API container.
# Reuse the loopback HTTP connection while the viewer is open. EOF on the
# docker exec pipe ends the loop even when there is no character yet.
_BUDGET_MONITOR = """
import http.client
import json
import select
import sys

client = http.client.HTTPConnection("127.0.0.1", 8080, timeout=1)
try:
    while not select.select([sys.stdin], [], [], 0)[0]:
        line = ""
        try:
            client.request("GET", "/local-budget")
            response = client.getresponse()
            raw = response.read(2049)
            if len(raw) > 2048:
                client.close()
            elif response.status == 200:
                data = json.loads(raw)
                line = json.dumps([data["remaining_cents"], data["limit_cents"], data["reset_at"]])
        except (OSError, http.client.HTTPException, KeyError, ValueError, TypeError):
            client.close()
        print(line, flush=True)
        if select.select([sys.stdin], [], [], 2)[0]:
            break
finally:
    client.close()
"""


def budget_text(line):
    """Format whole cents only. Never show a malformed or missing balance as zero."""
    try:
        values = json.loads(line)
    except (TypeError, ValueError):
        return ""
    if (not isinstance(values, list) or len(values) != 3
            or not all(type(value) is int for value in values)):
        return ""
    cents, limit, reset = values
    if not 0 <= cents <= limit or limit <= 0 or reset <= 0:
        return ""
    return f"Virtual shop    ${cents // 100:,}.{cents % 100:02d} left today"


class BudgetFeed:
    """Read the latest complete line from a nonblocking pipe on the Mac."""
    def __init__(self, vm):
        self.vm = vm
        self.process = None
        self.pending = b""
        self.label = ""
        self.expires = 0

    def __enter__(self):
        if self.vm == "ire-solo-edition":
            try:
                self.process = subprocess.Popen(
                    ["docker", "exec", "-i", "ire-solo-edition-api", "python", "-B", "-c",
                     _BUDGET_MONITOR], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, bufsize=0)
                os.set_blocking(self.process.stdout.fileno(), False)
            except OSError:
                self.close()
        return self

    def read(self):
        if not self.process:
            return ""
        try:
            chunk = self.process.stdout.read(4096)
        except (OSError, ValueError):
            return ""
        if chunk == b"":
            return ""
        if chunk:
            self.pending += chunk
            lines, delimiter, tail = self.pending.rpartition(b"\n")
            if delimiter:
                self.label = budget_text(lines.rsplit(b"\n", 1)[-1])
                self.expires = time.monotonic() + 7
                self.pending = tail
            if len(self.pending) > 4096:
                self.pending, self.label = b"", ""
        return self.label if time.monotonic() < self.expires else ""

    def close(self):
        proc, self.process = self.process, None
        if not proc:
            return
        try:
            proc.stdin.close()
            try:
                proc.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=0.25)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=0.25)
        except (OSError, subprocess.SubprocessError):
            pass
        finally:
            proc.stdout.close()

    def __exit__(self, *_):
        self.close()


def view(vm):
    """On the Mac, display PPM data delivered over docker exec."""
    try:
        import tkinter as tk
    except ImportError as exc:
        raise RuntimeError("This Python has no Tk. Use frame, tap and swipe instead.") from exc
    window = tk.Tk()
    screen = tk.Label(window, borderwidth=0)
    screen.pack()
    controls = ViewerControls()
    hints = "    ".join(f"{k.upper()} {label}" for k, (label, _, _) in COMBAT_KEYS.items())
    guide = tk.Label(window, text=hints + "    |    Tab to type", bg="#191716", fg="#ffe6b3", pady=5)
    failure = []
    footer = None
    if vm == "ire-solo-edition":
        footer = tk.Label(window, bg="#191716", fg="#f5d79d", pady=4)

    def refresh_budget():
        text = budget.read()
        if text != footer.cget("text"):
            footer.configure(text=text)
            if text:
                footer.pack(fill="x")
            else:
                footer.pack_forget()
        window.after(300, refresh_budget)

    def show_mode():
        if controls.combat:
            guide.pack(fill="x")
            hint = "Combat keys on"
        else:
            guide.pack_forget()
            hint = "Tab for combat keys"
        window.title(f"Ire • {vm}    |    Arrows to move    •    Click or drag    •    {hint}")

    show_mode()

    def pointer(event, down):
        x = max(0, min(32767, event.x * 32767 // max(1, screen.winfo_width() - 1)))
        y = max(0, min(32767, event.y * 32767 // max(1, screen.winfo_height() - 1)))
        controls.pointer(x, y, down)

    def key(event, down):
        previous = controls.combat
        controls.key(event.keysym, down, event.char, event.time, event.state)
        if controls.combat != previous:
            show_mode()
        if event.keysym in ("Tab", "ISO_Left_Tab", "BackTab"):
            return "break"  # Keep Tk focus on the viewer.

    def update():
        try:
            proc.stdin.write(json.dumps(controls.drain()).encode() + b"\n")
            proc.stdin.flush()
            size = int.from_bytes(proc.stdout.read(4))
            if not 0 < size <= 32 * 1024 * 1024:
                raise RuntimeError("Guest display unavailable")
            screen.frame = tk.PhotoImage(data=proc.stdout.read(size), format="ppm")
            screen.configure(image=screen.frame)
            window.after(50, update)
        except (OSError, RuntimeError, tk.TclError) as exc:
            failure.append(str(exc))
            window.destroy()

    window.bind("<KeyPress>", lambda e: key(e, True))
    window.bind("<KeyRelease>", lambda e: key(e, False))
    window.bind("<FocusOut>", lambda e: controls.unfocus())
    screen.bind("<ButtonPress-1>", lambda e: pointer(e, True))
    screen.bind("<B1-Motion>", lambda e: pointer(e, None))
    screen.bind("<ButtonRelease-1>", lambda e: pointer(e, False))
    with subprocess.Popen(["docker", "exec", "-i", vm, "python", "device.py", "view"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc, BudgetFeed(vm) as budget:
        window.after(10, update)
        if footer is not None:
            window.after(300, refresh_budget)
        window.mainloop()
    if failure:
        raise RuntimeError(failure[0])
