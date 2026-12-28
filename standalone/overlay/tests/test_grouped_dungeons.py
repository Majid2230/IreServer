"""Exercise the original three-room Android dungeon queue on disposable saves."""
from collections import Counter
import json
import os
from unittest.mock import patch

from test_server import EncryptedBMNet
from test_solo_dungeons import DATA, DUNGEONS, table


GROUPS = (215000, 215010, 215020)
KEY = 97400


class GroupedDungeons(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.quests = {(int(row["Index"]), int(row["QuestLevel"])): row
                      for row in table("Quest") if row["QuestType"] == "Dungeon"}
        cls.xp = {int(row["Level"]): int(row["Start_Exp"]) for row in table("Player")}
        levels = json.loads((DATA / "Android251_Spawners.json").read_text())["levels"]
        cls.rooms = {int(name): points for _, name, points in levels if name.isdecimal() and int(name) in DUNGEONS}

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()

    def player(self):
        return self.db.get_player("guest-A")

    def unlock(self, level=1, gems=0):
        with self.db.packet():
            self.player()["quests"]["cleared_map"]["20051:1"] = True
            self.player()["character_exp"] = self.xp[level]
            self.db.set_currency("guest-A", gem=gems, gold=0)

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")

    def prices(self):
        return {r["dungeon_index"]: (r["dungeon_try_count"], r["dungeon_remain_time"])
                for r in self.send(self.c, 82810)["dungeon_list"]}

    def start(self, index, grade=1, method="Gem"):
        return self.send(self.c, 82812, dungeon_index=index, dungeon_lev=grade, buy_type=method)

    def test_solo_catalog_gate_grade_and_single_charge(self):
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.assertCountEqual(self.prices(), DUNGEONS)
            self.assert_rejected(self.c, 82812, 401, dungeon_index=215000, dungeon_lev=1, buy_type="Gem")
        self.assertCountEqual(self.prices(), DUNGEONS + GROUPS)
        for group in GROUPS:
            self.assert_rejected(self.c, 82812, 403, dungeon_index=group, dungeon_lev=1, buy_type="Gem")
        self.unlock(level=63, gems=150)
        for grade in (1, 10, 12, 20, 21):
            self.assert_rejected(self.c, 82812, 401, dungeon_index=215010, dungeon_lev=grade, buy_type="Gem")
        self.assertEqual(self.start(215010, 11)["remain_gem"], 100)
        self.send(self.c, 82816, achieve_update_datas=[])
        self.assert_rejected(self.c, 82816, 9997)
        prices = self.prices()
        self.assertEqual(prices.pop(215010), (2, 3600))
        self.assertEqual(set(prices.values()), {(1, 0)})
        self.clock.return_value += 3599
        self.reload()
        self.assertEqual(self.prices()[215010], (2, 1))
        self.assertEqual(self.start(215010, 11)["remain_gem"], 0)
        self.send(self.c, 82816)
        self.assertEqual(self.prices()[215010], (3, 3600))
        self.clock.return_value += 3600
        self.assertEqual(self.prices()[215010], (1, 0))

    def test_all_three_queues_and_all_player_grades(self):
        self.send(self.c, 84105, guild_name="Solstice", emblem=1)
        grades = 23 if max(self.xp)==150 else (max(self.xp)-1)//6+1
        serial = self.db.add_item("guest-A", KEY, grades*3)["inven_sn"]
        keys, fame = grades*3, 0
        for group in GROUPS:
            scenes = [group + n for n in (1, 2, 3)]
            for grade in range(1, grades+1):
                self.unlock(level=6 * grade - 5 if grade<=20 else 121+10*(grade-21))
                reply = self.start(group, grade, "Item")
                keys -= 1
                self.assertEqual(reply["item_data"]["item_count"], keys)
                rooms = reply["dungeonData"]
                self.assertEqual([room["dungeon_index"] for room in rooms], scenes)
                self.assertEqual([room["dungeon_sn"] for room in rooms],
                                 [group * 100 + n for n in (1, 2, 3)])
                quest = self.quests[scenes[0], grade]
                for room, index in zip(rooms, scenes):
                    for key in ("EXP", "Gold", "Earn_GuildFame", "PrevIndex", "PrevLevel", "LimitTime", "ReviveLimit"):
                        self.assertEqual(self.quests[index, grade][key], quest[key])
                    for kind, field in (("MonsterSpawner", "monster_data"), ("ItemSpawner", "item_data"),
                                        ("BossSpawner", "boss_data")):
                        self.assertCountEqual([spawn["uid"] for spawn in room[field]],
                                              [p[2] for p in self.rooms[index] if p[1] == kind])
                self.assertEqual(len(rooms[1]["item_data"]), 2)
                self.assertEqual(len(rooms[2]["boss_data"]), 1)
                # DungeonMgr.NextDungeon sends no scene identifier and
                # does not award the first or second room independently.
                for _ in range(2):
                    self.send(self.c, 80903, update_datas=[])
                    self.assertEqual(self.player()["currency"]["gold"], 0)
                result = self.send(self.c, 82814, dungeon_index=group, dungeon_level=grade, quest=[True] * 3)
                self.assertEqual(result["clear_rank"], 2)
                self.assertEqual(result["reward_exp"], 2 * int(quest["EXP"]))
                self.assertEqual(result["reward_gold"], 4 * int(quest["Gold"]))
                self.assertEqual(result["remain_gold"], 4 * int(quest["Gold"]))
                fame += int(quest["Earn_GuildFame"])
        self.reload()
        self.assertNotIn(serial, self.inventory(self.c))
        self.assertEqual(self.send(self.c, 84103)["fame"], fame)
        self.assertEqual({i: value for i, value in self.prices().items() if value != (1, 0)},
                         {i: (grades+1, 3600) for i in GROUPS})

    def test_all_routes_match_amber_and_reinforcement_tiers(self):
        from QuestsHandlers.otherquests_handler import _build_dungeon_info
        for group in GROUPS:
            meta = dict(index=group, quest_indices=[group + n for n in (1, 2, 3)])
            for grade in range(1, 21):
                tier = int(grade >= 6) + int(grade >= 12)
                rooms = _build_dungeon_info(meta, grade)
                self.assertEqual(len(rooms), 3)
                for room in rooms:
                    idx = room["dungeon_index"]
                    names = {p[2]: p[4] for p in self.rooms[idx] if p[1] == "MonsterSpawner"}
                    amber = stones = 0
                    for mob in room["monster_data"]:
                        if names[mob["uid"]].startswith("[Boss]"):
                            self.assertEqual(len(mob["drop_items"]),1)
                            continue
                        self.assertLessEqual(len(mob["drop_items"]), 2)
                        for item in mob["drop_items"]:
                            k = item["item_index"]
                            self.assertIn(item["item_count"],(1,2,3))
                            if k in (97002+5*tier, 97102+5*tier):
                                self.assertEqual(item["item_type"], 301 if k < 97100 else 302)
                                stones += 1
                            else:
                                self.assertIn(k, range(97200, 97201+tier))
                                self.assertEqual(item["item_type"], 300)
                                amber += item["item_count"]
                    if idx % 10 != 3:
                        self.assertEqual(amber, 12 if idx%10==1 else 13)
                        self.assertTrue(4 <= stones <= 6)
                    else:
                        self.assertEqual(amber, 0)
                        self.assertEqual(stones,0)

    def test_amber_paid_once_and_composes_in_the_forge(self):
        from QuestsHandlers import scavenging, quests_bosscrack_handler
        self.unlock(gems=50)
        self.db.set_currency("guest-A", gold=5000)
        # Force a matching boss and guard roll. The linked Unity receipt
        # test covers both pickup orders and report retries.
        def amber_first(items):
            items.sort(key=lambda i: i != 97200)
        with patch.object(scavenging._dungeon, "randrange", return_value=50), patch.object(scavenging._materials, "randint", return_value=5), \
                patch("QuestsHandlers.quests_handler.random.shuffle", side_effect=amber_first), \
                patch.object(quests_bosscrack_handler, "_boss_pickup_count", return_value=1):
            start = self.start(215000)
        self.reload()
        with patch.object(scavenging, "dungeon_materials", side_effect=AssertionError):
            self.assertEqual(self.start(215000), start)
        rooms = start["dungeonData"]
        self.assertEqual(sum(d["item_count"]*(d["item_index"] == 97200) for room in rooms for m in room["monster_data"]
                             for d in m["drop_items"]), 25)
        self.assertEqual(rooms[-1]["boss_data"][0]["drop_items"][0]["item_index"], 97200)
        packet = dict(dungeon_index=215000, dungeon_level=1)
        # A further Lesser Amber is reserved for the optional third break.
        self.assertEqual(rooms[-1]["boss_data"][0]["parts3_item"]["item_index"], 97200)
        self.assert_rejected(self.c, 82814, 306, **packet, items_drop=[dict(item_index=97200, item_count=28)])
        result = self.send(self.c, 82814, **packet, items_drop=[dict(item_index=97200, item_count=11)])
        self.assert_rejected(self.c, 82814, 9997, **packet)
        slot, = result["get_items_drop"]
        self.assertEqual((slot["item_index"], slot["get_item_count"]), (97200, 11))
        self.reload()
        amber = self.inventory(self.c)[slot["inven_sn"]]
        made = self.send(self.c, 82325, compose_main=dict(amber, item_count=1),
                         compose_material=[dict(amber, item_count=9)])
        self.assertEqual((made["compose_result"]["item_index"], made["compose_result"]["item_count"]), (97201,1))
        self.assertEqual(self.inventory(self.c)[slot["inven_sn"]]["item_count"], 1)

    def test_late_pickups_recover_only_the_saved_boss_roll(self):
        self.db.add_item("guest-A", KEY, 15)
        def counts(slots, field):
            result = Counter()
            for slot in slots:
                result[slot["item_index"]] += slot[field]
            return result
        for group in GROUPS:
            # Force both the original and the restored weapon into this
            # fixture. Check none, some, and all pickups on paid resumes.
            for collected in range(4):
                self.unlock()
                def order(pool):
                    pool.sort(key=lambda idx: (idx not in (50200, 51200, 97352), idx))
                with patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count", return_value=3), \
                     patch("QuestsHandlers.scavenging._dungeon.randrange", return_value=0), \
                     patch("QuestsHandlers.quests_handler.random.shuffle", side_effect=order):
                    start = self.start(group, method="Item")
                self.reload()
                self.assertEqual(self.start(group, method="Item"), start)
                _, second, third = start["dungeonData"]
                roll = third["boss_data"][0]["drop_items"]
                self.assertEqual(len(roll), 3)
                if group==215010:
                    self.assertTrue({51200,97352} <= {v["item_index"] for v in roll})
                chest = second["item_data"][0]["drop_items"] if collected % 2 else []
                packet = dict(dungeon_index=group, dungeon_level=1)
                self.assert_rejected(self.c, 82814, 306, **packet,
                                     items_drop=[dict(roll[0],item_count=999)])
                win = self.send(self.c, 82814, **packet, items_drop=roll[:collected]+chest)
                self.assertEqual(counts(win["get_items_drop"], "get_item_count"),
                                 counts(roll+chest, "item_count"))
                self.reload()
                self.assert_rejected(self.c, 82814, 9997, **packet)
            self.unlock()
            self.start(group, method="Item")
            inventory = self.inventory(self.c)
            self.send(self.c, 82816)
            self.reload()
            self.assertEqual(self.inventory(self.c), inventory)
            self.assert_rejected(self.c, 82814, 9997, dungeon_index=group, dungeon_level=1)

    def test_combined_pickups_and_one_final_receipt(self):
        self.unlock(level=63, gems=50)
        reply = self.start(215000, 11)
        one, two, three = reply["dungeonData"]
        self.assertEqual(reply["remain_gem"], 0)
        self.clock.return_value += 1450
        self.send(self.c, 80903, update_datas=[])
        self.clock.return_value += 1400
        self.send(self.c, 80903, update_datas=[])
        self.clock.return_value += 1440
        boss, = three["boss_data"]
        materials = [d for room in (one, two, three) for m in room["monster_data"] for d in m["drop_items"]]
        self.assertGreaterEqual(sum(d["item_count"] for d in materials if d["item_index"] in (97200,97201)),25)
        for d in materials:
            k=d["item_index"]
            self.assertTrue(k in (97007,97107,97200,97201,97351) or
                            (56500<=k<=76515 and (k-56500)%5000 in (0,5,10,15)))
        loot = [*materials, two["item_data"][0]["drop_items"][0], *boss["drop_items"], boss["parts3_item"]]
        merged = Counter()
        for item in loot:
            merged[item["item_index"]] += item["item_count"]
        drops = [dict(item, item_count=merged[index])
                 for index, item in {item["item_index"]: item for item in loot}.items()]
        clear = dict(dungeon_index=215000, dungeon_level=11, items_drop=drops, quest=[True] * 3,
                     add_reward_exp=2, add_reward_gold=3, add_reward_bone=1)
        self.assert_rejected(self.c, 82814, 9997, quest_index=215003, dungeon_level=11)
        self.assert_rejected(self.c, 82814, 9997, dungeon_index=215000)
        for index in (215001, 215003, 215010):
            self.assert_rejected(self.c, 82814, 9997, **dict(clear, dungeon_index=index))
        self.assert_rejected(self.c, 82814, 9997, **dict(clear, dungeon_level=12))
        forged = drops + [dict(drops[0], item_count=999)]
        self.assert_rejected(self.c, 82814, 306, **dict(clear, items_drop=forged))
        result = self.send(self.c, 82814, **clear)
        self.assertEqual((result["reward_exp"], result["reward_gold"]), (10080, 23040))
        self.assertEqual((result["remain_exp"], result["remain_gold"]), (self.xp[63] + 10140, 23244))
        self.assertEqual(result["get_bone"], 0)
        awarded = Counter()
        for slot in result["get_items_drop"]:
            awarded[slot["item_index"]] += slot["get_item_count"]
        self.assertEqual(awarded, merged)
        self.reload()
        self.assert_rejected(self.c, 82814, 9997, **clear)
        inventory = self.inventory(self.c)
        for slot in result["get_items_drop"]:
            self.assertEqual(inventory[slot["inven_sn"]]["item_count"], slot["item_count"])

    def test_reopen_queue_with_no_key_after_revives_and_expiry(self):
        self.unlock(gems=180)
        self.db.add_item("guest-A", KEY, 1)
        revive = dict(use_type=305, trade_type=1)
        with patch.dict(os.environ, IRE_CAMPAIGN_GRACE_SECONDS="60"):
            paid = self.start(215020, method="Item")
            self.assertEqual(paid["item_data"]["item_count"], 0)
            self.assertEqual(self.player()["battle"]["expires"], self.clock.return_value + 3 * 1560)
            self.clock.return_value += 1490
            self.send(self.c, 80903, update_datas=[])
            self.assertEqual(self.send(self.c, 82818, **revive)["remain_gem"], 120)
            self.clock.return_value += 20
            self.assertEqual(self.send(self.c, 82818, **revive)["remain_gem"], 0)
            expiry = self.clock.return_value + 3 * 1560
            self.assertEqual(self.player()["battle"]["expires"], expiry)
            self.reload()
            self.clock.return_value += 500
            self.assertEqual(self.prices()[215020], (0, 0))
            self.assertEqual(self.start(215020), dict(paid, remain_gem=0))
            self.assertEqual(self.player()["battle"]["expires"], expiry)
            self.assertEqual(self.player()["dungeon_state"]["session"]["death_count"], 2)
            self.clock.return_value = expiry
            self.assert_rejected(self.c, 82814, 9997, dungeon_index=215020, dungeon_level=1)
            self.assert_rejected(self.c, 82812, 9997, dungeon_index=215020, dungeon_lev=1, buy_type="Gem")
            self.assertEqual(self.prices()[215020], (1, 0))

    def test_live_legacy_entry_converts_once_preserving_paid_room(self):
        self.unlock(level=63, gems=170)
        old = self.start(215012, 11)
        self.assertEqual(old["remain_gem"], 120)
        revive = dict(use_type=305, trade_type=1)
        self.assertEqual(self.send(self.c, 82818, **revive)["remain_count"], 9)
        old_expiry = self.player()["battle"]["expires"]
        self.clock.return_value += 480
        self.reload()
        self.assertEqual({k for k, v in self.prices().items() if v == (0, 0)}, {215012, 215010})
        self.assertEqual(self.start(215012, 11), dict(old, remain_gem=60))
        self.assertEqual(self.prices()[215010], (0, 0))
        upgraded = self.start(215010, 11)
        self.assertEqual(upgraded["remain_gem"], 60)
        self.assertEqual(upgraded["dungeonData"][1], old["dungeonData"][0])
        self.assertEqual(self.player()["battle"]["expires"], old_expiry + 3000)
        self.reload()
        self.assertEqual(self.start(215010, 11), upgraded)
        self.assertEqual(self.player()["battle"]["expires"], old_expiry + 3000)
        self.assertEqual({k for k, v in self.prices().items() if v == (0, 0)}, {215010})
        self.assert_rejected(self.c, 82814, 9997, dungeon_index=215012, dungeon_level=11)
        revived = self.send(self.c, 82818, **revive)
        self.assertEqual((revived["remain_gem"], revived["remain_count"]), (0, 8))
        pickup, = old["dungeonData"][0]["item_data"][0]["drop_items"]
        clear = dict(dungeon_index=215010, dungeon_level=11, items_drop=[pickup])
        result = self.send(self.c, 82814, **clear)
        self.assertEqual(result["get_items_drop"][0]["item_index"], pickup["item_index"])
        self.assertEqual(self.prices()[215010], (2, 3600))
        self.assert_rejected(self.c, 82812, 302, dungeon_index=215010, dungeon_lev=11, buy_type="Gem")

    def test_legacy_last_key_can_open_new_card_without_currency(self):
        self.unlock()
        serial = self.db.add_item("guest-A", KEY, 1)["inven_sn"]
        original = self.start(215003, method="Item")
        self.reload()
        self.assertNotIn(serial, self.inventory(self.c))
        self.assertEqual(self.prices()[215000], (0, 0))
        group = self.start(215000)
        self.assertEqual(group["dungeonData"][2], original["dungeonData"][0])
        self.assertEqual(group["item_data"], original["item_data"])
        self.assertEqual(group["remain_gem"], 0)
        self.send(self.c, 82816)
        self.reload()
        self.assertEqual(self.prices()[215000], (2, 3600))
        self.assertEqual(self.prices()[215003], (1, 0))
        self.assertNotIn(serial, self.inventory(self.c))

    def test_superseded_legacy_offer_never_charges_or_migrates(self):
        self.unlock(gems=100)
        self.start(215001)
        self.assertEqual(self.prices()[215000], (0, 0))
        self.send(self.c, 80407, quest_index=20000, quest_level=1)
        self.assert_rejected(self.c, 82812, 9997, dungeon_index=215000, dungeon_lev=1, buy_type="Gem")
        self.assertEqual(self.prices()[215000], (1, 0))
        self.assertEqual(self.start(215000)["remain_gem"], 0)
