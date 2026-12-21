"""Encrypted Flask/BMNet integration tests using disposable, local save files.

Run from the repository root with python -B -m unittest discover -s tests.
No running server, Android device or external services are needed.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from replay import check, packet_types
from crypto_utils import aes_decode_urlsafe, aes_encode_urlsafe


class EncryptedBMNet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.names, cls.schemas = packet_types()
        with tempfile.TemporaryDirectory() as scratch, patch.dict(
            os.environ, IRE_DB_PATH=str(Path(scratch, "initial.json"))
        ):
            import ire_server
        cls.server = ire_server
        cls.db = ire_server.playerdb

    def setUp(self):
        # Keep the historical two-save regression fixtures independent of the
        # shipped solo defaults. Solo-specific cases opt back in after setup.
        profile = patch.dict(os.environ, IRE_SOLO="0")
        profile.start()
        self.addCleanup(profile.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.save = Path(temp.name, "players.json")
        # All handlers import the same database instance. Keep its identity
        # while giving each test a new data store, lock and file path.
        isolated = type(self.db)(str(self.save))
        state = patch.dict(vars(self.db), vars(isolated), clear=True)
        state.start()
        self.addCleanup(state.stop)
        self.assertEqual(Path(self.db.path), self.save)

    def send(self, client, pid, error=0, **fields):
        packet = json.dumps({"pid": pid, "packet": json.dumps(fields)}).encode()
        response = client.post("/patch/", data={"payload": aes_encode_urlsafe(packet)})
        self.assertEqual(response.status_code, 200, pid)
        outer = json.loads(aes_decode_urlsafe(response.get_data(as_text=True)))
        self.assertEqual(outer["pid"], pid + 1)
        payload = json.loads(outer["packet"])
        self.assertEqual(payload["error_code"], error, self.names.get(pid, pid))
        if not error:
            name = self.names[pid + 1]
            self.assertIn(name, self.schemas)
            errors = set()
            check(payload, name, self.schemas, errors, name)
            self.assertFalse(errors, sorted(errors))
        return payload

    def login(self, device, version="2.5.1"):
        client = self.server.app.test_client()
        status = self.send(client, 10001, device_uid=device, version_string=version, os_type_I0_A1=1)
        self.assertEqual(status["udid"], device)
        self.assertEqual(status["file_url"], self.server.PATCH_URL)
        login = self.send(client, 80001, android_uid=device, device_type=2)
        self.assertEqual(status["character_sn"], login["character_sn"])
        return client, login

    def create(self, device="guest-A", name="Raven", version="2.5.1"):
        client, login = self.login(device, version)
        self.assertEqual(login["character_sn"], 0)
        created = self.send(client, 80101, character_name=name, weapon_item_type=3, device_type=2)
        self.assertEqual(created["quest_index"], 20000)
        self.assertEqual(created["character_data"]["character_name"], name)
        self.assertGreater(created["character_data"]["character_sn"], 0)
        return client

    def profile(self, client):
        return self.send(client, 80103, device_type=2)["character_data"]

    def inventory(self, client):
        return {slot["inven_sn"]: slot for slot in self.send(client, 80203)["inven_data"]}

    def assert_rejected(self, client, pid, error, **fields):
        before = deepcopy(self.db.data)
        data = self.save.read_bytes()
        self.send(client, pid, error=error, **fields)
        self.assertEqual(self.db.data, before)
        self.assertEqual(self.save.read_bytes(), data)


class Gameplay(EncryptedBMNet):
    def test_reserved_status_probes_do_not_enter_write_transaction(self):
        client = self.create()
        saved, memory = self.save.read_bytes(), deepcopy(self.db.data)
        with patch.object(self.db, "packet", side_effect=AssertionError("write transaction")):
            for pid in (82900, 82902):
                response = client.post("/patch/", json={"pid":pid,"packet":{}})
                self.assertEqual(response.status_code, 200)
                outer = json.loads(aes_decode_urlsafe(response.get_data(as_text=True)))
                self.assertEqual(outer["pid"], pid+1)
                self.assertEqual(json.loads(outer["packet"])["error_code"], 0)
        self.assertEqual(self.save.read_bytes(), saved)
        self.assertEqual(self.db.data, memory)

    def test_two_simultaneous_players_and_session_isolation(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.create, "guest-A", "Raven", "2.5.0")
            second = pool.submit(self.create, "guest-B", "Wren", "2.5.1")
            a, b = first.result(), second.result()
        ra, rb = self.profile(a), self.profile(b)
        self.assertNotEqual(ra["character_sn"], rb["character_sn"])
        self.assertEqual((ra["character_name"], rb["character_name"]), ("Raven", "Wren"))
        sn = next(iter(self.inventory(a)))
        self.send(a, 80257, inven_sn=sn, islock=True)
        self.assertTrue(self.inventory(a)[sn]["is_lock"])
        self.assertFalse(self.inventory(b)[sn]["is_lock"])
        other = self.server.app.test_client()
        self.assert_rejected(other, 80103, 100)
        self.assert_rejected(a, 99991, 9999)
        self.assertEqual(other.post("/patch/", data={"payload": "?"}).status_code, 400)

    def test_daily_login_and_persistent_campaign(self):
        now = 1_700_000_000
        with patch("player_db._now", return_value=now):
            c = self.create()
            sn = next(iter(self.inventory(c)))
            self.send(c, 80257, inven_sn=sn, islock=True)
            self.assertEqual(self.send(c, 80409)["quest_info"], [])
            self.assert_rejected(c, 80407, 403, quest_index=20002, quest_level=1)
            self.assert_rejected(c, 80407, 403, quest_index=20001, quest_level=2)
            self.assert_rejected(c, 80407, 401, quest_index=29000, quest_level=1)
            for index in (20000, 20001):
                stage = self.send(c, 80407, quest_index=index, quest_level=1)
                self.assertTrue(stage["monster_data"])
                self.assertTrue(all(m["uid"] and m["index"] > 0 for m in stage["monster_data"]))
                result = self.send(c, 80403, quest=[True, True, True, False, False])
                self.assertEqual(result["quest_index"], index)
                self.assertTrue(result["is_new_clear"])
                self.assert_rejected(c, 80403, 9997)
            before = self.profile(c)
            self.assertGreater(before["character_exp"], 0)
            self.assertGreater(before["character_gold"], 0)
            self.db.data = {"players": {}}
            self.db._load()
            resumed, login = self.login("guest-A")
            self.assertFalse(login["is_today_first_login"])
            self.assertEqual(login["attend_count"], 1)
            self.assertEqual(self.profile(resumed), before)
            self.assertTrue(self.inventory(resumed)[sn]["is_lock"])
            levels = {(q["quest_index"], r["quest_level"]): r["clear_Rank"]
                      for q in self.send(resumed, 80409)["quest_info"] for r in q["clear_rank_info"]}
            self.assertEqual(levels, {(20000, 1): 2, (20001, 1): 2})
            self.send(resumed, 80407, quest_index=20002, quest_level=1)
            self.send(resumed, 80405)
            self.assert_rejected(resumed, 80403, 9997)
        with patch("player_db._now", return_value=now + 86400):
            for first in (True, False):
                _, login = self.login("guest-A")
                self.assertEqual(login["is_today_first_login"], first)
                self.assertEqual(login["attend_count"], 2)

    def test_storage_failure_rolls_back_inventory(self):
        c = self.create()
        sn = next(iter(self.inventory(c)))
        with patch("player_db._AtomicFile.write", side_effect=OSError("simulated write failure")), \
                self.assertLogs(self.server.app.logger, level="ERROR"):
            self.assert_rejected(c, 80257, 9998, inven_sn=sn, islock=True)
        self.assertFalse(self.inventory(c)[sn]["is_lock"])

    def test_stack_sale_rollback_and_exp_consumable(self):
        c = self.create()
        slot = self.db.add_item("guest-A", 96550, 3)
        sn = slot["inven_sn"]
        item = dict(inven_sn=sn, item_index=96550, item_type=313, item_count=1)
        for invalid in (dict(item, inven_sn=999999), dict(item, item_index=96551),
                        dict(item, item_count=3)):
            with self.subTest(invalid=invalid):
                self.assert_rejected(c, 80213, 306, items=[item, invalid])
        self.send(c, 80257, inven_sn=sn, islock=True)
        self.assert_rejected(c, 80213, 306, items=[item])
        self.assert_rejected(c, 80255, 306, use_item=[item])
        self.send(c, 80257, inven_sn=sn, islock=False)
        old_xp = self.profile(c)["character_exp"]
        exp = self.send(c, 80255, use_item=[item])
        self.assertEqual(exp["remain_exp"], old_xp + 350)
        self.assertEqual(self.inventory(c)[sn]["item_count"], 2)
        self.send(c, 80213, items=[dict(item, item_count=2)])
        self.assertNotIn(sn, self.inventory(c))

    def test_equipping_second_weapon_replaces_first(self):
        c = self.create()
        weapons = [v for v in self.inventory(c).values() if v["item_state"] and v["item_type"] < 7]
        self.assertEqual(len(weapons), 1)
        first = weapons[0]
        extra = self.db.add_item("guest-A", first["item_index"])
        self.send(c, 80205, inven_sn=extra["inven_sn"], item_index=extra["item_index"])
        inventory = self.inventory(c)
        self.assertFalse(inventory[first["inven_sn"]]["item_state"])
        self.assertTrue(inventory[extra["inven_sn"]]["item_state"])

    def test_friends_are_mutual_and_use_public_ids(self):
        a, b = self.create(), self.create("guest-B", "Wren")
        one, two = self.profile(a)["character_sn"], self.profile(b)["character_sn"]
        suggested = self.send(a, 80601)["recommend_data"]
        self.assertEqual([row["character_sn"] for row in suggested], [two])
        self.assertNotIn("guest-B", json.dumps(suggested))
        self.assert_rejected(b, 80609, 706, request_sn=one, is_accept=True)
        self.send(a, 80607, character_sn_res=two)
        requests = self.send(b, 80603)["request_data"]
        self.assertEqual([row["request_sn"] for row in requests], [one])
        self.send(b, 80609, request_sn=one, is_accept=True)
        self.assertEqual(self.send(a, 80605)["friends_data"][0]["character_sn"], two)
        self.assertEqual(self.send(b, 80605)["friends_data"][0]["character_sn"], one)
        self.send(a, 80611, character_sn_friend=two)
        self.assertFalse(self.send(b, 80605)["friends_data"])

    def test_achievement_and_mail_are_paid_once(self):
        c = self.create()
        data = dict(index=120000, grade=1, count=4)
        self.assert_rejected(c, 80905, 801, achieve_data=data)
        self.send(c, 80903, update_datas=[data])
        gems = self.profile(c)["character_gem"]
        award = self.send(c, 80905, achieve_data=data)
        self.assertEqual(award["remain_gem"], gems + 30)
        self.assert_rejected(c, 80905, 801, achieve_data=data)
        sn = self.send(c, 80701)["post_list"][0]["post_sn"]
        self.send(c, 80703, post_sn=sn)
        after = self.profile(c), self.inventory(c)
        retry = self.send(c, 80703, post_sn=sn)
        self.assertFalse(retry["item_list"])
        self.assertEqual((self.profile(c), self.inventory(c)), after)

    def test_expedition_cost_and_collection_cooldown(self):
        c = self.create()
        world = self.send(c, 82501)
        self.assertEqual(len(world["expedition"]), 5)
        self.assertEqual(len(world["boss"]), 5)
        self.db.set_currency("guest-A", gold=0)  # first login now awards attendance gold
        self.assert_rejected(c, 82209, 303, expedition_index=185010, pay_type=0)
        mine = self.send(c, 82205, index=185010)
        self.assertEqual(mine["get_gold"], 4000)
        self.assert_rejected(c, 82205, 1007, index=185010)
        gems = self.profile(c)["character_gem"]
        upgrade = self.send(c, 82209, expedition_index=185010, pay_type=1)
        self.assertEqual(upgrade["remain_gem"], gems - 1)
        self.assertEqual(upgrade["task"]["expedition_level"], 2)

    def test_dungeon_win_and_fail(self):
        c = self.create()
        self.assertTrue(self.send(c, 82810)["dungeon_list"])
        args = dict(dungeon_index=215001, dungeon_lev=1, buy_type=0)
        created = self.send(c, 82812, **args)
        self.assertTrue(created["dungeonData"])
        self.assert_rejected(c, 82814, 9997, dungeon_index=215001, dungeon_level=2)
        self.send(c, 82814, dungeon_index=215001, dungeon_level=1)
        self.assert_rejected(c, 82814, 9997, dungeon_index=215001, dungeon_level=1)
        self.send(c, 82812, **args)
        self.send(c, 82816)
        self.assert_rejected(c, 82814, 9997, dungeon_index=215001, dungeon_level=1)

    def test_world_boss_grade_advances_after_three_clears(self):
        c = self.create()
        self.assert_rejected(c, 82704, 403, boss_index=176000, boss_grade=2)
        for i in range(3):
            start = self.send(c, 82704, boss_index=176000, boss_grade=1)
            self.assertTrue(start["boss_data"])
            result = self.send(c, 82710)
            self.assertEqual(result["is_new_clear"], i == 0)
            self.assert_rejected(c, 82710, 9997)
        self.assertEqual(self.send(c, 82700, boss_index=176000)["boss_grade"], 2)
        self.send(c, 82704, boss_index=176000, boss_grade=2)
        self.send(c, 82708)
        self.assert_rejected(c, 82710, 9997)

    def test_despair_prerequisites_and_progress(self):
        c = self.create()
        self.assertEqual(self.send(c, 83101)["floor_status"], 0)
        self.assert_rejected(c, 83103, 1018, despair_index=270002, despair_lev=1)
        stage = self.send(c, 83103, despair_index=270001, despair_lev=1)
        self.assertTrue(stage["monster_data"])
        self.assert_rejected(c, 83105, 1018, despair_index=270002, despair_level=1)
        self.send(c, 83105, despair_index=270001, despair_level=1)
        self.assert_rejected(c, 83105, 9997, despair_index=270001, despair_level=1)
        self.assertEqual(self.send(c, 83101)["floor_status"], 1)
        self.assertEqual(self.send(c, 83109, league_type=1)["rank_list"][0]["last_floor"], 1)

    def test_blood_memory_local_leaderboard(self):
        a, b = self.create(), self.create("guest-B", "Wren")
        start = self.send(a, 82101)
        self.assertTrue(start["boss_data"])
        index = start["bm_index"]
        self.assert_rejected(a, 82107, 9999, play_time_sec=0)
        self.send(a, 82107, play_time_sec=50.5)
        self.assert_rejected(a, 82107, 9997, play_time_sec=50.5)
        self.send(b, 82101, bm_index=index)
        self.send(b, 82107, play_time_sec=43.5)
        ranks = self.send(a, 82109, bm_index=index)["ranks"]
        self.assertEqual([r["character_name"] for r in ranks], ["Wren", "Raven"])
        self.assertEqual(self.send(a, 82111, bm_index=index)["myrank"]["rank_no"], 2)

    def test_salvation_uses_another_local_character(self):
        a, b = self.create(), self.create("guest-B", "Wren")
        target = self.profile(b)["character_sn"]
        opponents = self.send(a, 80551)["salvation_data"]
        self.assertEqual([row["character_sn"] for row in opponents], [target])
        self.send(a, 80555, target_character_sn=target, use_bone=0)
        self.assertEqual(self.send(a, 80559)["character_name"], "Wren")
        self.assert_rejected(a, 80559, 9997)
        ranks = self.send(b, 80553, league_type=1)["rank_list"]
        self.assertEqual([r["win_count"] for r in ranks], [1, 0])


if __name__ == "__main__":
    unittest.main()
