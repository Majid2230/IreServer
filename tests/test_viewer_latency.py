"""Headless checks for the display pipe. No Docker, Android or Tk window."""
from contextlib import nullcontext
from io import BufferedReader, BytesIO
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import display
import device
import graphics


FRAME = b"P6\n800 600\n255\n" + b"\x00\x10\xff" * 480000
DOWN = [200, 400, True, 0]
UP = [0, 0, False, 0]
LEFT = [550, 800, True, 1]


class ViewerLatency(unittest.TestCase):
    def test_gl_reads_rendered_colors_without_requesting_a_qmp_surface(self):
        surface = Mock()
        surface.capture.return_value = FRAME
        with patch.object(display, "qmp", side_effect=AssertionError):
            self.assertEqual(display.capture(SimpleNamespace(surface=surface)), FRAME)
            surface.capture.assert_called_once_with()

    def test_edition_geometry_keeps_original_game_separate(self):
        with patch.object(graphics, "prepare", return_value=["-display", "sdl,gl=on"]) as setup:
            with patch.object(device, "PACKAGE", "com.tenbirds.ire"):
                self.assertEqual(device.geometry(), ("6", ["-vga", "std", "-display", "none"],
                                   "nomodeset xforcevesa vga=0x343 DPI=160"))
                setup.assert_not_called()
            with patch.object(device, "PACKAGE", "local.ire.solo"):
                cores, flags, mode = device.geometry()
                self.assertEqual(cores, "8")
                self.assertIn("sdl,gl=on", flags)
                self.assertEqual(mode, f"video={graphics.WIDTH}x{graphics.HEIGHT} DPI={graphics.DPI}")
                self.assertNotIn("HWACCEL=0", mode)
                setup.assert_called_once_with()

    def test_scale_once_per_frame_with_reused_buffers_and_handle_boot_resolution(self):
        screen = SimpleNamespace(configure=Mock())
        tk = Mock()
        small, enlarged = Mock(), Mock()
        tk.PhotoImage.side_effect = [small, enlarged]
        small.width.return_value, small.height.return_value = 400, 300
        display.present(screen, tk, b"one")
        display.present(screen, tk, b"two")
        self.assertIs(screen.frame, enlarged)
        self.assertEqual(tk.PhotoImage.call_count, 2)
        small.configure.assert_called_once_with(data=b"two", format="ppm")
        self.assertEqual(small.tk.call.call_count, 2)
        small.tk.call.assert_called_with(str(enlarged), "copy", str(small), "-zoom", 2, 2)
        screen.configure.assert_called_once_with(image=enlarged)
        small.width.return_value, small.height.return_value = 800, 600
        display.present(screen, tk, b"boot")
        self.assertIs(screen.frame, small)
        self.assertEqual(small.tk.call.call_count, 2)
        display.present(screen, tk, b"more")
        self.assertEqual(screen.configure.call_count, 2)

    def test_short_taps_and_text_do_not_delay_another_finger(self):
        pad = display.GuestInput(None)
        with patch.object(display, "qmp") as send, \
                patch.object(display.time, "sleep", side_effect=AssertionError), \
                patch.object(display.time, "monotonic", return_value=1.) as clock:
            pad.pending.extend([DOWN, UP, DOWN, "A", "b", LEFT])
            self.assertAlmostEqual(pad.dispatch(), 1.04)
            self.assertEqual(set(pad.active), {0, 1})
            self.assertEqual(pad.pending, [UP, DOWN, "b"])
            clock.return_value = 1.05
            self.assertAlmostEqual(pad.dispatch(), 1.09)
            self.assertEqual(pad.pending, [UP, DOWN])
            clock.return_value = 1.10
            self.assertIsNone(pad.dispatch())
            self.assertEqual(pad.active[0], 1.10)
            pad.release()
            self.assertFalse(pad.active)
        changes = [e["data"]["down"] for c in send.call_args_list
                   for e in c.kwargs.get("events", []) if e["type"] == "btn"]
        self.assertEqual(changes, [True, False])

    def test_short_reads_and_invalid_frames_fail_cleanly(self):
        for message in (b"", b"\0", b"\xff" * 4, b"\0\0\0\x07short"):
            with self.subTest(message=message):
                link = display.ViewerLink("ire-solo-edition")
                link.proc = Mock(stdout=BytesIO(message))
                link._receive()
                with self.assertRaises(RuntimeError):
                    link.tick(display.ViewerControls())

    def test_one_outstanding_frame_partial_writes_and_idle_pacing(self):
        link = display.ViewerLink("ire-solo-edition")
        link.proc = Mock()
        controls = display.ViewerControls()
        sent = bytearray()

        def split(fd, packet):
            if not sent:
                sent.extend(packet[:5])
                return 5
            sent.extend(packet)
            return len(packet)

        with patch.object(display.os, "write", side_effect=split), \
                patch.object(display.time, "monotonic", return_value=5.) as clock:
            self.assertIsNone(link.tick(controls))
            self.assertTrue(link.pending)
            controls.pointer(*DOWN[:3])
            link.tick(controls)
            clock.return_value += .25
            link.tick(controls)
            self.assertEqual([json.loads(row) for row in sent.splitlines()],
                             [dict(frame=True, events=[]), dict(frame=False, events=[DOWN])])
            for _ in range(9):
                link.replies.put(b"")
                self.assertEqual(link.tick(controls), b"")
                clock.return_value += .11
            self.assertEqual(link.duplicates, 9)
            self.assertAlmostEqual(link.next_frame, clock.return_value - .01)
            link.replies.put(FRAME)
            self.assertEqual(link.tick(controls), FRAME)
            self.assertEqual(link.duplicates, 0)

    def test_stalled_frame_and_input_pipe_report_reconnect(self):
        link = display.ViewerLink("ire-solo-edition")
        link.proc = Mock()
        controls = display.ViewerControls()
        with patch.object(display.os, "write", side_effect=lambda fd, data: len(data)), \
                patch.object(display.time, "monotonic", return_value=10.) as clock:
            link.tick(controls)
            clock.return_value += link.STALL_TIMEOUT
            with self.assertRaisesRegex(RuntimeError, "return a frame"):
                link.tick(controls)
            # A frame received at the deadline is handled normally.
            link.replies.put(FRAME)
            self.assertEqual(link.tick(controls), FRAME)

        link = display.ViewerLink("ire-solo-edition")
        link.proc = Mock()
        link.next_frame = 1000.0
        controls.pointer(*DOWN[:3])
        with patch.object(display.os, "write", side_effect=BlockingIOError), \
                patch.object(display.time, "monotonic", return_value=20.) as clock:
            link.tick(controls)
            clock.return_value += link.STALL_TIMEOUT
            with self.assertRaisesRegex(RuntimeError, "input pipe"):
                link.tick(controls)

    def test_legacy_list_and_frame_command_are_still_full_ppms(self):
        for single in (True, False):
            source = Mock(buffer=BufferedReader(BytesIO(b"[]\n[]\n")))
            sink = Mock(buffer=BytesIO())
            with patch.object(display, "monitor", return_value=nullcontext(None)), \
                    patch.object(display, "capture", return_value=FRAME), \
                    patch.object(display.sys, "stdin", source), patch.object(display.sys, "stdout", sink):
                display.console(single)
            full = len(FRAME).to_bytes(4, "big") + FRAME
            self.assertEqual(sink.buffer.getvalue(), FRAME if single else full * 2)

    def test_real_pipes_duplicate_skipping_and_eof_release(self):
        # Deliberately pause the reader. A 1.4 MB frame exceeds pipe capacity,
        # but even then the guest must process new input and let us quit.
        read_input, write_input = os.pipe()
        read_frames, write_frames = os.pipe()
        proc = Mock(stdin=os.fdopen(write_input, "wb"), stdout=os.fdopen(read_frames, "rb"))
        captured, touched = threading.Event(), threading.Event()
        errors = []
        def run_guest():
            try:
                with os.fdopen(read_input, "rb") as source, os.fdopen(write_frames, "wb") as sink:
                    display.stream_view(None, source, sink)
            except Exception as exc:
                errors.append(exc)
        guest = threading.Thread(target=run_guest, daemon=True)
        proc.wait.side_effect = lambda timeout: guest.join(timeout)
        controls = display.ViewerControls()
        link = display.ViewerLink("ire-solo-edition")
        receive = link._receive
        def delayed_read():
            touched.wait(2)
            receive()
        with patch.object(display.subprocess, "Popen", return_value=proc), \
                patch.object(display, "capture", side_effect=lambda _: captured.set() or FRAME), \
                patch.object(display, "qmp", side_effect=lambda *a, **kw: touched.set()) as send, \
                patch.object(link, "_receive", delayed_read):
            guest.start()
            with link:
                self.assertIsNone(link.tick(controls))
                self.assertTrue(captured.wait(1))
                controls.pointer(*DOWN[:3])
                self.assertIsNone(link.tick(controls))
                self.assertTrue(touched.wait(1))
                frames = []
                deadline = time.monotonic() + 2
                while len(frames) < 2 and time.monotonic() < deadline:
                    data = link.tick(controls)
                    if data is not None:
                        frames.append(data)
                    time.sleep(.002)
                self.assertEqual(frames, [FRAME, b""])
        self.assertFalse(guest.is_alive())
        self.assertFalse(link.reader.is_alive())
        self.assertFalse(errors)
        self.assertEqual(send.call_args.kwargs["events"][-1]["data"]["down"], False)
