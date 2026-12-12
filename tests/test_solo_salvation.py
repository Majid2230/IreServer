"""Solo Salvation attempts over the encrypted Android 251 route."""
from copy import deepcopy
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class SoloSalvation(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        mode = patch.dict(os.environ, IRE_SOLO="1")
        mode.start()
        self.addCleanup(mode.stop)
        clock = patch("time.time", return_value=86400 * 20500 + 36000)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.client = self.create()
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"] = {"20025:1": True}

    @staticmethod
    def request(sn, index=29707):
        return dict(quest_index=index, quest_level=1, target_character_sn=sn, use_bone=5)

    def test_one_save_can_complete_the_daily_victories_and_reopen_after_midnight(self):
        from QuestsHandlers import encounters
        c = self.client
        self.db.set_currency("guest-A", bone=25)
        first = self.send(c, 80551)
        self.assertEqual(first["my_rank"]["rank"], 1)
        shown = first["salvation_data"]
        self.assertEqual(len(shown), 3)
        self.assertEqual(len({x["character_sn"] for x in shown}), 3)
        self.assertFalse(any(x["isplay"] for x in shown))
        self.assertEqual([x["character_sn"] for x in shown],
                         [x["character_sn"] for x in encounters.npc_cards(1, count=5)][:3])
        seen = set()
        for n, result_pid in enumerate((80561, 80559, 80559, 80559, 80561), 1):
            target = next(x for x in shown if not x["isplay"])
            sn = target["character_sn"]
            self.assertNotIn(sn, seen)
            seen.add(sn)
            req = self.request(sn)
            stage = self.send(c, 80555, **req)
            self.assertEqual(stage["remain_bone"], 25 - 5*n)
            actor = stage["corrupt_data"]
            self.assertEqual(actor["uid"], "d60f9eae-bde5-4b45-a20d-4afbdf961305")
            self.assertEqual(actor["spawner_type"], 3)
            card = actor["comrade_data"]
            self.assertEqual(card["character_sn"], sn)
            self.assertTrue(encounters.equipped(card))
            self.assertIn(target["head_item_index"], [i["item_index"] for i in card["wear_item"]])
            self.db._load()
            self.assertEqual(self.send(c, 80555, **req), stage)
            result = self.send(c, result_pid)
            self.assertEqual(result["character_name"], target["character_name"])
            self.assertEqual(result["item_index"], target["head_item_index"])
            self.assertEqual(result["get_fame"], int(result_pid == 80559))
            self.assert_rejected(c, result_pid, 9997)
            self.assert_rejected(c, 80555, 653, **req)
            shown = result["salvation_data"]
        self.assertTrue(all(x["isplay"] for x in shown))
        self.assertEqual(self.db.list_players(), ["guest-A"])
        rank, = self.send(c, 80553, league_type=1)["rank_list"]
        self.assertEqual((rank["win_count"], rank["lose_count"], rank["total_point"]), (3, 2, 3))
        gold = self.profile(c)["character_gold"]
        claim = dict(achieve_data=dict(index=120002, grade=1, count=3))
        self.assertEqual(self.send(c, 80905, **claim)["remain_gold"], gold + 5000)
        self.assert_rejected(c, 80905, 801, **claim)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 80551)["salvation_data"], shown)
        self.clock.return_value += 86400
        reset = self.send(c, 80551)
        self.assertEqual(reset["salvation_data"], first["salvation_data"])
        self.assertEqual(reset["my_rank"]["total_point"], 3)
        self.clock.return_value += reset["remain_season_end_sec"]
        self.assertEqual(self.send(c, 80551)["my_rank"]["total_point"], 0)

    def test_no_other_profile_in_ranks_or_battle_and_no_invalid_target_spending(self):
        from QuestsHandlers import encounters
        c = self.client
        other = self.create("guest-B", "Willow")
        theirs = self.profile(other)["character_sn"]
        before = deepcopy(self.db.get_player("guest-B"))
        rank, = self.send(c, 80553, league_type=1)["rank_list"]
        self.assertEqual(rank["character_sn"], self.profile(c)["character_sn"])
        offered = [x["character_sn"] for x in self.send(c, 80551)["salvation_data"]]
        self.assertNotIn(theirs, offered)
        hidden = next(x["character_sn"] for x in encounters.npc_cards(1, count=5)
                      if x["character_sn"] not in offered)
        for sn in (theirs, rank["character_sn"], hidden, 0, 999999):
            self.assert_rejected(c, 80555, 601, **self.request(sn))
        req = self.request(offered[0])
        self.assert_rejected(c, 80555, 9999, **dict(req, use_bone=0))
        self.assert_rejected(c, 80555, 401, **dict(req, quest_index=20000))
        self.db.set_currency("guest-A", bone=4)
        self.assert_rejected(c, 80555, 317, **req)
        self.db.set_currency("guest-A", bone=5)
        self.send(c, 80555, **req)
        self.clock.return_value += 301
        # SalvationMgr.CheckTime does not count down. Starting another
        # mode explicitly abandons the pending opponent.
        self.send(c, 80407, quest_index=20001, quest_level=1)
        self.assert_rejected(c, 80559, 9997)
        self.send(c, 80403, quest=[True] * 5)
        self.assertFalse(any(x["isplay"] for x in self.send(c, 80551)["salvation_data"]))
        self.assertEqual(self.db.get_player("guest-B"), before)

    def test_reopen_hunt_after_spending_last_five_shards(self):
        c = self.client
        self.db.set_currency("guest-A", bone=5)
        options = self.send(c, 80551)["salvation_data"]
        paid, other = (row["character_sn"] for row in options[:2])
        self.assertEqual(self.send(c, 80555, **self.request(paid, 29700))["remain_bone"], 0)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assert_rejected(c, 80555, 317, **self.request(other, 29701))
        self.assertEqual(self.send(c, 80555, **self.request(paid, 29709))["remain_bone"], 0)
        self.assertEqual(self.send(c, 80559)["get_fame"], 1)
        self.assertEqual(self.profile(c)["character_bone"], 0)

    def test_reopen_random_hunt_room_keeps_charge_and_refreshes_currency_and_buffs(self):
        from QuestsHandlers.quests_handler import spawner_index
        c = self.client
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20039:1"] = True
            self.db.set_currency("guest-A", bone=20)
        blessing = self.send(c, 82205, index=185000)["get_buff"]
        target = self.send(c, 80551)["salvation_data"][0]["character_sn"]
        first = self.send(c, 80555, **self.request(target, 29700))
        self.assertEqual((first["remain_bone"], first["character_buff"]), (15, [blessing]))
        expiry = self.db.get_player("guest-A")["battle"]["expires"]
        self.clock.return_value += 601
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 82205, index=185020)["remain_bone"], 36)
        self.assert_rejected(c, 80555, 9999, **dict(self.request(target), use_bone=1))
        for index in range(29700, 29710):
            retry = self.send(c, 80555, **self.request(target, index))
            self.assertEqual((retry["remain_bone"], retry["character_buff"]), (36, []))
            actor = retry["corrupt_data"]
            self.assertEqual(actor["comrade_data"], first["corrupt_data"]["comrade_data"])
            point = spawner_index.find_spawners_for_quest(index, ("Corrupt",))[0]
            self.assertEqual(actor["uid"], point["guid"])
            battle = self.db.get_player("guest-A")["battle"]
            self.assertEqual((battle["quest_index"], battle["expires"]), (index, expiry))
        self.db._load()
        self.assertEqual(self.send(c, 80559)["get_fame"], 1)
        self.assert_rejected(c, 80559, 9997)
        self.assertEqual(self.profile(c)["character_bone"], 36)

    def test_midnight_pending_opponent_daily_progress_and_season_expiration(self):
        c = self.client
        self.db.set_currency("guest-A", bone=50)
        initial = self.send(c, 80551)
        for _ in range(3):
            target = self.send(c, 80551)["salvation_data"][0]
            self.send(c, 80555, **self.request(target["character_sn"]))
            self.send(c, 80559)
        claim = dict(achieve_data=dict(index=120002, grade=1, count=3))
        self.send(c, 80905, **claim)
        # Opponent four would be outside the three visible slots on a
        # daily roster refresh. The paid match stays available.
        fourth = self.send(c, 80551)["salvation_data"][0]
        self.assertNotIn(fourth, initial["salvation_data"])
        self.send(c, 80555, **self.request(fourth["character_sn"]))
        self.clock.return_value += 86400
        self.db._load()
        c, _ = self.login("guest-A")
        refreshed = self.send(c, 80551)
        self.assertIn(fourth, refreshed["salvation_data"])
        self.assertFalse(any(t["isplay"] for t in refreshed["salvation_data"]))
        self.assertEqual(self.send(c, 80559)["remain_fame"], 4)
        self.assert_rejected(c, 80905, 801, **claim)
        for _ in range(2):
            target = self.send(c, 80551)["salvation_data"][0]
            self.send(c, 80555, **self.request(target["character_sn"]))
            self.send(c, 80559)
        self.send(c, 80905, **claim)
        self.assert_rejected(c, 80905, 801, **claim)
        target = self.send(c, 80551)["salvation_data"][0]
        self.send(c, 80555, **self.request(target["character_sn"]))
        self.clock.return_value += refreshed["remain_season_end_sec"]
        self.db._load()
        self.assert_rejected(c, 80559, 9997)
        self.assertEqual(self.send(c, 80551)["my_rank"]["total_point"], 0)
        self.assert_rejected(c, 80905, 801, **claim)

    def test_change_opponent_abandons_previous_entry_and_pays_once(self):
        c = self.client
        self.db.set_currency("guest-A", bone=10)
        first, second, _ = self.send(c, 80551)["salvation_data"]
        self.send(c, 80555, **self.request(first["character_sn"]))
        new = self.send(c, 80555, **self.request(second["character_sn"]))
        self.assertEqual(new["remain_bone"], 0)
        self.assert_rejected(c, 80555, 317, **self.request(first["character_sn"]))
        self.db._load()
        c, _ = self.login("guest-A")
        retry = self.send(c, 80555, **self.request(second["character_sn"], 29709))
        self.assertEqual(retry["remain_bone"], 0)
        lost = self.send(c, 80561)
        self.assertEqual(lost["character_name"], second["character_name"])
        self.assertEqual(self.send(c, 80551)["my_rank"]["lose_count"], 1)
        self.assert_rejected(c, 80559, 9997)

    def test_blood_and_despair_hide_legacy_scores_without_erasing_them(self):
        c = self.client
        other = self.create("guest-B", "Willow")
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.send(other, 83103, despair_index=270001, despair_lev=1)
            self.send(other, 83105, despair_index=270001, despair_level=1)
            self.assertEqual(self.send(c, 83101)["my_rank"], 2)
            index = self.send(other, 82101)["bm_index"]
            self.send(other, 82107, play_time_sec=12.5)
            start = self.send(c, 82101, bm_index=index)
            self.assertEqual(start["ranks"][0]["character_name"], "Willow")
        self.db._load()
        before = deepcopy(self.db.get_player("guest-B"))
        self.assertEqual(self.send(c, 82101, bm_index=index)["ranks"], [])
        self.assertEqual(self.send(c, 82107, play_time_sec=15.5)["rank"], 1)
        for pid in (82109, 82111):
            board = self.send(c, pid, bm_index=index)
            self.assertEqual(board["myrank"]["rank_no"], 1)
            self.assertEqual(board["ranks"], [board["myrank"]])
        self.assertEqual(self.send(c, 83101)["my_rank"], 1)
        row, = self.send(c, 83109, league_type=1)["rank_list"]
        self.assertEqual(row["character_name"], "Raven")
        self.assertEqual(self.send(c, 83109, league_type=2)["rank_list"], [])
        self.db._load()
        self.assertEqual(self.db.get_player("guest-B"), before)
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.assertEqual(self.send(c, 82109, bm_index=index)["myrank"]["rank_no"], 2)
            self.assertEqual(self.send(c, 83101)["my_rank"], 2)
