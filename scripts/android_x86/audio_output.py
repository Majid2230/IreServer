"""Optional, output-only QEMU audio. Only raw PCM crosses docker exec."""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import socket
import struct
import subprocess
import sys

RATE = 44100
BLOCK = 4096  # 1024 stereo s16le frames, about 23 ms
FIFO = "/tmp/ire-speaker.wav"
# Abstract Unix sockets live in the isolated Linux network namespace and
# disappear automatically when the player exits. No TCP or UDP listener.
LISTENER = b"\0ire-speaker"
WAVE = struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", 0, b"WAVEfmt ", 16, 1, 2,
                   RATE, RATE * 4, 4, 16, b"data", 0)


def prepare():
    """Call inside device.start() before launching QEMU, only when requested."""
    os.mkfifo(FIFO, 0o600)
    subprocess.Popen([sys.executable, __file__, "bridge"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return ["-audiodev", f"wav,id=ire,path={FIFO},out.frequency={RATE},out.channels=2,out.format=s16",
            "-device", "intel-hda", "-device", "hda-output,audiodev=ire"]


def _bridge(source, sender):
    # QEMU's WAV backend emits a 44-byte header with zero sizes until close.
    # Always drain the FIFO, even if the guest is silent or the listener exits.
    valid = source.read(len(WAVE)) == WAVE
    sender.setblocking(False)
    while data := source.read(BLOCK):
        if valid and len(data) % 4 == 0:
            try:
                sender.sendto(data, LISTENER)
            except OSError:
                # No listener, or the player fell behind. Never stall QEMU.
                pass


def bridge():
    with open(FIFO, "rb") as source, socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
        _bridge(source, sender)


def stream():
    if not Path(FIFO).is_fifo():
        raise RuntimeError("No audio device on this guest. Enable audio at its next boot.")
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as listener:
        listener.bind(LISTENER)
        # Closing docker exec's stdin ends this session even during silence.
        while 0 not in select.select([0, listener], [], [])[0]:
            data = listener.recv(BLOCK)
            if data and len(data) % 4 == 0:
                sys.stdout.buffer.write(data)
                sys.stdout.buffer.flush()


def _mac_output(source, audio):
    """Feed AudioToolbox output buffers. No microphone or system mixer access."""
    import ctypes as c
    import queue

    data = source.read(BLOCK)
    if not data or len(data) % 4:
        return

    class Buffer(c.Structure):
        # Prefix of AudioQueueBuffer. The queue owns and frees the buffers.
        _fields_ = [("capacity", c.c_uint32), ("data", c.c_void_p), ("size", c.c_uint32)]

    def check(status):
        if status:
            raise RuntimeError(f"AudioQueue error {status}")

    free = queue.SimpleQueue()
    pointer = c.POINTER(Buffer)

    @c.CFUNCTYPE(None, c.c_void_p, c.c_void_p, pointer)
    def recycle(_user, _queue, buffer):
        free.put(buffer)

    # AudioStreamBasicDescription, native little-endian packed signed LPCM.
    fmt = struct.pack("=d8I", RATE, int.from_bytes(b"lpcm", "big"), 4 | 8, 4, 1, 4, 2, 16, 0)
    handle = c.c_void_p()
    check(audio.AudioQueueNewOutput(fmt, recycle, None, None, None, 0, c.byref(handle)))
    try:
        # kAudioQueueParam_Volume affects this stream alone.
        check(audio.AudioQueueSetParameter(handle, 1, c.c_float(0.25)))
        for _ in range(4):
            buffer = pointer()
            check(audio.AudioQueueAllocateBuffer(handle, BLOCK, c.byref(buffer)))
            free.put(buffer)
        started = False
        while data and len(data) % 4 == 0:
            try:
                buffer = free.get(timeout=2)
            except queue.Empty:
                raise RuntimeError("Audio device stopped responding") from None
            if not buffer.contents.data or len(data) > buffer.contents.capacity:
                raise RuntimeError("Unexpected output buffer")
            c.memmove(buffer.contents.data, data, len(data))
            buffer.contents.size = len(data)
            check(audio.AudioQueueEnqueueBuffer(handle, buffer, 0, None))
            if not started:
                check(audio.AudioQueueStart(handle, None))
                started = True
            data = source.read(BLOCK)
    finally:
        audio.AudioQueueDispose(handle, True)


@contextmanager
def playback(vm):
    """Attach after Sandbox validation. The game remains usable without audio."""
    processes = []
    try:
        if sys.platform == "darwin" and vm in ("ire-x86-private", "ire-x86-live", "ire-solo-edition"):
            try:
                source = subprocess.Popen(["docker", "exec", "-i", vm, "python", "audio_output.py", "stream"],
                                          stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                processes.append(source)
                # Keep native callbacks and blocking audio I/O off the GUI process.
                sink = subprocess.Popen([sys.executable, "-B", __file__, "sink"], stdin=source.stdout)
                processes.append(sink)
                source.stdout.close()
            except OSError as exc:
                print(f"Audio unavailable: {exc}", file=sys.stderr)
        yield
    finally:
        for proc in processes:
            if proc.stdin:
                proc.stdin.close()
            if proc.stdout:
                proc.stdout.close()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["bridge"]:
            bridge()
        elif sys.argv[1:] == ["stream"]:
            stream()
        elif sys.argv[1:] == ["sink"] and sys.platform == "darwin":
            import ctypes
            import ctypes.util

            library = ctypes.util.find_library("AudioToolbox")
            if not library:
                raise RuntimeError("macOS AudioToolbox is unavailable")
            audio = ctypes.CDLL(library)
            audio.AudioQueueSetParameter.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_float]
            _mac_output(sys.stdin.buffer, audio)
        else:
            sys.exit("Start audio from the Android launcher.")
    except (OSError, RuntimeError) as exc:
        sys.exit(f"Audio unavailable: {exc}")
