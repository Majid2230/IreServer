"""Container-only Xvfb, SDL and VirGL display for the private Android guest."""
import ctypes as c
import os
from pathlib import Path
import subprocess
import time

# Tell every new capture process the actual dimensions of this boot.
# /tmp is a private tmpfs, also cleared when the guest is restarted.
_HIRES = Path("/tmp/ire-x11/mac-800")
def dimensions(start_high, already_high):
    return (800, 600, 160) if start_high or already_high else (400, 300, 92)


WIDTH, HEIGHT, DPI = dimensions(os.environ.get("IRE_MAC_SCREEN") == "800", _HIRES.is_file())
DISPLAY = ":88"
HEADER = f"P6\n{WIDTH} {HEIGHT}\n255\n".encode()


def prepare():
    """Start the private X server and return the QEMU display arguments."""
    runtime = Path("/tmp/ire-x11")
    runtime.mkdir(mode=0o700, exist_ok=True)
    if WIDTH == 800:
        _HIRES.touch(mode=0o600)
    os.environ.update(DISPLAY=DISPLAY, LIBGL_ALWAYS_SOFTWARE="1", GALLIUM_DRIVER="llvmpipe",
                      LP_NUM_THREADS="4", SDL_VIDEODRIVER="x11", SDL_AUDIODRIVER="dummy",
                      XDG_RUNTIME_DIR=str(runtime), GDK_BACKEND="x11")
    with (runtime / "server.log").open("ab") as log:
        server = subprocess.Popen(
            ["Xvfb", DISPLAY, "-screen", "0", f"{WIDTH}x{HEIGHT}x24",
             "-nolisten", "tcp", "-noreset", "+extension", "GLX"],
            stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Xvfb startup failed")
                if Path("/tmp/.X11-unix/X88").exists():
                    break
                time.sleep(.05)
            else:
                raise RuntimeError("Timed out starting Xvfb")
            subprocess.run(["glxinfo", "-B"], check=True, stdout=log, stderr=log, timeout=8)
        except BaseException:
            server.terminate()
            try:
                server.wait(timeout=2)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
            raise
    return ["-vga", "none", "-device", f"virtio-vga-gl,xres={WIDTH},yres={HEIGHT}",
            "-display", "sdl,gl=on", "-full-screen"]


class _Image(c.Structure):
    # XImage prefix through the channel masks. Xlib owns the trailing fields.
    _fields_ = ([(s, c.c_int) for s in ("width", "height", "xoffset", "format")] +
                [("data", c.c_void_p)] +
                [(s, c.c_int) for s in ("order", "unit", "bit_order", "pad", "depth", "stride", "bpp")] +
                [(s, c.c_ulong) for s in ("red", "green", "blue")])


def _xlib():
    x = c.CDLL("libX11.so.6")
    display, window, integer, size, ptr = c.c_void_p, c.c_ulong, c.c_int, c.c_uint, c.POINTER
    x.XOpenDisplay.argtypes, x.XOpenDisplay.restype = [c.c_char_p], display
    x.XDefaultRootWindow.argtypes, x.XDefaultRootWindow.restype = [display], window
    x.XQueryTree.argtypes = [display, window, ptr(window), ptr(window), ptr(ptr(window)), ptr(size)]
    x.XGetGeometry.argtypes = [display, window, ptr(window), ptr(integer), ptr(integer)] + [ptr(size)] * 4
    x.XMoveResizeWindow.argtypes = [display, window, integer, integer, size, size]
    x.XGetImage.argtypes = [display, window, integer, integer, size, size, c.c_ulong, integer]
    x.XGetImage.restype = ptr(_Image)
    x.XDestroyImage.argtypes = [ptr(_Image)]
    x.XFree.argtypes = [c.c_void_p]
    for func in (x.XGrabServer, x.XUngrabServer, x.XFlush, x.XCloseDisplay):
        func.argtypes = [display]
    return x


class Grab:
    """Capture the rendered SDL surface, including OpenGL scanout."""
    def __init__(self):
        self.x = _xlib()
        self.display = self.x.XOpenDisplay(DISPLAY.encode())
        if not self.display:
            raise RuntimeError("Cannot connect to the private display")
        self.root = self.x.XDefaultRootWindow(self.display)
        self.last = None
        self.next_fit = 0
        self.boot_until = time.monotonic() + 120

    def _fit(self):
        # SDL can create a second oversized window when firmware hands off to Android.
        # Keep the root child list stable until the geometry checks finish.
        x, display, ref = self.x, self.display, c.byref
        root, parent, children, count = c.c_ulong(), c.c_ulong(), c.POINTER(c.c_ulong)(), c.c_uint()
        left, top = c.c_int(), c.c_int()
        width, height, border, depth = (c.c_uint() for _ in range(4))
        x.XGrabServer(display)
        try:
            if not x.XQueryTree(display, self.root, ref(root), ref(parent), ref(children), ref(count)):
                return
            for i in range(count.value):
                win = children[i]
                if not x.XGetGeometry(display, win, ref(root), ref(left), ref(top), ref(width),
                                      ref(height), ref(border), ref(depth)):
                    continue
                if width.value < 300 or height.value < 200:
                    continue
                if (left.value, top.value, width.value, height.value) != (0, 0, WIDTH, HEIGHT):
                    x.XMoveResizeWindow(display, win, 0, 0, WIDTH, HEIGHT)
        finally:
            x.XUngrabServer(display)
            x.XFlush(display)
            if children:
                x.XFree(children)

    def capture(self):
        if not self.display:
            raise RuntimeError("Display closed")
        now = time.monotonic()
        if now >= self.next_fit:
            self._fit()
            self.next_fit = now + (.5 if now < self.boot_until else 10)
        image = self.x.XGetImage(self.display, self.root, 0, 0, WIDTH, HEIGHT, 0xffffffff, 2)
        if not image:
            raise RuntimeError("Cannot capture the private display")
        try:
            r = image.contents
            if (r.width, r.height, r.bpp, r.stride, r.order, r.red, r.green, r.blue) != (
                    WIDTH, HEIGHT, 32, 4 * WIDTH, 0, 0xff0000, 0xff00, 0xff):
                raise RuntimeError("Unexpected Xvfb pixel layout")
            frame = c.string_at(r.data, r.height * r.stride)
        finally:
            self.x.XDestroyImage(image)
        if frame != self.last:
            rgb = bytearray(WIDTH * HEIGHT * 3)
            rgb[0::3], rgb[1::3], rgb[2::3] = frame[2::4], frame[1::4], frame[::4]
            self.ppm = HEADER + rgb
            self.last = frame
        return self.ppm

    def close(self):
        if self.display:
            self.x.XCloseDisplay(self.display)
            self.display = None
