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

    def test_only_native_league_numbers_may_spend_a_ticket(self):
        for league in (6, 7, 8, 101, 201):
            self.assert_rejected(self.c, 83103, 1018, despair_index=270001, despair_lev=league)
        self.assertEqual(self.send(self.c, 83101)["try_count"], 0)

    def test_paid_original_floor_resumes_without_route_or_bonus(self):
        stage = self.start(1, 0)
        with self.db.packet():
            player = self.db.get_player("guest-A")
            player["battle"]["bridge_route"] = 1
            player["despair"]["bridge_marks"] = {"1": {"5": 2}}
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.send(self.c, 83101)["reset_count"], 0)
        self.assertEqual(stage, self.start(1, 0))
        self.assertEqual(self.send(self.c, 83101)["try_count"], 1)
        result = self.win(1, 1)
        self.assertEqual((result["get_gold"], result["get_exp"]), (0, 0))
        self.assert_rejected(self.c, 83105, 9997, despair_index=270001, despair_level=1, clear_rank=1)
