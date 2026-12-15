"""Offline recovery checks using encrypted, disposable local test characters."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from scripts import rehearse_recovery as recovery, save_check
from test_server import EncryptedBMNet


class Recovery(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.uid = "private-test-device"
        self.client = self.create(self.uid, "iretest")

    def progress(self):
        self.send(self.client, 80407, quest_index=20000, quest_level=1)
        self.send(self.client, 80403, quest=[True, True, True])
        self.send(self.client, 80701)
        sn = next(iter(self.inventory(self.client)))
        self.send(self.client, 80257, inven_sn=sn, islock=True)

    def test_cold_logins_and_original_unchanged(self):
        self.progress()
        original = self.save.read_bytes()
        result = subprocess.run(
            [sys.executable, "-B", "scripts/rehearse_recovery.py", str(self.save)],
            cwd=save_check.ROOT, check=True, capture_output=True, text=True,
            env=dict(os.environ, IRE_TRACE="1", IRE_DB_PATH=str(self.save)))
        self.assertEqual(self.save.read_bytes(), original)
        self.assertEqual(result.stderr, "")
        for private in (self.uid, "iretest", "Welcome Gift", "character_sn", "gem", str(self.save)):
            self.assertNotIn(private, result.stdout)
        report = json.loads(result.stdout.removeprefix("Offline recovery passed "))
        self.assertEqual(report["clears"], 1)
        self.assertEqual(report["locked"], 1)
        self.assertGreater(report["equipped"], 0)
        self.assertEqual(report["unclaimed_posts"], 2)
        self.assertEqual(report["encrypted_logins"], 3)
        self.assertTrue(report["lock_round_trip"])
        self.assertIsNone(report["rollback_storage"])

    def test_legacy_item_displays_minimum_sockets_without_changing_storage(self):
        item = self.db.add_item(self.uid, 30030)
        slot = next(s for s in self.db.get_player(self.uid)["inventory"]
                    if s["inven_sn"] == item["inven_sn"])
        occupied = {"socket_arr": 1, "socket_index": 123, "isfree": False}
        slot["items_socket"] = [occupied]
        self.db._save()
        original = self.save.read_bytes()
        wire = self.inventory(self.client)[item["inven_sn"]]
        self.assertEqual(wire["items_socket"], [occupied] + [
            {"socket_arr": pos, "socket_index": 0, "isfree": True} for pos in (2, 3, 4)])
        self.assertTrue(recovery.rehearse(original)["lock_round_trip"])
        self.assertEqual(self.save.read_bytes(), original)

    def test_pinned_storage_rollback(self):
        if not (save_check.ROOT / ".git").exists():
            self.skipTest("Repository export without Git history")
        self.progress()
        original = self.save.read_bytes()
        try:
            result = recovery.rehearse(original, rollback=True)
        except ValueError as error:
            if str(error) == "The pinned local Git revision is unavailable":
                self.skipTest(str(error))
            raise
        self.assertEqual(self.save.read_bytes(), original)
        self.assertEqual(result["rollback_storage"], "2fa5b20")
        self.assertTrue(result["lock_round_trip"])

    def test_reject_unverified_loader(self):
        temporary = Path(self.save.parent, "historical")
        with patch("subprocess.check_output", return_value=b"unverified loader"):
            with self.assertRaisesRegex(ValueError, "checksum"):
                recovery._previous_loader(temporary)
        self.assertFalse((temporary / "player_db.py").exists())

    def test_detect_equal_count_damage(self):
        self.progress()
        original = json.loads(self.save.read_bytes())
        for field, change in (
            ("currency", lambda p: p["currency"].update(gem=-1)),
            ("equipment", lambda p: p["inventory"][0].update(item_state=0)),
            ("lock", lambda p: p["inventory"][0].update(is_lock=False)),
            ("serial", lambda p: p["inventory"][0].update(inven_sn=998877)),
            ("item", lambda p: p["inventory"][0].update(item_index=99)),
            ("stack", lambda p: p["inventory"][0].update(item_count=100)),
            ("sockets", lambda p: p["inventory"][0].update(items_socket=[{}])),
            ("clears", lambda p: p["quests"].update(cleared_map={"20001:1": True})),
            ("rank", lambda p: p["quests"]["best_rank"]["20000"].update({"1": 3})),
            ("claim", lambda p: p["posts"][0].update(is_attach_received=True)),
            ("reward", lambda p: p["posts"][0]["items"][0].update(item_count=9)),
            ("capacity", lambda p: p.update(inven_index=999)),
        ):
            with self.subTest(field=field):
                damaged = deepcopy(original)
                change(damaged["players"][self.uid])
                with self.assertRaisesRegex(ValueError, "Recovery changed"):
                    save_check.check_fidelity(original, damaged)

    def test_keep_guild_progress_and_interrupted_encounter(self):
        original = json.loads(self.save.read_bytes())
        original["guilds"] = {"1": {"raid": {"damage": 4567, "players": {"1": {"plays": 1}}}}}
        original["players"][self.uid].update(
            guild_sn=1, guild_supply_at=1000, collections={"123": True}, battle={"mode": "dungeon", "expires": 456},
            dungeon_state={"session": {"start": {}, "buy_type": 1}})
        save_check.check_fidelity(original, deepcopy(original))
        for field in ("guild_sn", "guild_supply_at", "collections", "battle", "dungeon_state", "raid"):
            with self.subTest(field=field):
                damaged = deepcopy(original)
                if field == "raid":
                    damaged["guilds"]["1"]["raid"]["players"]["1"]["plays"] = 0
                else:
                    damaged["players"][self.uid].pop(field)
                with self.assertRaisesRegex(ValueError, "Recovery changed"):
                    save_check.check_fidelity(original, damaged)

    def test_only_single_disposable_player_allowed(self):
        original = json.loads(self.save.read_bytes())
        with patch.object(save_check, "_run_isolated") as child:
            data = deepcopy(original)
            data["players"][self.uid]["character_name"] = "Other"
            with self.assertRaisesRegex(ValueError, "disposable"):
                recovery.rehearse(json.dumps(data).encode())
            data = deepcopy(original)
            data["players"]["guest-B"] = {}
            with self.assertRaisesRegex(ValueError, "disposable"):
                recovery.rehearse(json.dumps(data).encode())
            child.assert_not_called()

    def test_redact_worker_errors(self):
        original = self.save.read_bytes()
        failure = subprocess.CalledProcessError(1, ["unavailable"], stderr=self.uid)
        with patch("subprocess.run", side_effect=failure):
            with self.assertRaisesRegex(ValueError, "failed to reload") as caught:
                save_check.rehearse(original)
        self.assertNotIn(self.uid, str(caught.exception))
        self.assertEqual(self.save.read_bytes(), original)
