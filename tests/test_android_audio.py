"""Exercise audio transport and queue ownership without Docker or speakers."""
import ctypes as c
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, call, patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import audio_output as audio


class AudioOutput(unittest.TestCase):
    def test_preparation_is_output_only(self):
        with patch.object(audio.os, "mkfifo") as make, patch.object(audio.subprocess, "Popen") as popen:
            args = audio.prepare()
        make.assert_called_once_with(audio.FIFO, 0o600)
        self.assertEqual(popen.call_args.args[0][-1], "bridge")
        self.assertTrue(popen.call_args.kwargs["start_new_session"])
        self.assertEqual(args, [
            "-audiodev", f"wav,id=ire,path={audio.FIFO},out.frequency=44100,out.channels=2,out.format=s16",
            "-device", "intel-hda", "-device", "hda-output,audiodev=ire",
        ])

    def test_full_output_does_not_stall_or_replay_old_samples(self):
        missing, late, current = [bytes([byte]) * audio.BLOCK for byte in (1, 2, 3)]
        source = BytesIO(audio.WAVE + missing + late + current)
        sender = Mock()
        sender.sendto.side_effect = [ConnectionRefusedError(), BlockingIOError(), audio.BLOCK]
        audio._bridge(source, sender)
        sender.setblocking.assert_called_once_with(False)
        self.assertEqual(sender.sendto.call_args_list,
                         [call(block, audio.LISTENER) for block in (missing, late, current)])
        # Simulate the length field a seekable WAV gets at finalization.
        header_bytes = bytearray(audio.WAVE)
        header_bytes[4:8] = (len(header_bytes) - 8).to_bytes(4, "little")
        with wave.open(BytesIO(header_bytes)) as header:
            self.assertEqual((header.getframerate(), header.getnchannels(), header.getsampwidth()), (44100, 2, 2))

    def test_unsupported_or_incomplete_audio_is_drained_and_muted(self):
        for payload in (bytes(44) + bytes(3 * audio.BLOCK), audio.WAVE + b"abc", b""):
            source = BytesIO(payload)
            sender = Mock()
            audio._bridge(source, sender)
            self.assertEqual(source.tell(), len(payload))
            sender.sendto.assert_not_called()

    def test_idle_listener_exits_on_docker_stdin_close(self):
        with patch.object(Path, "is_fifo", return_value=True), patch.object(audio.socket, "socket") as sock, \
             patch.object(audio.select, "select", return_value=([0], [], [])):
            audio.stream()
        listener = sock.return_value.__enter__.return_value
        listener.bind.assert_called_once_with(audio.LISTENER)
        listener.recv.assert_not_called()

    def test_mac_recycles_bounded_output_and_only_changes_queue_gain(self):
        samples = [bytes([idx]) * audio.BLOCK for idx in range(12)]
        allocated, played = [], []
        api = Mock()
        api.AudioQueueNewOutput.return_value = 0
        api.AudioQueueStart.return_value = 0
        api.AudioQueueSetParameter.return_value = 0

        def allocate(_queue, size, output):
            storage = c.create_string_buffer(size)
            buffer = output._obj._type_(size, c.addressof(storage), 0)
            output._obj.contents = buffer
            allocated.append((storage, buffer))
            return 0

        def enqueue(_queue, buffer, *_args):
            played.append(c.string_at(buffer.contents.data, buffer.contents.size))
            callback = api.AudioQueueNewOutput.call_args.args[1]
            callback(None, None, buffer)
            return 0

        api.AudioQueueAllocateBuffer.side_effect = allocate
        api.AudioQueueEnqueueBuffer.side_effect = enqueue
        audio._mac_output(BytesIO(b"".join(samples)), api)
        self.assertEqual(len(allocated), 4)
        self.assertEqual(played, samples)
        self.assertEqual(api.AudioQueueSetParameter.call_args.args[2].value, 0.25)
        api.AudioQueueStart.assert_called_once()
        api.AudioQueueDispose.assert_called_once()

    def test_silent_guest_leaves_mac_output_closed(self):
        api = Mock()
        audio._mac_output(BytesIO(), api)
        api.AudioQueueNewOutput.assert_not_called()

    def test_shutdown_cleans_up_both_processes_even_if_display_fails(self):
        source, sink = Mock(), Mock(stdin=None, stdout=None)
        with patch.object(sys, "platform", "darwin"), \
             patch.object(audio.subprocess, "Popen", side_effect=[source, sink]) as popen:
            with self.assertRaises(KeyboardInterrupt):
                with audio.playback("ire-x86-live"):
                    raise KeyboardInterrupt()
        self.assertEqual(popen.call_args_list[0].args[0],
                         ["docker", "exec", "-i", "ire-x86-live", "python", "audio_output.py", "stream"])
        self.assertIs(popen.call_args_list[1].kwargs["stdin"], source.stdout)
        source.stdin.close.assert_called_once()
        source.wait.assert_called_once()
        sink.wait.assert_called_once()

    def test_foreign_container_or_unsupported_platform_is_silent(self):
        with patch.object(audio.subprocess, "Popen") as launch:
            for platform, vm in (("darwin", "unrelated"), ("linux", "ire-x86-private")):
                with patch.object(sys, "platform", platform), audio.playback(vm):
                    pass
        launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
