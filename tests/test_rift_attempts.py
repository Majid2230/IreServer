"""Solo Rift request identity across native reconnects, rewards and retries."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from unittest.mock import patch

from crypto_utils import aes_encode_urlsafe
from test_server import EncryptedBMNet


class RiftAttempts(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                     IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gem=10000, gold=1000000)
        with self.db.packet():
            self.player()["quests"]["cleared_map"].update(
                {"20001:1": True, "20035:6": True, "20063:6": True})
        self.room = dict(crack_index=175000, crack_level=1)
        self.pay(175000)

    def player(self):
        return self.db.get_player("guest-A")

    def pay(self, room):
        self.send(self.c, 82005, crack_index=room, is_gem=True)

    def login_again(self):
        self.clock.return_value += 1
        self.db._load()
        self.c, _ = self.login("guest-A")

    def tag(self, n):
        return dict(ire_attempt=f"{n:032x}")

    def reject_results(self, **extra):
        for pid in (82013, 82015):
            self.assert_rejected(self.c, pid, 100 if "ire_attempt" in extra else 9997, **extra)

    def test_exact_token_or_legacy(self):
        for invalid in (None, False, 123, [], {}, "", "0"*31, "1"*33, "A"*32, "g"*32,
                        "０"*32, "1"*31+" ", "a"*32+"\n", "0"*8+"-"+"0"*23):
            self.assert_rejected(self.c, 82009, 9999, **self.room, ire_attempt=invalid)
        self.send(self.c, 82009, **self.room)
        self.reject_results(ire_attempt=None)
        self.reject_results(**self.tag(1))
        self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(1))
        self.send(self.c, 82013)
        self.send(self.c, 82009, **self.room, **self.tag(1))
        self.reject_results()
        self.reject_results(ire_attempt="0"*31+"G")
        self.assert_rejected(self.c, 82009, 9997, **self.room)
        self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(2))
        self.send(self.c, 82015, **self.tag(1))

    def test_duplicate_and_reentry_do_not_reissue_revives(self):
        helpers = [f["character_sn"] for f in self.send(self.c, 80605)["friends_data"]]
        first = dict(self.room, **self.tag(1), friends=helpers[:1])
        stage = self.send(self.c, 82009, **first)
        revive = dict(use_type=305, trade_type=1)
        gems = self.send(self.c, 80221, **revive)["remain_gem"]
        deadline = self.player()["battle"]["expires"]
        self.assertEqual(self.send(self.c, 82009, **first), stage)
        self.assertEqual(self.player()["cracks"]["active"]["revives_used"], 1)
        self.login_again()
        self.assert_rejected(self.c, 82009, 100, **first)
        self.reject_results(**self.tag(1))
        self.assert_rejected(self.c, 82009, 704, **self.room, **self.tag(2), friends=[99999])
        retry = dict(self.room, **self.tag(2), friends=[])
        self.assertEqual(self.send(self.c, 82009, **retry), stage)
        self.assertEqual(self.player()["battle"]["expires"], deadline)
        self.assertEqual(self.send(self.c, 80221, **revive)["remain_gem"], gems-20)
        self.assert_rejected(self.c, 82009, 100, **first)
        self.reject_results(**self.tag(1))
        self.assertEqual(self.send(self.c, 82009, **retry), stage)
        self.assertEqual(self.send(self.c, 80221, **revive)["remain_gem"], gems-60)
        self.send(self.c, 82015, **self.tag(2))
        self.reject_results(**self.tag(2))

    def test_legacy_reentry_both_directions(self):
        stage = self.send(self.c, 82009, **self.room, **self.tag(1))
        self.login_again()
        self.assertEqual(self.send(self.c, 82009, **self.room), stage)
        self.reject_results(**self.tag(1))
        self.reject_results(**self.tag(2))
        self.send(self.c, 82013)
        second = self.send(self.c, 82009, **self.room)
        self.login_again()
        self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(1))
        self.assertEqual(self.send(self.c, 82009, **self.room, **self.tag(2)), second)
        self.reject_results()
        self.login_again()
        self.assertEqual(self.send(self.c, 82009, **self.room), second)
        self.reject_results(**self.tag(2))
        self.send(self.c, 82015)

    def test_loss_expiry_repurchase_and_stale_creates(self):
        self.send(self.c, 82009, **self.room, **self.tag(1))
        self.send(self.c, 82013, **self.tag(1))
        self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(1))
        self.send(self.c, 82009, **self.room, **self.tag(2))
        self.reject_results(**self.tag(1))
        self.clock.return_value = self.player()["battle"]["expires"]
        self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(2))
        self.send(self.c, 82009, **self.room, **self.tag(3))
        self.reject_results(**self.tag(2))
        self.send(self.c, 82015, **self.tag(3))
        self.pay(175000)
        self.db._load()
        for n in range(1,4):
            self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(n))
        self.send(self.c, 82009, **self.room, **self.tag(4))
        self.reject_results(**self.tag(3))
        self.send(self.c, 82015, **self.tag(4))

    def test_recent_create_limit_does_not_relax_active_result_checks(self):
        for n in range(1,131):
            self.send(self.c, 82009, **self.room, **self.tag(n))
            if n < 130:
                self.send(self.c, 82013, **self.tag(n))
        self.db._load()
        recent = self.player()["cracks"]["attempt_ids"]
        self.assertEqual(recent, [f"{n:032x}" for n in range(3,131)])
        self.reject_results(**self.tag(1))
        self.reject_results(**self.tag(129))
        self.send(self.c, 82013, **self.tag(130))
        self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(3))

    def test_non_solo_unchanged(self):
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.send(self.c, 82009, **self.room, **self.tag(1))
            self.assertNotIn("attempt_ids", self.player()["cracks"])
            self.assertNotIn("ire_attempt", self.player()["cracks"]["active"])
            self.send(self.c, 82013)

    def test_throne_morgan_and_mot_share_the_result_guard(self):
        from QuestsHandlers.quests_bosscrack_handler import cracks
        if not cracks.get(175508):
            self.skipTest("Generate the solo Rift tables first")
        rooms = {175502: {181012,181018}, 175412: {183532,183592,183593}, 175508: {183548,183590}}
        self.send(self.c, 82009, **self.room, **self.tag(1))
        for n, (room, actors) in enumerate(rooms.items(), 2):
            self.pay(room)
            req = dict(crack_index=room, crack_level=1)
            self.assert_rejected(self.c, 82009, 100, **req, **self.tag(1))
            start = self.send(self.c, 82009, **req, **self.tag(n))
            self.assertEqual({b["index"] for b in start["boss_data"]}, actors)
            self.assert_rejected(self.c, 82009, 100, **self.room, **self.tag(1))
            self.reject_results(**self.tag(n-1))
            self.reject_results()
            self.assert_rejected(self.c, 82015, 306, **self.tag(n), items_drop=[dict(item_index=1,item_count=1)])
            win = self.send(self.c, 82015, **self.tag(n), items_drop=[], recovery_use_count=0)
            self.assertEqual(win["crack_index"], room)
            self.assertEqual(self.player()["exp_cards"][str(room)], 1)
            self.assertEqual(self.player()["boss_marks"][str(room)], dict(wins=1,badges=3))
            self.reject_results(**self.tag(n))

    def test_lost_terminal_replies_replay_without_a_second_transaction(self):
        for pid in (82013, 82015):
            tag = self.tag(pid)
            stage = self.send(self.c, 82009, **self.room, **tag)
            fields = dict(tag, achieve_update_datas=[])
            if pid == 82015:
                fields.update(items_drop=stage["boss_data"][0]["drop_items"],
                              quest=[False]*5, recovery_use_count=0)
            original = self.send(self.c, pid, **fields)
            saved, memory = self.save.read_bytes(), deepcopy(self.db.data)
            with patch.object(self.db, "packet", side_effect=AssertionError("new transaction")), \
                 patch.object(self.server, "bmnet_handle", side_effect=AssertionError("gameplay")), \
                 patch("WorldUtilities.postfriend_handler.apply_progress", side_effect=AssertionError("progress")):
                for _ in range(3):
                    self.assertEqual(self.send(self.c, pid, **fields), original)
            self.assertEqual(self.save.read_bytes(), saved)
            self.assertEqual(self.db.data, memory)
            self.inventory(self.c)  # any different request still invalidates
            self.assert_rejected(self.c, pid, 100, **fields)
        self.assertEqual(self.player()["boss_marks"]["175000"]["wins"], 1)

    def test_retry_requires_exact_request_session_and_committed_character(self):
        for n, reason in enumerate(("changed", "inventory", "login", "file", "memory", "board", "next", "restart")):
            with self.subTest(reason=reason):
                tag = self.tag(n+1)
                self.send(self.c, 82009, **self.room, **tag)
                self.send(self.c, 82013, **tag)
                if reason == "changed":
                    self.assert_rejected(self.c, 82013, 100, **tag, extra_field=False)
                elif reason == "inventory":
                    self.inventory(self.c)
                elif reason == "login":
                    self.c, _ = self.login("guest-A")
                elif reason == "file":
                    stamp = self.save.stat().st_mtime_ns + 1000000000
                    os.utime(self.save, ns=(stamp, stamp))
                    self.db._load()
                elif reason == "memory":
                    self.player()["currency"]["gem"] += 1
                elif reason == "board":
                    result = self.c.post("/patch/",json={"pid":91542,"packet":{"profile":"guest-A","tap":0}})
                    self.assertEqual(result.status_code, 200)
                elif reason == "next":
                    self.send(self.c, 82009, **self.room, **self.tag(100))
                else:
                    self.server._rift_reply = None
                self.assert_rejected(self.c, 82013, 100, **tag)
                if reason == "next":
                    self.send(self.c, 82013, **self.tag(100))

    def test_retry_deadline_does_not_slide(self):
        with patch("time.monotonic", return_value=0) as elapsed:
            for n, delay in enumerate((59, 60, 61)):
                tag = self.tag(n+1)
                self.send(self.c, 82009, **self.room, **tag)
                original = self.send(self.c, 82013, **tag)
                elapsed.return_value += delay
                if delay < 60:
                    self.assertEqual(self.send(self.c, 82013, **tag), original)
                    self.assertEqual(self.send(self.c, 82013, **tag), original)
                    elapsed.return_value += 60-delay
                self.assert_rejected(self.c, 82013, 100, **tag)

    def test_legacy_and_unrelated_results_do_not_use_rift_recovery(self):
        self.send(self.c, 82009, **self.room)
        self.send(self.c, 82013)
        self.assert_rejected(self.c, 82013, 9997)
        self.assert_rejected(self.c, 80405, 9997, **self.tag(1))
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.send(self.c, 82009, **self.room, **self.tag(2))
            self.send(self.c, 82013, **self.tag(2))
            self.assert_rejected(self.c, 82013, 9997, **self.tag(2))

    def test_two_simultaneous_encrypted_results_share_one_commit(self):
        fields = self.tag(7)
        self.send(self.c, 82009, **self.room, **fields)
        outer = json.dumps(dict(pid=82015, packet=json.dumps(fields))).encode()
        clients = [self.server.app.test_client() for _ in range(2)]
        for client in clients:
            client.set_cookie("IREUD", "guest-A")

        def submit(client):
            return client.post("/patch/", data={"payload":aes_encode_urlsafe(outer)}).data

        with patch.object(self.server, "bmnet_handle", wraps=self.server.bmnet_handle) as handle:
            with ThreadPoolExecutor(max_workers=2) as pool:
                first, second = pool.map(submit, clients)
            self.assertEqual(first, second)
            self.assertEqual(handle.call_count, 1)
        self.assertEqual(self.player()["boss_marks"]["175000"]["wins"], 1)
        self.inventory(self.c)
        self.assert_rejected(self.c, 82015, 100, **fields)

    def test_reinstalled_device_cannot_replay_the_same_characters_result(self):
        tag = self.tag(6)
        self.send(self.c, 82009, **self.room, **tag)
        self.send(self.c, 82015, **tag)
        other = self.server.app.test_client()
        other.set_cookie("IREUD", "reinstalled")
        self.assert_rejected(other, 82015, 100, **tag)
        self.assert_rejected(self.c, 82015, 100, **tag)

    def test_failed_save_never_publishes_a_reply(self):
        tag = self.tag(9)
        self.send(self.c, 82009, **self.room, **tag)
        with patch("player_db._AtomicFile.write", side_effect=OSError("simulated write failure")), \
                self.assertLogs(self.server.app.logger, level="ERROR"):
            self.assert_rejected(self.c, 82015, 9998, **tag)
        self.assertIsNone(self.server._rift_reply)
        first = self.send(self.c, 82015, **tag)
        self.assertEqual(self.send(self.c, 82015, **tag), first)
        self.assertEqual(self.player()["boss_marks"]["175000"]["wins"], 1)
