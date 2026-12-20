"""Encrypted requests against disposable solo saves and the baked Bridge tables."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


WEEK = 3 * 86400
MONDAY = (3000 * 7 - 3) * 86400


class BridgeProgression(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        from player_db import _level_starts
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

    def board(self, league, cleared):
        board = self.send(self.c, 83101)
        self.assertEqual((board["league_type"], board["floor_status"]), (league, cleared))
        return board

    def start(self, league, number, route=0):
        return self.send(self.c, 83103, despair_index=270000+number, despair_lev=100*route+league)

    def win(self, league, number, rank=1):
        return self.send(self.c, 83105, despair_index=270000+number, despair_level=league,
                         clear_rank=rank)

    def test_ultimate_is_final_even_with_legacy_unlock(self):
        self.setup_floor(5, 49)
        with self.db.packet():
            self.hero["beyond_unlocked"] = True
        self.start(5, 50)
        self.win(5, 50)
        self.board(5, 50)
        self.assertNotIn("fragments", self.state)
        self.clock.return_value += WEEK
        self.board(5, 0)

    def test_retired_league_maps_to_same_floor_without_losing_inventory(self):
        for league, floor in ((6, 2), (7, 21), (8, 49)):
            self.setup_floor(league, floor)
            with self.db.packet():
                self.state.update(points=40, tries=3, fragments=20, equipped=2, passives=2,
                                  active=[270001+floor, league], start={"monster_data": []})
                self.hero["battle"] = dict(mode="despair", quest_level=league,
                                           quest_index=270001+floor, expires=MONDAY+120)
            before = self.inventory(self.c)
            result = self.board(5, floor)
            self.assertEqual((result["try_count"], result["soul_point"]), (2, 40))
            self.assertNotIn("active", self.state)
            self.assertNotIn("battle", self.hero)
            self.assertEqual(self.inventory(self.c), before)
            self.db._load()
            self.assertEqual(self.board(5, floor)["try_count"], 2)
            self.start(5, floor+1)
            self.win(5, floor+1)
            self.assertEqual(self.state["fragments"], 20)

    def test_completed_legacy_climb_rolls_over_once(self):
        self.setup_floor(8, 50)
        self.board(5, 50)
        self.clock.return_value += WEEK
        self.board(5, 0)

    def test_corrupt_only_floors_scale_past_the_npc_template_cap(self):
        from QuestsHandlers.quests_handler import quests
        for league in range(1, 6):
            for floor in range(9, 50, 10):
                self.setup_floor(league, floor-1)
                row = quests.get_exact(270000+floor, league)
                grade = max(1 + 20*(league-1), row["recommend_level"])
                expected = self.starts[min(grade, len(self.starts))-1]
                result = self.start(league, floor)
                rivals = [a["comrade_data"] for a in result["comrade_data"] if a["spawner_type"] == 3]
                self.assertTrue(rivals)
                self.assertTrue(all(card["character_exp"] == expected for card in rivals))
                self.win(league, floor)

    def test_level_up_refreshes_unused_board_and_next_week_resets_floor(self):
        self.setup_floor(1, 0)
        self.board(5, 0)
        self.setup_floor(2, 23)
        self.board(2, 23)
        self.clock.return_value += WEEK
        self.board(5, 0)
        self.start(5, 1)
        self.win(5, 1)

    def test_week_change_during_paid_attempt_finishes_once_before_reset(self):
        self.setup_floor(2, 4)
        self.clock.return_value += WEEK-2
        stage = self.start(2, 5)
        self.clock.return_value += 3
        self.assertEqual(self.start(2, 5), stage)
        self.assertTrue(self.win(2, 5)["total_remain_items"])
        self.assert_rejected(self.c, 83105, 9997, despair_index=270005, despair_level=2)
        self.db._load()
        self.assertEqual(self.board(5, 0)["soul_point"], 0)
        self.assertNotIn("solo_prize", self.state)
        self.start(5, 1)

    def test_floor_fifty_keeps_current_league_and_allows_manual_reset(self):
        self.setup_floor(2, 49)
        self.start(2, 50)
        self.win(2, 50)
        self.assertGreater(self.board(2, 50)["try_count"], 0)
        self.clock.return_value += 86400
        self.db._load()
        self.assertGreater(self.board(2, 50)["try_count"], 0)
        self.assert_rejected(self.c, 83103, 1018, despair_index=270001, despair_lev=3)
        self.send(self.c, 83111)
        self.assertGreater(self.board(2, 0)["soul_point"], 0)
        self.start(2, 1)
