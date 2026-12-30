"""One saved roll per Rift boss, separate from parts and clear rewards."""
from collections import Counter
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class BossPickupCounts(EncryptedBMNet):
    def test_every_percentile_and_exact_probability(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses

        for boosted, odds in ((True, (40, 45, 15)), (False, (60, 30, 10))):
            with patch.object(bosses.random, "randrange", side_effect=range(100)) as draw:
                counts = [bosses._boss_pickup_count(world_or_rift=boosted) for _ in range(100)]
            one, two, three = odds
            self.assertEqual(counts, [3] * three + [2] * two + [1] * one)
            self.assertEqual(draw.call_count, 100)
            self.assertTrue(all(call.args == (100,) for call in draw.call_args_list))

    def check_room(self, quest, index, level):
        from QuestsHandlers import quests_bosscrack_handler as bosses
        from QuestsHandlers.encounters import loot_budget, valid_pickups
        from expansion import gear, returns

        parts = None
        for expected in (1, 2, 3):
            with self.subTest(index=index, level=level, expected=expected):
                with patch.object(bosses, "_boss_pickup_count", return_value=expected) as draw:
                    actors = bosses._build_boss_spawn_data(quest, index, level)
                    count = len(actors) if quest["quest_type"] == "TimeSpaceCrack" else 1
                    self.assertEqual(draw.call_count, count)
                    self.assertTrue(all(c.kwargs == {"world_or_rift":True} for c in draw.call_args_list))
                    if quest["quest_type"] == "TimeSpaceCrack":
                        self.assertEqual([len(a["drop_items"]) for a in actors], [expected]*count)
                        self.assertNotIn(96200, quest["drop_items"])
                drops = [item for actor in actors for item in actor["drop_items"]]
                self.assertEqual(len(drops), expected * count)
                self.assertTrue(all(i["item_index"] in quest["drop_items"]
                                    for i in drops))
                if index in (176050, 176060, 176070):
                    first = next(i for i in quest["drop_items"] if 3100000 <= i < 3100300)
                    self.assertEqual(drops[0]["item_index"], first)
                if index == returns.KERR:
                    self.assertEqual([i["item_index"] for i in drops], [gear.SEAL] * expected)
                current = [actor[f"parts{n}_item"] for actor in actors for n in (1, 2, 3)]
                if parts is None:
                    parts = current
                self.assertEqual(current, parts)
                collected = drops + [p for p in parts if p["item_index"]]
                for item in collected:
                    wound = quest["quest_type"] == "WorldBoss" and 98760 <= item["item_index"] <= 98763
                    self.assertEqual(item["item_count"], 2 if wound else 1)
                allowed = loot_budget(actors)
                self.assertTrue(valid_pickups(allowed, collected))
                self.assertFalse(valid_pickups(allowed, collected + [drops[0]]))

    def test_all_world_boss_grades_and_bonus_days(self):
        from QuestsHandlers.quests_bosscrack_handler import worldboss
        from QuestsHandlers.quests_handler import quests

        self.assertTrue(worldboss.by_grade)
        for (index, level), rule in worldboss.by_grade.items():
            quest = quests.get_exact(index, level)
            self.check_room(quest, index, level)
            if rule["bonus_drop_items"]:
                timed = dict(quest, drop_items=rule["bonus_drop_items"])
                self.check_room(timed, index, level)

    def test_all_openable_rifts_including_multi_actor_rooms(self):
        from QuestsHandlers.quests_bosscrack_handler import cracks, timespace_quests

        self.assertTrue(cracks.by_index)
        for index in cracks.by_index:
            self.check_room(timespace_quests.get(index, 1), index, 1)

    def test_only_final_dungeon_boss_gets_multi_equipment_roll(self):
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        from QuestsHandlers import quests_bosscrack_handler as bosses
        from QuestsHandlers.otherquests_handler import _build_dungeon_info

        for group in (215000, 215010, 215020):
            meta = dict(index=group, quest_indices=[group + n for n in (1, 2, 3)])
            for count in (1, 2, 3):
                with patch.object(bosses, "_boss_pickup_count", return_value=count) as draw:
                    rooms = _build_dungeon_info(meta, 1)
                    draw.assert_called_once_with(world_or_rift=False)
                self.assertEqual(len(rooms), 3)
                actor, = rooms[-1]["boss_data"]
                self.assertEqual(len(actor["drop_items"]), count)
                for room in rooms:
                    for spawn in room["monster_data"]:
                        self.assertLessEqual(len(spawn["drop_items"]), 2)
                        for drop in spawn["drop_items"]:
                            k=drop["item_index"]
                            self.assertTrue(k in (97002,97102,97200,97351,97353) or
                                            (56500<=k<=76515 and (k-56500)%5000 in (0,5,10,15)))
                    for spawn in room["item_data"]:
                        self.assertEqual(len(spawn["drop_items"]), 1)

    def test_one_pickup_keeps_weapon_odds_without_a_second_draw(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses
        from expansion import gear

        # Mixed weapon + armor profile. The roll that selects weapon or armor
        # is independent of the count, and a missed weapon cannot reappear.
        quest = bosses.timespace_quests.get(175303, 1)
        if not quest:
            self.skipTest("Generate the expansion catalogs first")
        types = Counter()
        for roll in range(100):
            with patch.object(bosses.random, "randrange", side_effect=[roll, 99, 99, 99]):
                actor, = bosses._build_boss_spawn_data(quest, 175303, 1)
            drop, = actor["drop_items"]
            self.assertIn(drop["item_index"], gear.main_gear(4, 3))
            types[drop["item_type"] in range(7)] += 1
        self.assertEqual(types, {True: 30, False: 70})

    def test_saved_single_drop_cannot_be_rerolled_or_overclaimed(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses

        client = self.create()
        req = dict(boss_index=176000, boss_grade=1)
        with patch.object(bosses, "_boss_pickup_count", return_value=1) as draw:
            start = self.send(client, 82704, **req)
            draw.assert_called_once_with(world_or_rift=True)
        self.db._load()
        with patch.object(bosses, "_boss_pickup_count", return_value=3) as draw:
            self.assertEqual(self.send(client, 82704, **req), start)
            draw.assert_not_called()
        actor, = start["boss_data"]
        drop, = actor["drop_items"]
        collected = [drop] + [actor[f"parts{n}_item"] for n in (1, 2, 3)]
        self.assert_rejected(client, 82710, 306, items_drop=collected + [drop])
        result = self.send(client, 82710, items_drop=collected)
        self.assertEqual(result["get_items_drop"], collected)


    def test_mixed_actor_rolls_and_family_ownership(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses
        from QuestsHandlers.quests_handler import _items_index
        from expansion import gear

        # Independently check every weapon, suit and material against
        # the owning actor. Neutral boxes and depth materials are shared.
        pale = {j+k for j in (39150,56300,61300,66300,71300,76300) for k in (5,10)}
        king = {38992,39002,39055,39060,97309} | {
            j+k for j in (56400,61400,66400,71400,76400) for k in (5,10)}
        uniform = lambda bases: {n+v for n in (800000,900000) for v in bases}
        sunken = uniform((56515,61515,66515,71515,76515)) | {97351}
        family = lambda d,p,part:set(gear.main_gear(d,p)) | {part}
        rooms = {
            175103:{179034:pale,179033:king},
            175305:{183505:family(4,5,97300),183506:family(4,6,97303),183507:family(4,7,97306)},
            175405:{183591:uniform((39165,56315,61315,66315,71315,76315)),
                    183525:family(5,5,97309),183526:family(5,6,97312)},
            175412:{183532:family(5,12,97350),183592:sunken,183593:sunken},
            175502:{181012:{3044416,3044421,3044456,3044461,3044496,3044501,3160022},
                    181018:{3044536,3044541,3044576,3044581,3160022}},
            175508:{183590:{3145656,3145696,3145896,3145936,3160032},
                    183548:{3145616,3145736,3145776,3145816,3145856,3160032}},
        }
        neutral = {98950,98951,98952,98953,98960,98961,98962,98963,98970,98971,98972,98973,
                   3090041,3090050,3090051,3090060}
        for card, owners in rooms.items():
            quest = bosses.timespace_quests.get(card,1)
            self.assertEqual(set(quest["drop_items"])-neutral, set.union(*owners.values()),card)
            seen = {actor:set() for actor in owners}
            for n in range(36):
                def rotate(items):
                    if items:
                        k=n%len(items)
                        items[:]=items[k:]+items[:k]
                def choose(pool):
                    return pool[n%len(pool)]
                # Cover all three counts, both tiers, weapon success and miss.
                counts = [1,3,2][:len(owners)] if n==0 else [3]*len(owners)
                with patch.object(bosses,"_boss_pickup_count",side_effect=counts), \
                     patch("random.shuffle",side_effect=rotate), patch("random.choice",side_effect=choose), \
                     patch("random.randrange",return_value=(0 if n<18 else 99)):
                    actors = bosses._build_boss_spawn_data(quest, card, 1)
                self.assertEqual(set(owners),{a["index"] for a in actors})
                self.assertEqual(counts,[len(a["drop_items"]) for a in actors])
                for a in actors:
                    ids={i["item_index"] for i in a["drop_items"]}
                    self.assertTrue(ids <= owners[a["index"]]|neutral, (card,a["index"],ids))
                    seen[a["index"]].update(ids)
            for actor,pool in seen.items():
                self.assertTrue(any(_items_index.info(i)["category"] in ("Weapon","Armor") for i in pool),
                                (card,actor,pool))

    def test_pale_and_lyrius_recover_missed_pickups_only_on_clear(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        c=self.create()
        self.db.set_currency("guest-A",gem=3000)
        def shards():
            return sum(s["item_count"] for s in self.db.get_player("guest-A")["inventory"]
                       if s["item_index"]==96200)
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20063:4"]=True
        self.db.add_item("guest-A",96200,998)
        req=dict(crack_index=175103,crack_level=1)
        for win_number,order in enumerate(((),(0,),(1,),(0,1),(1,0)),1):
            before=shards()
            self.send(c,82005,crack_index=175103,is_gem=True)
            self.send(c,82009,**req)
            self.send(c,82013)
            self.assertEqual(shards(),before)
            self.assert_rejected(c,82015,9997)
            with patch.object(bosses,"_boss_pickup_count",side_effect=[1,1]), \
                    patch("random.shuffle"), patch("random.choice",side_effect=lambda pool:pool[0]):
                start=self.send(c,82009,**req)
            drops=[b["drop_items"][0] for b in start["boss_data"]]
            self.assertEqual([d["item_index"] for d in drops],[39155,38992])
            self.db._load()
            self.assertEqual(self.send(c,82009,**req)["boss_data"],start["boss_data"])
            self.assert_rejected(c,82015,306,items_drop=[dict(item_index=96200,item_count=1)])
            self.assert_rejected(c,82015,306,items_drop=drops+[drops[0]])
            # Exercise the independent Klaus roll alongside the fifth-win Amber.
            with patch("expansion.rifts.randrange", return_value=4 if win_number==5 else 5), \
                    patch("expansion.rifts.choice", side_effect=lambda pool:pool[-1]):
                win=self.send(c,82015,items_drop=[drops[n] for n in order])
            self.assertCountEqual(win["get_items_drop"],drops)
            self.assertEqual([(x["item_index"],x["item_count"]) for x in win["get_quest_Items"]],
                             ([(97202,1),(97601,1)] if win_number==5 else [])+[(96200,5)])
            self.assertEqual(shards(),before+5)
            self.assertEqual(sum(i["get_item_count"] for i in win["total_remain_items"]
                                 if i["item_index"]==96200),5)
            self.assert_rejected(c,82015,9997,items_drop=drops)
            self.db._load()
            self.assertEqual(shards(),before+5)
