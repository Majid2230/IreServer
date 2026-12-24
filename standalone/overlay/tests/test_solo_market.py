"""Encrypted BlackMarketSection list, paid refresh and PremiumShop trade flows."""
import csv
import os
from collections import Counter
from unittest.mock import patch

from replay import ROOT
from expansion import black_market
from test_server import EncryptedBMNet


class SoloMarket(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        solo = patch.dict(os.environ, IRE_SOLO="1")
        solo.start()
        self.addCleanup(solo.stop)
        self.client = self.create()
        clock = patch("Shop_Handler.logic.shop_clock")
        self.now = clock.start().now
        self.addCleanup(clock.stop)
        self.now.return_value = 20500 * 86400 - 10  # Ten seconds before UTC midnight.

    def offers(self, seconds, count=12, **fields):
        packet = self.send(self.client, 82301, **fields)
        self.assertEqual(packet["remaind_sec"], seconds)
        indices = [row["Index"] for row in packet["data"]]
        self.assertEqual(len(indices), count)
        self.assertEqual(len(set(indices)), count)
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

    def test_six_slot_upgrade_keeps_saved_offers_order_and_expiry(self):
        previous = [201035, 201075, 202000, 202040, 202100, 202120]
        gems = self.profile(self.client)["character_gem"]
        with self.db.packet():
            self.db.get_player("guest-A")["blackmarket"] = dict(
                indices=previous, expire_at=self.now.return_value + 180, salt=421)
        self.reload()
        offers = self.offers(180)
        self.assertEqual(offers[:6], previous)
        self.now.return_value += 179
        self.reload()
        self.assertEqual(self.offers(1), offers)
        self.assertEqual(self.profile(self.client)["character_gem"], gems)
        self.now.return_value += 1
        self.assert_rejected(self.client, 80803, 821, index=offers[11])
        self.assertNotEqual(set(self.offers(3600)), set(offers))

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
        # Keep the last item in slot twelve to exercise the expanded list.
        ids = [201035, 201075, 202000, 202040, 202100, 201002,
               201005, 201007, 201010, 201012, 201015, 202120]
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
        self.assert_rejected(c, 80803, 822, index=202120)
        self.reload()
        self.assertEqual(self.offers(180, 6), ids[5:11])
        inventory = self.inventory(self.client)
        self.assertNotIn(shards, inventory)
        self.assertNotIn(coins, inventory)
        for reward in (more, amber):
            self.assertEqual(inventory[reward["inven_sn"]]["item_count"], reward["item_count"])
        profile = self.profile(self.client)
        self.assertEqual((profile["character_gold"], profile["character_bone"],
                          profile["character_gem"]), (0, 130, 50))

    def test_every_trade_can_be_bought_in_slot_twelve(self):
        with (ROOT / "DB_Data/SystemData_PremiumShop.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = {int(r["Index"]): r for r in csv.DictReader(f)
                    if r["Category"] == "BlackMarket" and r["Sell"] == "1"}
        self.assertEqual(len(rows), 168)
        from expansion.rift_forge import PARTS
        rewards = {int(r["RewardIndex"]) for r in rows.values()}
        self.assertFalse(rewards.intersection({97203, *range(98205,98209), 3220006,
                                               *range(3150100,3150200)}))
        self.assertEqual({i for i in rewards if i >= 3000000},
                         {part for part, _, _ in PARTS.values()} | {3220004, 3220005})
        for i, shard in ((203000,97027), (203001,97127)):
            self.assertEqual(tuple(rows[i][k] for k in
                             ("RewardIndex", "RewardAmount", "BuyType", "BuyPrice")),
                             (str(shard), "3", "Gold", "350000"))

        def inventory_totals():
            bag = Counter()
            for slot in self.db.get_player("guest-A")["inventory"]:
                bag[slot["item_index"]] += slot["item_count"]
            return bag

        for index, row in rows.items():
            with self.subTest(product=index):
                ids = [i for i in rows if i != index][:11] + [index]
                with self.db.packet():
                    self.db.get_player("guest-A")["blackmarket"] = dict(
                        indices=ids, sold=[], expire_at=self.now.return_value + 120)
                self.assertEqual(self.offers(120), ids)
                coin, cost, amount, reward = (int(row[k]) for k in
                    ("BuyIndex", "BuyPrice", "RewardAmount", "RewardIndex"))
                self.db.set_currency("guest-A", gold=500000, bone=0, gem=100)
                if coin:
                    self.db.add_item("guest-A", coin, cost)
                expected = inventory_totals()
                trade = self.send(self.client, 80803, index=index)
                self.assertEqual(trade["remain_gem"], 100)
                gold = 500000 - (0 if coin else cost)
                self.assertEqual(trade["remain_gold"], gold + (amount if row["RewardType"] == "Gold" else 0))
                self.assertEqual(trade["remain_bone"], amount if row["RewardType"] == "Bone" else 0)
                if coin:
                    expected[coin] -= cost
                if reward:
                    expected[reward] += amount
                self.assertEqual(inventory_totals(), expected)
                self.assertEqual(sum(s["get_item_count"] for s in trade["reward_items"]), amount if reward else 0)
                self.assertTrue(all(s["item_index"] == reward for s in trade["reward_items"]))
                self.assert_rejected(self.client, 80803, 822, index=index)
                self.assertEqual(self.offers(120, 11), ids[:11])
                if index not in black_market.HERO_OFFERS:
                    continue
                self.assertEqual((coin, cost, amount), (96200, 500, 1))
                self.reload()
                self.assertEqual(self.offers(120, 11), ids[:11])
                self.assert_rejected(self.client, 80803, 822, index=index)
                box, = trade["reward_items"]
                opened = self.send(self.client, 80239, item_index=reward, inven_sn=box["inven_sn"])
                with (ROOT / "DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
                    prize = next(r for r in csv.DictReader(f) if int(r["Index"]) == opened["get_item"]["item_index"])
                kind = {3220004: "Weapon", 3220005: "Armor"}[reward]
                self.assertEqual((prize["Category"], prize["Rarity"], prize["Grade"]), (kind, "Hero", "21"))

    def test_rare_offer_roll_is_for_the_whole_market(self):
        import random
        from Shop_Handler.logic import _market_pool
        rng, previous = random.Random(6200), []
        pool, hits = _market_pool(), Counter()
        self.assertEqual(black_market.HERO_INTERVAL, 200)
        for _ in range(20000):
            fresh = black_market.draw(pool, 12, previous, rng)
            self.assertEqual(len(set(fresh)), 12)
            self.assertNotEqual(set(fresh), set(previous))
            special = set(black_market.HERO_OFFERS).intersection(fresh)
            self.assertLessEqual(len(special), 1)
            hits.update(special)
            previous = fresh
        self.assertEqual(set(hits), set(black_market.HERO_OFFERS))
        self.assertTrue(55 < sum(hits.values()) < 145, hits)

    def test_insufficient_payment_keeps_rare_offer(self):
        ids = [201035, 201075, 202000, 202040, 202100, 201002,
               201005, 201007, 201010, 201012, 203001, 203100]
        with self.db.packet():
            self.db.get_player("guest-A")["blackmarket"] = dict(
                indices=ids[:], expire_at=self.now.return_value + 120)
        self.db.set_currency("guest-A", gold=349999)
        self.db.add_item("guest-A", 96200, 499)
        self.assert_rejected(self.client, 80803, 303, index=203001)
        self.assert_rejected(self.client, 80803, 836, index=203100)
        self.reload()
        self.assertEqual(self.offers(120), ids)

    GOLD = [202000, 202005, 202010, 202015, 202040, 202045,
            202050, 202055, 202060, 202065, 203000, 203001]

    def test_buy_every_slot_and_wait_for_real_expiry(self):
        self.db.set_currency("guest-A", gold=5000000)
        with patch.object(black_market, "draw", return_value=self.GOLD):
            self.assertEqual(self.offers(3600), self.GOLD)
        for k, index in enumerate(self.GOLD):
            self.send(self.client, 80803, index=index)
            self.assertEqual(self.offers(3600, 11-k, refresh=True), self.GOLD[k+1:])
        self.now.return_value += 3599
        self.reload()
        self.assertEqual(self.offers(1, 0, is_refresh_market_list=True), [])
        for i in self.GOLD:
            self.assert_rejected(self.client, 80803, 822, index=i)
        self.now.return_value += 1
        self.assert_rejected(self.client, 80803, 821, index=202000)
        with patch.object(black_market, "draw", return_value=self.GOLD):
            self.assertEqual(self.offers(3600), self.GOLD)
        self.send(self.client, 80803, index=202000)

    def test_upgrade_imports_only_this_rotation_sales_even_before_open(self):
        now = self.now.return_value
        self.db.set_currency("guest-A", gold=500000, gem=50)
        with self.db.packet():
            p = self.db.get_player("guest-A")
            p["blackmarket"] = dict(indices=self.GOLD[:], expire_at=now+3500, salt=12)
            for i, age in ((202000, 100), (202005, 101)):
                p["shop_purchases"][str(i)] = dict(count=2, last_buy=now-age, scope="none")
        self.reload()
        self.assert_rejected(self.client, 80803, 822, index=202000)
        self.assertEqual(self.offers(3500, 11), self.GOLD[1:])
        self.send(self.client, 80803, index=202005)
        self.reload()
        self.assertEqual(self.offers(3500, 10), self.GOLD[2:])
        with patch.object(black_market, "draw", return_value=self.GOLD):
            self.send(self.client, 82303)
        self.assertEqual(self.offers(3600), self.GOLD)
        self.send(self.client, 80803, index=202005)
        self.assert_rejected(self.client, 82303, 302)
        self.assert_rejected(self.client, 80803, 822, index=202005)

    def test_simultaneous_requests_only_pay_and_grant_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        self.db.set_currency("guest-A", gold=100000, bone=0)
        clients = [self.login("guest-A")[0] for _ in range(2)]
        with patch.object(black_market, "draw", return_value=self.GOLD):
            self.offers(3600)
        gate = Barrier(2)
        def buy(client):
            gate.wait(timeout=5)
            from crypto_utils import aes_decode_urlsafe, aes_encode_urlsafe
            import json
            payload = json.dumps(dict(pid=80803, packet=json.dumps(dict(index=202000)))).encode()
            res = client.post("/patch/", data={"payload": aes_encode_urlsafe(payload)})
            reply = json.loads(aes_decode_urlsafe(res.get_data(as_text=True)))
            return json.loads(reply["packet"])["error_code"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(buy, clients)), [0, 822])
        self.reload()
        self.assertEqual(self.offers(3600, 11), self.GOLD[1:])
        cur = self.db.get_currency("guest-A")
        self.assertEqual((cur["gold"], cur["bone"]), (91000, 30))
