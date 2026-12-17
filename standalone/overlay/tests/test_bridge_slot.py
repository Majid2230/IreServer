"""Retired exchange packets cannot change saved balances."""
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class DespairExchange(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        with self.db.packet():
            self.sn = self.db.get_player('guest-A')['character_sn']

    def test_retired_exchange_cannot_spend_fragments(self):
        with self.db.packet():
            self.db.get_player("guest-A")["despair"] = dict(league=1, floor=0, points=0,
                                                           tries=0, resets=0, fragments=300)
        packet = dict(profile="guest-A", character=self.sn, action=1, revision=0, balance=300)
        self.c.post("/patch/", json=dict(pid=91546, packet=packet))
        self.db._load()
        state = self.db.get_player("guest-A")["despair"]
        self.assertEqual(state["fragments"], 300)
        self.assertNotIn("equipped", state)
