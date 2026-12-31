"""Live Echo repeat uses real, newly paid Rift scenes and normal terminal packets."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from unittest.mock import patch
from test_server import EncryptedBMNet


class RiftRepeat(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                     IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1797343200))
        self.c = self.create()
        from QuestsHandlers.otherquests_handler import _ensure_exped_state
        from QuestsHandlers.quests_bosscrack_handler import cracks
        self.cards = cracks.by_index
        self.db.set_currency("guest-A", gem=20000, gold=1000000)
        with self.db.packet():
            p = self.player()
            p["inven_index"] = 1000
            p["echo_replay_84"] = dict(revision=4, uses=[10, 5, 3, 4, 5, 3, 3, 2, 1])
            p["quests"]["cleared_map"].update({f"{i}:6": True for i in range(20000, 20064)})
            _ensure_exped_state("guest-A")["buffs"]["eco_end_ts"] = self.clock.return_value + 7200
        self.i = 0

    def player(self):
        return self.db.get_player("guest-A")

    def tag(self):
        self.i += 1
        return f"{self.i:032x}"

    def balance(self):
        return sum(i["item_count"] for i in self.player()["inventory"] if i["item_index"] == self.key)

    def start(self, card=175000, entries=2):
        self.card = card
        row = self.cards[card]
        self.key, self.price = row["offering_index"], row["offering_amount"]
        self.db.add_item("guest-A", self.key, self.price * entries)
        self.send(self.c, 82005, crack_index=card, is_gem=False)
        self.original = self.tag()
        return self.send(self.c, 82009, crack_index=card, crack_level=1, ire_attempt=self.original)

    def clear(self, tag=None, auto=True):
        return self.send(self.c, 82015, ire_attempt=tag or self.original, ire_repeat=auto,
                         items_drop=[], recovery_use_count=0)

    def request(self, **kwargs):
        args = dict(profile="guest-A", character=self.player()["character_sn"],
                    index=self.card, previous=self.original)
        args.update(kwargs)
        r = self.c.post("/patch/", json=dict(pid=91552, packet=args))
        self.assertEqual(r.status_code, 200)
        return json.loads(r.data)

    def test_all_live_cards_pay_once_and_finish_on_the_new_attempt(self):
        self.assertEqual(len(self.cards), 50)
        for card in self.cards:
            with self.subTest(card=card):
                first = self.start(card)
                self.clear()
                before = self.balance()
                last = self.player()["cracks"]["attempt_ids"][-1]
                money = deepcopy(self.player()["currency"])
                stock = deepcopy(self.player().get("echo_replay_84"))
                quote = self.request()
                self.assertEqual(quote["error_code"], 0)
                self.assertEqual((quote["offering"], quote["price"]), (self.key, self.price))
                self.assertEqual(self.balance(), before)
                self.assertNotIn("battle", self.player())
                tag = self.tag()
                answer = self.request(ire_attempt=tag)
                self.assertEqual(answer["error_code"], 0)
                self.assertEqual(answer["token"], tag)
                new = answer["room"]
                self.assertEqual((new["crack_index"], new["crack_level"]), (card, 1))
                self.assertCountEqual([b["index"] for b in first["boss_data"]],
                                      [b["index"] for b in new["boss_data"]])
                self.assertEqual(self.player()["cracks"]["active"]["start"], new)
                self.assertFalse(new["comrade_data"])
                self.assertIn(101, [b["type"] for b in new["character_buff"]])
                self.assertEqual(self.balance(), before - self.price)
                self.assertEqual(self.player()["currency"], money)
                self.assertEqual(self.player().get("echo_replay_84"), stock)
                self.assertEqual(self.request(ire_attempt=tag)["error_code"], 957)
                self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 957)
                self.assertEqual(self.balance(), before - self.price)
                self.send(self.c, 82015, error=100, ire_attempt=last)
                self.clear(tag)
                self.assertEqual(self.player()["boss_marks"][str(card)]["wins"], 2)

    def test_last_key_no_gem_fallback_and_no_early_charge(self):
        self.start()
        self.clear()
        self.assertEqual(self.request()["available"], 1)
        self.assertEqual(self.request()["available"], 1)
        self.assertEqual(self.balance(), 1)
        tag = self.tag()
        second = self.request(ire_attempt=tag)
        self.assertEqual(second["item"]["item_count"], 0)
        self.clear(tag)
        for extra in ({}, {"ire_attempt": self.tag(), "is_gem": True}):
            self.assertEqual(self.request(previous=tag, **extra)["error_code"], 954)
        self.assertEqual(self.balance(), 0)
        self.assertNotIn("battle", self.player())
        self.assertEqual(self.player()["currency"]["gem"], 20000)

    def test_manual_loss_login_and_uncommitted_result_cannot_open(self):
        self.start(entries=4)
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 957)
        self.send(self.c, 82013, ire_attempt=self.original, ire_repeat=True)
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 957)
        self.original = self.tag()
        self.send(self.c, 82009, crack_index=self.card, crack_level=1, ire_attempt=self.original)
        self.clear(auto=False)
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 957)
        self.start()
        self.clear()
        self.assertEqual(self.request()["error_code"], 0)
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 957)

    def test_recheck_timer_inventory_and_locked_key_at_commit(self):
        self.start()
        self.clear()
        self.assertEqual(self.request()["error_code"], 0)
        for extra in (dict(index=175001), dict(ire_attempt=self.original), dict(ire_attempt=None),
                      dict(ire_attempt="bad"), dict(character=-1), dict(previous=self.tag())):
            self.assertEqual(self.request(**extra)["error_code"], 957)
        with self.db.packet():
            from player_db import inventory_slot_normalize
            self.player()["inven_index"] = inventory_slot_normalize(len(self.player()["inventory"]))
            self.db.add_item("guest-A", 30000, self.player()["inven_index"] - len(self.player()["inventory"]))
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 902)
        with self.db.packet():
            self.player()["inven_index"] = 1000
            next(s for s in self.player()["inventory"] if s["item_index"] == self.key)["is_lock"] = True
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 954)
        self.clock.return_value += 7201
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 901)
        self.assertEqual(self.balance(), 1)
        self.assertNotIn("battle", self.player())

    def test_failed_scene_restores_paid_key_and_keeps_victory(self):
        self.start()
        self.clear()
        saved = self.save.read_bytes()
        with patch("QuestsHandlers.quests_bosscrack_handler._build_boss_spawn_data", return_value=[]):
            self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 9995)
        self.assertEqual(saved, self.save.read_bytes())
        self.assertEqual(self.balance(), 1)
        self.assertNotIn("battle", self.player())
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 0)

    def test_racing_auto_requests_buy_only_one_fight(self):
        self.start(entries=5)
        self.clear()
        def submit(tag):
            with self.server.app.test_client() as client:
                packet = dict(profile="guest-A", character=self.player()["character_sn"],
                              index=self.card, previous=self.original, ire_attempt=tag)
                return json.loads(client.post("/patch/", json=dict(pid=91552, packet=packet)).data)["error_code"]
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertCountEqual(pool.map(submit, [self.tag() for _ in range(4)]), [0, 957, 957, 957])
        self.assertEqual(self.balance(), 3)

    def test_shard_entry_uses_latest_reward_and_stops_at_echo_expiry(self):
        self.start(card=175600, entries=1)
        self.assertEqual((self.key, self.price), (96200, 3))
        self.assertEqual(self.balance(), 0)
        self.clear()
        self.assertEqual(self.request()["available"], 3)
        tag = self.tag()
        self.assertEqual(self.request(ire_attempt=tag)["error_code"], 0)
        self.assertEqual(self.balance(), 0)
        self.clear(tag)
        self.clock.return_value += 7200
        self.assertEqual(self.request(previous=tag, ire_attempt=self.tag())["error_code"], 901)
        self.assertEqual(self.balance(), 3)

    def test_missing_entitlement_and_paid_attempt_recovery(self):
        self.start(entries=3)
        self.clear()
        tag = self.tag()
        bought = self.request(ire_attempt=tag)
        self.assertEqual(bought["error_code"], 0)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 957)
        fresh = self.tag()
        after_login = self.send(self.c, 82009, crack_index=self.card, crack_level=1, ire_attempt=fresh)
        self.assertEqual(after_login["boss_data"], bought["room"]["boss_data"])
        self.assertEqual(self.balance(), 1)
        self.clear(fresh)
        self.assertEqual(self.request(ire_attempt=self.tag())["error_code"], 957)
        self.assertEqual(self.request(previous=fresh)["error_code"], 0)
