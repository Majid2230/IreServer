"""Depth I Prelude summons through encrypted BMNet packets."""
from copy import deepcopy
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


PRICES = {175600: (3, 20), 175601: (4, 40), 175602: (5, 60)}


class PreludeSummons(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        with self.db.packet():
            self.player()["quests"]["cleared_map"].update(
                {"20001:1": True, "20035:1": True, "20063:1": True})

    def player(self):
        return self.db.get_player("guest-A")

    def test_starter_gems_cover_all_three_and_each_summon_expires(self):
        gems = self.profile(self.c)["character_gem"]
        for card, (_, cost) in PRICES.items():
            gems -= cost
            opened = self.send(self.c, 82005, crack_index=card, is_gem=True)
            self.assertEqual(opened["remain_gem"], gems)
            self.clock.return_value += 3600
            self.assert_rejected(self.c, 82009, 957, crack_index=card, crack_level=1)
            self.db.set_currency("guest-A", gem=cost - 1)
            self.assert_rejected(self.c, 82005, 302, crack_index=card, is_gem=True)
            self.db.set_currency("guest-A", gem=gems)

    def test_saved_summon_allows_retries_but_only_one_clear(self):
        for card, (cost, _) in PRICES.items():
            req = dict(crack_index=card, crack_level=1)
            self.db.add_item("guest-A", 96200, cost - 1)
            self.assert_rejected(self.c, 82005, 954, crack_index=card, is_gem=False)
            self.db.add_item("guest-A", 96200, 1)
            opened = self.send(self.c, 82005, crack_index=card, is_gem=False)
            self.assertEqual(opened["item_data"]["item_count"], 0)
            self.assert_rejected(self.c, 82005, 952, crack_index=card, is_gem=True)
            self.send(self.c, 82009, **req)
            self.send(self.c, 82013)
            stage = self.send(self.c, 82009, **req)
            with self.db.packet():
                entries = self.player()["cracks"]["open"]
                entries.insert(0, deepcopy(entries[-1]))
            self.db._load()
            self.c, _ = self.login("guest-A")
            self.assertEqual(self.send(self.c, 82009, **req), stage)
            with patch("expansion.forgotten_rewards.randrange", return_value=99):
                self.send(self.c, 82015)
            self.assert_rejected(self.c, 82015, 9997)
            self.assert_rejected(self.c, 82009, 957, **req)
            self.assert_rejected(self.c, 82007, 953, crack_index=card)
            self.assert_rejected(self.c, 82005, 954, crack_index=card, is_gem=False)
            # Keep the next card's starting balance independent of first-clear prizes.
            with self.db.packet():
                inv = self.player()["inventory"]
                inv[:] = [s for s in inv if s["item_index"] != 96200]

    def test_repeat_pickup_bonus_and_max_discovery_cannot_fund_next_summon(self):
        for card, (cost, _) in PRICES.items():
            with self.db.packet():
                self.player().setdefault("exp_cards", {})[str(card)] = 1
                self.player().setdefault("boss_marks", {})[str(card)] = dict(wins=1, badges=3)
            self.db.add_item("guest-A", 96200, cost)
            self.send(self.c, 82005, crack_index=card, is_gem=False)
            with patch("random.shuffle", side_effect=lambda items: items.sort(key=lambda i: i != 96200)):
                stage = self.send(self.c, 82009, crack_index=card, crack_level=1)
            shard = stage["boss_data"][0]["drop_items"][0]
            self.assertEqual(shard["item_index"], 96200)
            with patch("expansion.forgotten_rewards.randrange", return_value=0), \
                    patch("QuestsHandlers.discovery.randrange", return_value=0), \
                    patch("QuestsHandlers.discovery.randint", return_value=3), \
                    patch("QuestsHandlers.discovery.choice", side_effect=lambda pool: 96200 if 96200 in pool else pool[0]):
                win = self.send(self.c, 82015, items_drop=[shard], add_reward_item=100)
            self.assertEqual(sum(i["item_count"] for i in win["get_quest_Items"]
                                 if i["item_index"] == 96200), 1)
            self.assert_rejected(self.c, 82005, 954, crack_index=card, is_gem=False)
            with self.db.packet():
                inv = self.player()["inventory"]
                inv[:] = [s for s in inv if s["item_index"] != 96200]
