"""Encrypted Bridge requests use isolated profiles and the original paid tickets."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class BridgeRoutes(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        solo = patch.dict(os.environ, IRE_SOLO='1')
        solo.start()
        self.addCleanup(solo.stop)
        self.c = self.create()
        with self.db.packet():
            self.db.get_player('guest-A')['quests']['cleared_map'] = {'20032:1': True}

    def start(self, floor, route):
        return self.send(self.c, 83103, despair_index=270000+floor, despair_lev=100*route+1)

    def win(self, floor, rank, **kwargs):
        return self.send(self.c, 83105, despair_index=270000+floor, despair_level=1,
                         clear_rank=rank, **kwargs)

    def board(self):
        flags = self.send(self.c, 83101)['reset_count']
        return flags & 65535, (flags >> 16) & 3, (flags >> 18) & 1, flags >> 19

    def test_reconnect_locks_paid_route_and_bonus(self):
        self.assertEqual(self.board(), (0, 0, 0, 0))
        stage = self.start(1, 1)
        self.db._load()
        self.c, _ = self.login('guest-A')
        self.assertEqual(self.board(), (0, 2, 0, 0))
        self.assertEqual(stage, self.start(1, 1))
        for league in (1, 201, 301, 100, 102):
            self.assert_rejected(self.c, 83103, 1018, despair_index=270001, despair_lev=league)
        self.assertEqual(self.send(self.c, 83101)['try_count'], 1)
        self.assert_rejected(self.c, 83105, 9999, despair_index=270001, despair_level=1, clear_rank=7)
        result = self.win(1, 3, add_reward_gold=100)
        gold = result['reward_gold']
        self.assertEqual(result['get_gold'], gold*30//100+gold//5)
        self.assertEqual(result['get_exp'], result['reward_exp']//5)
        self.assertEqual(self.board(), (0, 0, 0, 1))
        self.assert_rejected(self.c, 83105, 9997, despair_index=270001, despair_level=1, clear_rank=1)
        self.start(2, 2)
        self.send(self.c, 83107)
        self.send(self.c, 83111)
        self.assertEqual(self.board(), (1, 0, 1, 1))
        self.start(1, 2)
        self.assertEqual(self.win(1, 1)['get_gold'], 0)

    def test_rank_goal_and_fifth_seal(self):
        for floor, route, rank in [(1, 0, 1), (2, 1, 4), (3, 2, 5), (4, 2, 0)]:
            self.start(floor, route)
            self.assertEqual(self.win(floor, rank)['get_exp'], 0)
        for floor in range(5, 10):
            self.start(floor, 2)
            result = self.win(floor, 4)
            rate = 20 if floor < 9 else 30
            self.assertEqual(result['get_gold'], result['reward_gold']*rate//100)
            self.assertEqual(result['get_exp'], result['reward_exp']*rate//100)
        self.assertEqual(self.board(), (0, 0, 0, 5))
        self.assertEqual(self.send(self.c, 83101)['floor_status'], 9)
