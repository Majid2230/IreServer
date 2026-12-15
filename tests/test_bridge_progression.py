"""Encrypted requests against disposable solo saves and the baked Bridge tables."""
import os
from unittest.mock import patch

from expansion import bridge_rewards
from expansion.bridge_slot import request_board
from test_server import EncryptedBMNet


WEEK = 7 * 86400
MONDAY = (3000 * 7 - 3) * 86400


class BridgeProgression(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        from QuestsHandlers.quests_handler import quests
        from player_db import _level_starts
        if not quests.get_exact(270050, 8):
            self.skipTest("Requires the Edition 46 Bridge catalogs")
        self.starts = _level_starts()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=MONDAY))
        self.c = self.create()
        with self.db.packet():
            self.hero["quests"]["cleared_map"]["20032:1"] = True
            self.hero["character_exp"] = self.starts[119]

    @property
    def hero(self):
        return self.db.get_player("guest-A")

    @property
    def state(self):
        return self.hero["despair"]

    def setup_floor(self, league, cleared):
        with self.db.packet():
            self.hero["despair"] = dict(league=league, floor=cleared, tries=0,
                                        resets=0, points=0, day=self.clock.return_value // 86400)
            if league >= 6:
                self.hero["beyond_unlocked"] = True
                self.state["bridge_cleared"] = league-1

    def level(self, value):
        with self.db.packet():
            self.hero["character_exp"] = self.starts[value-1]

    def board(self, league, cleared):
        board = self.send(self.c, 83101)
        self.assertEqual((board["league_type"], board["floor_status"]), (league, cleared))
        return board

    def start(self, league, number, route=0):
        return self.send(self.c, 83103, despair_index=270000+number, despair_lev=100*route+league)

    def win(self, league, number, rank=1):
        return self.send(self.c, 83105, despair_index=270000+number, despair_level=league,
                         clear_rank=rank)

    def read_slot(self):
        return request_board(self.hero, {"character": self.hero["character_sn"]},
                             self.clock.return_value).split("|")

    def test_all_new_floors_and_packages_share_a_single_fragment_budget(self):
        self.setup_floor(5, 49)
        self.start(5, 50)
        self.win(5, 50)
        self.assertTrue(self.hero["beyond_unlocked"])
        received = {}
        for league in (6, 7, 8):
            self.board(league, 0)
            for floor in range(1, 51):
                route = 1 + floor % 2
                stage = self.start(league, floor, route)
                if floor == 9:
                    self.db._load()
                    self.c, _ = self.login("guest-A")
                    self.assertEqual(stage, self.start(league, floor, route))
                    self.assertTrue(any(x["spawner_type"] == 3 for x in stage["comrade_data"]))
                result = self.win(league, floor, rank=2+route)
                slots = result["total_remain_items"]
                if floor % 5:
                    self.assertEqual(slots, [])
                else:
                    item, = slots
                    received[league, floor] = item["item_index"], item["get_item_count"]
                if floor % 10 == 0:
                    expected = (2, 5, 9, 14, 25)[floor//10-1] if league == 6 else 25
                    self.assertEqual(self.state["fragments"], expected)
        self.assertEqual(received, bridge_rewards.MILESTONES)
        self.assertEqual(self.board(8, 50)["reset_count"] >> 19, 50)
        self.assertEqual(self.read_slot()[2:7], ["25", "0", "0", "63", "1023"])
        weekly = self.state["bridge_weekly"]
        self.assertEqual(weekly["packages"], {str(n): list(range(5, 51, 5)) for n in (6, 7, 8)})
        self.assertEqual(weekly["milestones"], [10, 20, 30, 40, 50])
        self.assertTrue(weekly["seals"])
        self.assert_rejected(self.c, 83105, 9997, despair_index=270050, despair_level=8)

    def test_legacy_gate_requires_supreme_and_does_not_skip_new_leagues(self):
        self.board(5, 0)
        self.assert_rejected(self.c, 83103, 1018, despair_index=270001, despair_lev=6)
        self.setup_floor(5, 50)
        self.level(90)
        self.board(5, 50)
        self.assertTrue(self.hero["beyond_unlocked"])
        self.clock.return_value += WEEK
        self.board(5, 0)
        self.level(91)
        self.board(6, 0)
        for league, need in ((6, 101), (7, 111)):
            self.level(need - 1)
            with self.db.packet():
                self.state["floor"] = 49
            self.start(league, 50)
            self.win(league, 50)
            self.board(league, 50)
            self.clock.return_value += WEEK
            self.board(league, 0)
            self.level(need)
            self.board(league + 1, 0)
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.assert_rejected(self.c, 83103, 1018, despair_index=270001, despair_lev=8)

    def test_preserve_partial_sunday_run_and_previously_paid_ticket(self):
        self.clock.return_value += WEEK-5
        self.setup_floor(5, 18)
        with self.db.packet():
            self.state.update(points=39, bridge_marks={"5": {"7": 1}})
        self.board(5, 18)
        started = self.start(5, 19, 1)
        self.clock.return_value += 5
        self.assertEqual(self.board(5, 18)["soul_point"], 0)
        self.assertEqual(self.start(5, 19, 1), started)
        self.win(5, 19)
        self.board(5, 19)
        self.assertEqual(self.state["bridge_marks"]["5"], {"7": 1, "19": 1})
        # A migrated save can prove an earlier Supreme clear while replaying.
        paid = self.start(5, 20)
        with self.db.packet():
            self.hero["beyond_unlocked"] = True
        self.board(5, 19)
        self.assertEqual(self.start(5, 20), paid)
        self.win(5, 20)
        self.start(5, 21)  # Auto-Next uses the active floor list until camp.
        self.win(5, 21)
        self.board(6, 0)

    def test_free_restarts_recover_missing_seals_without_duplicate_items_or_fragments(self):
        self.setup_floor(8, 0)
        for floor in range(1, 51):
            self.start(8, floor, 1)
            self.win(8, floor, 4 if floor == 10 else 3)
        self.assertEqual(self.state["fragments"], 20)
        self.assertEqual(self.board(8, 50)["reset_count"] >> 19, 49)
        self.send(self.c, 83111)
        self.db._load()
        for floor in range(1, 11):
            self.start(8, floor, 2)
            self.assertEqual(self.win(8, floor, 4)["total_remain_items"], [])
        self.assertEqual(self.state["fragments"], 25)
        self.assertEqual(self.board(8, 10)["reset_count"] >> 19, 50)
        self.clock.return_value += WEEK
        self.assertEqual(self.board(8, 10)["reset_count"] >> 19, 0)
        self.assertEqual(self.read_slot()[2:7], ["25", "0", "0", "0", "0"])
        posts = [p for p in self.send(self.c, 80701)["post_list"] if p["post_type"] == 170]
        self.assertCountEqual([(p["attach_type"], p["attach_item_count"]) for p in posts],
                              [(3, 300), (4, 50)])
        self.send(self.c, 83111)
        for floor in range(1, 11):
            self.start(8, floor, 2)
            result = self.win(8, floor)
            self.assertEqual(bool(result["total_remain_items"]), floor in (5, 10))
        self.assertEqual(self.state["fragments"], 27)

    def test_failed_replayed_or_missing_package_keeps_progress_atomic(self):
        from QuestsHandlers.quests_handler import _items_index
        self.setup_floor(6, 9)
        self.board(6, 9)
        self.start(6, 10, 2)
        self.send(self.c, 83107)
        stage = self.start(6, 10, 2)
        self.assert_rejected(self.c, 83111, 1018)
        clear = dict(despair_index=270010, despair_level=6, clear_rank=1)
        self.assert_rejected(self.c, 83105, 9999, add_reward_exp=201, **clear)
        with patch.object(_items_index, "package_entries", return_value=[]):
            self.assert_rejected(self.c, 83105, 9995, **clear)
        self.assertEqual(self.start(6, 10, 2), stage)
        self.assertEqual(self.read_slot()[2:7], ["0"] * 5)
        self.win(6, 10)
        self.assert_rejected(self.c, 83105, 9997, **clear)
        self.assertEqual(self.read_slot()[2:7], ["2", "0", "0", "1", "2"])

    def test_slow_client_and_expired_bridge_result_recovery(self):
        self.setup_floor(7, 19)
        self.board(7, 19)
        clear = dict(despair_index=270020, despair_level=7, clear_rank=6)
        self.start(7, 20)
        self.clock.return_value += 181
        # Unity stops its timer before posting a result. A genuine timeout
        # must recover the session, with no box, fragment, or floor credit.
        self.assert_rejected(self.c, 83105, 100, **clear)
        self.assert_rejected(self.c, 83107, 100)
        self.board(7, 19)
        self.assertEqual(self.read_slot()[2:7], ["0"] * 5)
        with patch.dict(os.environ, IRE_CAMPAIGN_GRACE_SECONDS="3600"):
            self.start(7, 20)
            self.clock.return_value += 240
            reward, = self.send(self.c, 83105, **clear)["total_remain_items"]
        self.assertEqual((reward["item_index"], reward["get_item_count"]), (97400, 3))
        self.board(7, 20)
        self.assertEqual(self.read_slot()[2:7], ["3", "0", "0", "2", "8"])
        self.assert_rejected(self.c, 83105, 9997, **clear)
