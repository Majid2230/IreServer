"""Exercise the optional edition footer without starting Docker or Tk."""
from contextlib import redirect_stdout
import http.client
from io import StringIO
from pathlib import Path
import select
import subprocess
import sys
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "android_x86"))
import display


class BudgetViewer(unittest.TestCase):
    def test_integer_amounts_and_bad_or_empty_data(self):
        for cents, expected in ((10000, "$100.00"), (9901, "$99.01"), (5, "$0.05"), (0, "$0.00")):
            self.assertEqual(display.budget_text(f"[{cents},10000,1]"),
                             f"Virtual shop    {expected} left / 72h allowance")
        for line in ("", "null", "{}", "[true,5,3]", "[0.3,2,1]", "[1,1,-1]",
                     "[10,5,1]", "[10001,10000,1]", "[-1,10000,1]", "[1,1]", "garbled"):
            self.assertEqual(display.budget_text(line), "")

    def test_edition_only_and_no_process_if_missing(self):
        with patch.object(display.subprocess, "Popen", side_effect=OSError("unavailable")) as start:
            for vm in ("ire-x86-live", "ire-x86-alternate", "other"):
                with display.BudgetFeed(vm) as feed:
                    self.assertEqual(feed.read(), "")
            start.assert_not_called()
            with display.BudgetFeed("ire-solo-edition") as feed:
                self.assertEqual(feed.read(), "")
            start.assert_called_once()

    def test_nonblocking_reads_split_updates_204_and_expiration(self):
        process = Mock()
        process.stdout.fileno.return_value = 13
        process.stdout.read.side_effect = [
            None, b"[99", b"99,10000,1]\n", None, b"[430,10000,1]\n[91,10000,1]\n",
            b"\n", b"[100,10000,1]\n", None, b""]
        with patch.object(display.subprocess, "Popen", return_value=process) as start, \
                patch.object(display.os, "set_blocking") as nonblocking, \
                patch.object(display.time, "monotonic", return_value=20) as clock:
            with display.BudgetFeed("ire-solo-edition") as feed:
                nonblocking.assert_called_once_with(13, False)
                self.assertEqual(feed.read(), "")
                self.assertEqual(feed.read(), "")
                self.assertIn("$99.99", feed.read())
                self.assertIn("$99.99", feed.read())
                self.assertIn("$0.91", feed.read())
                self.assertEqual(feed.read(), "")
                self.assertIn("$1.00", feed.read())
                clock.return_value += 8
                self.assertEqual(feed.read(), "")
                self.assertEqual(feed.read(), "")
            start.assert_called_once()
            self.assertEqual(start.call_args.args[0][:4], ["docker", "exec", "-i", "ire-solo-edition-api"])
            self.assertEqual(start.call_args.kwargs["bufsize"], 0)
            process.stdin.close.assert_called_once()
            process.stdout.close.assert_called_once()
            process.wait.assert_called_once()
            process.terminate.assert_not_called()

    def test_stuck_process_shutdown_is_bounded(self):
        process = Mock()
        process.wait.side_effect = [subprocess.TimeoutExpired("exec", 0.4),
                                    subprocess.TimeoutExpired("exec", 0.25), 0]
        with patch.object(display.subprocess, "Popen", return_value=process), \
                patch.object(display.os, "set_blocking"):
            with display.BudgetFeed("ire-solo-edition"):
                pass
        process.terminate.assert_called_once()
        process.kill.assert_called_once()
        process.stdout.close.assert_called_once()
        self.assertLess(sum(c.kwargs["timeout"] for c in process.wait.call_args_list), 1)

    def test_watcher_reuses_one_loopback_connection_and_stops_on_eof(self):
        def response(status, body=b""):
            r = Mock(status=status)
            r.read.return_value = body
            return r
        client = Mock()
        client.getresponse.side_effect = [
            response(204), response(200, b'{"remaining_cents":45,"limit_cents":10000,"reset_at":42}'),
            response(500), OSError("local API restarted"), response(200, b"{}"),
            response(200, b'{"remaining_cents":0,"limit_cents":10000,"reset_at":43}')]
        output = StringIO()
        with patch.object(http.client, "HTTPConnection", return_value=client) as connect, \
                patch.object(select, "select", side_effect=[([],[],[])] * 11 + [([sys.stdin],[],[])]), \
                redirect_stdout(output):
            exec(display._BUDGET_MONITOR, {})
        connect.assert_called_once_with("127.0.0.1", 8080, timeout=1)
        self.assertEqual(client.request.call_args_list, [call("GET", "/local-budget")] * 6)
        self.assertEqual(output.getvalue().splitlines(), ["", "[45, 10000, 42]", "", "", "",
                                                      "[0, 10000, 43]"])
        self.assertTrue(client.close.called)
