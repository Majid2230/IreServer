"""Encrypted BlackMarketSection list, paid refresh and PremiumShop trade flows."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class SoloMarket(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        solo = patch.dict(os.environ, IRE_SOLO="1")
        solo.start()
        self.addCleanup(solo.stop)
        self.client = self.create()
        clock = patch("Shop_Handler.logic.time")
        self.now = clock.start().time
        self.addCleanup(clock.stop)
        self.now.return_value = 20500 * 86400 - 10  # Ten seconds before UTC midnight.

    def offers(self, seconds, **fields):
        packet = self.send(self.client, 82301, **fields)
        self.assertEqual(packet["remaind_sec"], seconds)
        indices = [row["Index"] for row in packet["data"]]
        self.assertEqual(len(indices), 6)
        self.assertEqual(len(set(indices)), 6)
        return indices

    def reload(self):
        self.db.data = {"players": {}}
        self.db._load()
        self.client, _ = self.login("guest-A")

    def test_countdown_survives_midnight_reload_and_free_refresh_flags(self):
        gems = self.profile(self.client)["character_gem"]
        first = self.offers(3600, is_refresh_market_list=False)
        self.now.return_value += 20
        self.reload()
        self.assertEqual(self.offers(3580, is_refresh_market_list=True), first)
        self.assertEqual(self.offers(3580, refresh=True), first)
        self.now.return_value += 3579
        self.assertEqual(self.offers(1), first)
        self.now.return_value += 1
        self.assert_rejected(self.client, 80803, 821, index=first[0])
        second = self.offers(3600, is_refresh_market_list=False)
        self.assertNotEqual(set(first), set(second))
        self.assertEqual(self.offers(3600), second)
        self.assertEqual(self.profile(self.client)["character_gem"], gems)

    def test_paid_refresh_resets_timer_and_serializes_same_second_purchases(self):
        self.db.set_currency("guest-A", gem=149)
        first = self.offers(3600)
        self.now.return_value += 3477
        self.assertEqual(self.offers(123), first)
        for balance in (99, 49):
            paid = self.send(self.client, 82303)
            self.assertEqual(paid["remaind_gem"], balance)
            current = self.offers(3600, is_refresh_market_list=False)
            self.assertNotEqual(set(first), set(current))
            old_product = next(iter(set(first) - set(current)))
            self.assert_rejected(self.client, 80803, 822, index=old_product)
            first = current
        self.now.return_value += 30
        self.reload()
        self.assert_rejected(self.client, 82303, 302)
        self.assertEqual(self.offers(3570, is_refresh_market_list=True), current)
        self.assertEqual(self.profile(self.client)["character_gem"], 49)

    def test_legacy_daily_expiry_capped_once_and_invalid_offers_repaired(self):
        first = self.offers(3600)
        with self.db.packet():
            self.db.get_player("guest-A")["blackmarket"]["expire_at"] += 7200
        self.assertEqual(self.offers(3600), first)
        self.now.return_value += 100
        self.reload()
        self.assertEqual(self.offers(3500), first)
        with self.db.packet():
            self.db.get_player("guest-A")["blackmarket"]["indices"] = [125101] * 6
        self.assertNotIn(125101, self.offers(3600))

    def test_rift_shards_arena_coins_gold_and_reward_deltas(self):
        c = self.client
        self.assert_rejected(c, 80803, 820, index=201075)
        # Six real SystemData_PremiumShop.csv trades in a saved rotation.
        ids = [201035, 201075, 202000, 202040, 202100, 202120]
        with self.db.packet():
            self.db.get_player("guest-A")["blackmarket"] = dict(
                indices=ids, expire_at=self.now.return_value + 180)
        self.assertEqual(self.offers(180), ids)
        self.db.set_currency("guest-A", gold=27000, bone=0, gem=50)
        self.assert_rejected(c, 80803, 836, index=201035)
        self.assert_rejected(c, 80803, 303, index=202040)
        shards = self.db.add_item("guest-A", 96200, 25)["inven_sn"]
        coins = self.db.add_item("guest-A", 96210, 28)["inven_sn"]
        self.assert_rejected(c, 80803, 822, index=201000)
        trade = self.send(c, 80803, index=201035)
        self.assertEqual((trade["remain_gold"], trade["del_item"]["item_count"]), (39000, 20))
        self.assertEqual(trade["del_item"]["inven_sn"], shards)
        trade = self.send(c, 80803, index=201075)
        self.assertEqual(trade["del_item"]["item_count"], 0)
        stone, = trade["reward_items"]
        self.assertEqual((stone["item_index"], stone["get_item_count"]), (97012, 3))
        trade = self.send(c, 80803, index=202000)
        self.assertEqual((trade["remain_gold"], trade["remain_bone"]), (30000, 30))
        trade = self.send(c, 80803, index=202040)
        more, = trade["reward_items"]
        self.assertEqual(trade["remain_gold"], 0)
        self.assertEqual(more["inven_sn"], stone["inven_sn"])
        self.assertEqual((more["item_count"], more["get_item_count"]), (stone["item_count"] + 3, 3))
        trade = self.send(c, 80803, index=202100)
        self.assertEqual((trade["remain_bone"], trade["del_item"]["item_count"]), (130, 18))
        self.assertEqual(trade["del_item"]["inven_sn"], coins)
        trade = self.send(c, 80803, index=202120)
        amber, = trade["reward_items"]
        self.assertEqual((amber["item_index"], amber["get_item_count"]), (97201, 6))
        self.assertEqual(trade["del_item"]["item_count"], 0)
        self.assert_rejected(c, 80803, 836, index=202120)
        self.reload()
        self.assertEqual(self.offers(180), ids)
        inventory = self.inventory(self.client)
        self.assertNotIn(shards, inventory)
        self.assertNotIn(coins, inventory)
        for reward in (more, amber):
            self.assertEqual(inventory[reward["inven_sn"]]["item_count"], reward["item_count"])
        profile = self.profile(self.client)
        self.assertEqual((profile["character_gold"], profile["character_bone"],
                          profile["character_gem"]), (0, 130, 50))
