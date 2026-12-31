"""Check the terms on Android, the purchase endpoint and actual saved inventory."""
import csv
from collections import Counter
import os
import random
from unittest.mock import patch

from expansion import shop100, black_market, echo
from replay import ROOT
from test_server import EncryptedBMNet


class ShopAndMaterials(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.client = self.create()
        from Shop_Handler import budget
        with self.db.packet():
            p = self.db.get_player("guest-A")
            budget.credit(p, 500000)
            p["inven_index"] = 120
            self.db._save()

    def test_retire_both_prices_keep_bundles_currency_and_market(self):
        ids = {v["index"] for v in self.send(self.client, 80807)["product_data"]}
        self.assertTrue(shop100.RETIRED.isdisjoint(ids))
        for idx in sorted(shop100.RETIRED):
            self.assert_rejected(self.client, 80803, 9995, index=idx)
        self.assertTrue({125610, 126300, 126360, 126365, 128320, 128340, 128700,
                         203000, 203001, 125100, 125101, 125102} <= ids)

    def test_exact_xp_range_and_save_reload(self):
        from Shop_Handler.catalog import shop
        with (ROOT/'DB_Data/SystemData_Player.csv').open(encoding='utf-8-sig') as f:
            starts = {int(r["Level"]): int(r["Start_Exp"]) for r in csv.DictReader(f)}
        def set_xp(xp):
            with self.db.packet():
                self.db.get_player('guest-A')['character_exp'] = xp
                self.db._save()
        # Expectations are independent of the shop generator and include gold sacks.
        packs = (
            (128012,   1,  20,  499,   250,   500, {96526:1, 96524:1, 163210:1, 163310:2, 97200:20}),
            (128022,  21,  35,  999,   500,  1000, {96526:6, 163215:2, 163315:3, 97201:30}),
            (128032,  36,  50, 2999,  1500,  3000, {96532:1, 96529:1, 163215:2, 163315:3, 97751:20, 97202:20}),
            (128042,  51,  65, 4999,  2500,  5000, {96532:3, 163215:3, 163315:5, 97751:30, 97202:30}),
            (128052,  65,  79, 5999,  3000,  6000, {96532:4, 163220:3, 163320:5, 97751:50, 98762:30}),
            (128062,  80,  99, 6999,  3500,  7000, {96532:5, 163220:4, 163320:6, 97751:100, 98763:30}),
            (128072, 100, 119, 7999,  4000,  8000, {96532:6, 163225:3, 163325:5, 97752:50, 97203:30}),
            (128082, 120, 129, 8499,  5000,  9000, {96532:7, 163225:5, 163325:8, 97752:100, 97203:40}),
            (128092, 130, 139, 8999,  6000, 10000, {96532:8, 163225:6, 3220003:3, 97753:70, 98763:50}),
            (128102, 140, 149, 9499,  7500, 12000, {96532:10, 163225:8, 3220003:5, 97753:100, 98763:60}),
            (128112, 150, 150, 9999, 12000, 20000, {96532:15, 163225:10, 3220006:3, 97753:100, 97754:50, 98763:100}),
        )
        self.assertEqual({p[0] for p in packs}, shop100.LEVEL_PACKS)
        self.db.add_item("guest-A", 96565, 2)
        for idx, first, last, price, gems, bone, expected in packs:
            with self.subTest(idx=idx):
                offer = shop.get(idx)
                self.assertEqual(offer["start_buy_exp"], starts[first])
                self.assertEqual((offer["scope"],offer["limit_count"]), ("once",1))
                self.assertEqual(offer['virtual_cents'], price)
                if first > 1:
                    set_xp(starts[first]-1)
                    self.assert_rejected(self.client,80803,9995,index=idx)
                if last != 150:
                    self.assertEqual(offer["end_buy_exp"], starts[last+1]-1)
                    set_xp(starts[last+1])
                    self.assert_rejected(self.client,80803,9995,index=idx)
                set_xp(starts[first])
                before = self.db.get_currency('guest-A').copy()
                reply = self.send(self.client,80803,index=idx)
                received = Counter()
                for item in reply['reward_items']:
                    received[item['item_index']] += item['get_item_count']
                self.assertEqual(received, expected)
                for coin, gain in (('gem', gems), ('bone', bone), ('mileage', price + 1)):
                    self.assertEqual(reply['remain_' + coin], before[coin] + gain)
                self.db._load()
                p = self.db.get_player('guest-A')
                self.assertEqual(p['character_exp'], starts[first])
                self.assertEqual(sum(i['item_count'] for i in p['inventory'] if i['item_index']==96565), 2)
                self.assert_rejected(self.client,80803,907,index=idx)
        self.assertEqual(shop.get(128042)['end_buy_exp'], starts[66]-1)

    def test_level_150_boxes_and_guild_memory_keep_rift_requirement(self):
        from expansion.guild_supply import MILESTONES
        from Shop_Handler.catalog import shop
        from WorldUtilities.item_handler_boxes import pools
        with self.db.packet():
            self.db.get_player('guest-A')['character_exp'] = shop.get(128112)['start_buy_exp']
        self.db.set_currency('guest-A', gold=10000)
        self.db.add_item('guest-A', 97754, MILESTONES[150][2][97754])
        items = self.send(self.client, 80803, index=128112)['reward_items']
        grants = {r['item_index']:r for r in items}
        with (ROOT/'DB_Data/SystemData_Item.csv').open(encoding='utf-8-sig') as f:
            rows = {int(r['Index']): r for r in csv.DictReader(f)}
        boxes, _ = pools(str(ROOT/'DB_Data/SystemData_Item.csv'))
        for idx, rarity in ((163225, {'Normal':39, 'OtherWorldly':39, 'Hero':6}),
                            (3220006, {'Hero':39})):
            candidates = {i for _, group in boxes[idx] for i in group}
            self.assertEqual(Counter(rows[i]['Rarity'] for i in candidates), rarity)
            result = self.send(self.client, 80239, item_index=idx, inven_sn=grants[idx]['inven_sn'])
            self.assertIn(result['get_item']['item_index'], candidates)
            self.assertEqual(result['remain_item']['item_count'], grants[idx]['item_count']-1)
        stack = grants[97754]
        self.assertEqual(stack['item_count'], 100)
        payment = dict(compose_main=dict(stack,item_count=1), compose_sub=[],
                       compose_material=[dict(stack,item_count=99)])
        self.assert_rejected(self.client, 82325, 10405, **payment)
        with self.db.packet():
            self.db.get_player('guest-A')['exp_depths'] = {'5':1}
        made = self.send(self.client, 82325, **payment)
        self.assertEqual(made['compose_result']['item_index'], 97764)

    def test_final_package_insufficient_credit_and_partial_stacks(self):
        from Shop_Handler.catalog import shop
        from Shop_Handler import budget
        from player_db import _item_stack_limit
        expected = {96532:15, 163225:10, 3220006:3, 97753:100, 97754:50, 98763:100}
        with self.db.packet():
            p = self.db.get_player('guest-A')
            p['character_exp'] = shop.get(128112)['start_buy_exp']
            p['virtual_shop']['balance_cents'] = 9998
            for idx in expected:
                self.db.add_item('guest-A', idx, _item_stack_limit(idx) - 1)
            self.db._save()
        self.assert_rejected(self.client, 80803, budget.LIMIT_ERROR, index=128112)
        with self.db.packet():
            budget.credit(self.db.get_player('guest-A'), 1)
            self.db._save()
        result = self.send(self.client, 80803, index=128112)
        self.assertEqual(len(result['reward_items']), 2 * len(expected))
        for idx, count in expected.items():
            gained = [r['get_item_count'] for r in result['reward_items'] if r['item_index'] == idx]
            self.assertCountEqual(gained, [1, count - 1])
        self.db._load()
        self.assertEqual(self.db.get_player('guest-A')['virtual_shop']['balance_cents'], 0)
        self.assert_rejected(self.client, 80803, 907, index=128112)

    def test_previous_scopes_move_to_shared_boundary_without_reissuing_permanent_pack(self):
        # 8 June 2026 starts both periods. Legacy counters retain the time paid.
        start = 1780272000 + 7*86400
        with patch('time.time', return_value=start + 61) as clock:
            with self.db.packet():
                p = self.db.get_player('guest-A')
                p['shop_purchases'] = {str(idx):dict(scope=scope, count=1, last_buy=start+60)
                    for idx,scope in ((127500,'weekly'),(125163,'monthly'),(125100,'subscription'),
                                      (128042,'once'),(128650,'daily'))}
                self.db._save()
            for days, ids in ((0, {127500,125163,125100,128042,128650}),
                              (1, {127500,125163,125100,128042}), (2, {125163,125100,128042}),
                              (7, {125100,128042}), (30, {128042})):
                clock.return_value = start + days*86400 + 61
                self.db._load()
                info = self.send(self.client,80807)['product_data']
                self.assertEqual({r['index'] for r in info if r['buy_count']},ids)

    def test_blood_exchange_single_batch_stale_and_short(self):
        c=self.client
        self.db.set_currency('guest-A',gold=12000)
        stack=self.db.add_item('guest-A',98762,16)
        for count in (1,2):
            payment=dict(compose_main=dict(stack,item_count=count))
            self.assert_rejected(c,82325,839,compose_material=[dict(stack,item_count=3)],**payment)
            made=self.send(c,82325,compose_material=[dict(stack,item_count=4)],**payment)
            self.assertEqual(made['compose_result']['item_index'],98763)
            self.db._load()
        inv=Counter()
        for i in self.inventory(c).values():
            inv[i['item_index']]+=i['item_count']
        self.assertEqual((inv[98762],inv[98763]), (1,3))
        self.assertEqual(self.db.get_currency('guest-A')['gold'],0)
        self.db.set_currency('guest-A',gold=4000)
        self.assert_rejected(c,82325,306,compose_main=dict(stack,item_count=1),
                             compose_material=[dict(stack,item_count=4)])

    def test_whole_market_pool_can_rotate_and_rare_roll_is_per_shop(self):
        from Shop_Handler.logic import _market_pool
        rng = random.Random(100)
        pool, previous, seen = _market_pool(), [], Counter()
        self.assertEqual(len(pool),168)
        for _ in range(10000):
            previous=black_market.draw(pool,12,previous,rng)
            self.assertEqual(len(set(previous)),12)
            self.assertLessEqual(len(set(previous).intersection(black_market.HERO_OFFERS)),1)
            seen.update(previous)
        self.assertEqual(set(seen),set(pool))
        self.assertTrue(all(seen[i] < 80 for i in black_market.HERO_OFFERS))

    def test_echo_and_victory_grant_the_double_stack_only_once(self):
        from QuestsHandlers import quests_bosscrack_handler as boss
        from QuestsHandlers.encounters import loot_budget
        with self.db.packet():
            self.db.get_player('guest-A')['quests']['cleared_map']['20014:1']=True
            self.db._save()
        original = boss._build_boss_spawn_data
        def guaranteed(quest, idx, level):
            return original(dict(quest,drop_items=[98760,98761,98762,98763]),idx,level)
        with patch.object(boss,'_build_boss_spawn_data',side_effect=guaranteed), \
                patch.object(boss,'_boss_pickup_count',return_value=3):
            started = self.send(self.client,82704,boss_index=176000,boss_grade=1)
        budget=loot_budget(started['boss_data'])
        self.db._load()
        resumed=self.send(self.client,82704,boss_index=176000,boss_grade=1)
        self.assertEqual(resumed['boss_data'],started['boss_data'])
        with patch.object(echo.random,'randrange',return_value=1):
            picked=echo._collect(started)
        self.assertEqual(sum(r['item_count'] for r in picked),6)
        self.assertTrue(all(r['item_index'] in shop100.WOUNDS for r in picked))
        too_many=[dict(item_index=int(i),item_count=count) for i,count in budget.items()]
        too_many[0]['item_count']+=1
        self.assert_rejected(self.client,82710,306,items_drop=too_many)
        result=self.send(self.client,82710,items_drop=picked)
        self.assertEqual(sum(i['get_item_count'] for i in result['total_remain_items']
                             if i['item_index'] in shop100.WOUNDS),6)
        self.assert_rejected(self.client,82710,9997,items_drop=picked)
