"""New solo saves should not be over capacity by the second battle."""
from collections import Counter
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class SoloPickups(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.client = self.create()
        # Exercise the original boss and shard-only case without a rare patrol drop.
        self.enterContext(patch("QuestsHandlers.scavenging._patrol.randrange",
                                side_effect=lambda n: n - 1))

    def collect_all(self, index):
        req = dict(quest_index=index, quest_level=1)
        start = self.send(self.client, 80407, **req)
        self.db._load()
        self.assertEqual(start, self.send(self.client, 80407, **req))
        self.assertTrue(all(len(node["drop_items"]) == 1 for node in start["item_data"]))
        drops = Counter()
        for node in start["item_data"] + start["monster_data"]:
            for item in node["drop_items"]:
                drops[item["item_index"]] += item["item_count"]
        from expansion import world_rules
        seal = index in world_rules.SEALS
        award = self.db.get_player("guest-A")["quests"]["active"]["boss_drop"]
        materials = drops[97002] + drops[97102]
        self.assertEqual(sum(drops.values()) - materials, len(start["item_data"]) + int(not seal))
        self.assertEqual(materials > 0, not seal)
        pickups = [dict(item_index=k, item_count=v) for k, v in drops.items()]
        inflated = [dict(pickups[0], item_count=pickups[0]["item_count"] + 1)]
        self.assert_rejected(self.client, 80403, 306, items_drop=inflated)
        inventory = self.inventory(self.client)
        before = Counter()
        for slot in inventory.values():
            before[slot['item_index']] += slot['item_count']
        result = self.send(self.client, 80403, items_drop=pickups)
        if seal:
            drops[award] += 1
        after = Counter()
        for slot in self.inventory(self.client).values():
            after[slot['item_index']] += slot['item_count']
        self.assertFalse(drops - (after - before))
        self.assertEqual({x["item_index"]: x["item_count"] for x in result["get_items_drop"]}, drops)

    def test_all_collected_pickups_through_act_two_fit_the_first_tier(self):
        self.enterContext(patch("QuestsHandlers.scavenging.randrange", return_value=0))
        starting = len(self.inventory(self.client))
        for index in range(20001, 20015):
            self.collect_all(index)
            total = len(self.inventory(self.client))
            if index == 20002:
                # Ore can share a stack. Each pickup must still
                # contribute one item and no more than one inventory slot.
                self.assertGreater(total, starting)
                self.assertLessEqual(total, starting + 6)
            self.assertLess(total, self.db.get_player("guest-A")["inven_index"], index)

    def test_one_shared_stage_drop_and_only_ore_in_all_campaign_chests(self):
        self.enterContext(patch("QuestsHandlers.scavenging.randrange", return_value=0))
        from expansion import world_rules
        from QuestsHandlers.quests_handler import (quests, spawner_index, _campaign_loot,
                                                   _build_spawn_monsters_from_spawner_index)
        for index in range(20001, 20063):
            points = spawner_index.find_spawners_for_quest(index, None)
            bosses = {p["guid"] for p in points if p.get("name", "").startswith("[Boss]")}
            if index == 20050:
                bosses = {p["guid"] for p in points if p.get("parent", "").startswith("KeyMother")}
                self.assertEqual(len(bosses), 1)
            for level in range(1, 7):
                row = quests.get_exact(index, level)
                mobs = _build_spawn_monsters_from_spawner_index(row)
                boxes, roll = _campaign_loot(row, mobs, points)
                rolled=roll if level==6 else [roll]
                self.assertEqual(len(set(rolled)),2 if level==6 else 1)
                for code in rolled:self.assertIn(code, row["drop_items"])
                self.assertTrue(all(len(b["drop_items"]) == 1 for b in boxes))
                self.assertEqual({b["drop_items"][0]["item_index"] for b in boxes}, {96499 + level})
                won = [item for mob in mobs for item in mob["drop_items"]]
                if index in world_rules.SEALS:
                    self.assertEqual(won, [], (index, level))
                    continue
                won = [item for mob in mobs if mob["uid"] in bosses for item in mob["drop_items"]]
                self.assertCountEqual([d["item_index"] for d in won],rolled)
                self.assertEqual(won[0]["item_count"], 1)
                guards = {p["guid"] for p in points if p["type"] == "Monster"
                          and not p["name"].startswith("[Boss]") and not p["parent"].startswith("KeyMother")}
                count = 0
                for mob in mobs:
                    if mob["uid"] in guards:
                        self.assertLessEqual(len(mob["drop_items"]), 1)
                        for item in mob["drop_items"]:
                            count += 1
                            rank = (level - 1) // 2
                            ids = {base + 5 * slot for base in (97002,97102)
                                   for slot in (rank, level // 2)}
                            self.assertIn(item["item_index"], ids)
                            self.assertEqual(item["item_type"], 301 if item["item_index"] < 97100 else 302)
                            self.assertEqual(item["item_count"], 1)
                    elif mob["uid"] not in bosses:
                        self.assertEqual(mob["drop_items"], [], (index, level, mob["uid"]))
                self.assertEqual(count > 0, bool(guards))
                self.assertLessEqual(count, 4)

    def test_rank_a_campaign_weapons_disassemble_to_one_memory_ii(self):
        from expansion import vanilla_world, world_rules
        from QuestsHandlers import scavenging
        from QuestsHandlers.quests_handler import _items_index, quests, worldboss

        # NG+5 has every campaign A weapon. Keep the first stage for each,
        # including the shared Mortal Sword and Lance roll in 1-2.
        window = vanilla_world.installed(worldboss)
        self.enterContext(patch.dict(os.environ, IRE_ALTERNATE_CYCLE="1" if window else "0"))
        stages = range(20001, 20063)
        with self.db.packet():
            cleared = self.db.get_player("guest-A")["quests"]["cleared_map"]
            cleared["20063:5"] = True
            cleared.update({f"{index}:6": True for index in stages})
        sources = {}
        for index in stages:
            for item in quests.get_exact(index, 6)["drop_items"]:
                info = _items_index.info(item)
                if info["category"] == "Weapon" and int(info["grade"]) == 16:
                    sources.setdefault(item, index)
        self.assertEqual((sources[35015], sources[40015]), (20002, 20002))

        # Roll the first percentile of the A band, then select each eligible
        # weapon in turn without injecting any items into the inventory.
        self.enterContext(patch.object(scavenging, "randrange", return_value=65 if window else 95))
        before = sum(v["item_count"] for v in self.inventory(self.client).values() if v["item_index"] == 97751)
        for weapon, index in sources.items():
            with self.subTest(weapon=weapon, stage=index):
                def select(pool):
                    if weapon not in pool and not window:
                        self.assertTrue(all(_items_index.info(i)["category"]!="Weapon" for i in pool))
                        return pool[0]
                    self.assertIn(weapon, pool)
                    if index == 20002:
                        self.assertCountEqual(pool, [35015, 40015])
                    return weapon

                with patch.object(scavenging, "choice", select):
                    start = self.send(self.client, 80407, quest_index=index, quest_level=5 if window else 6)
                drops = [d for mob in start["monster_data"] for d in mob["drop_items"] if d["item_type"] not in (301, 302)]
                self.assertEqual(len(drops), (1 if window else 2)*int(index not in world_rules.SEALS))
                result = self.send(self.client, 80403, items_drop=drops)
                self.assertEqual(len(result["get_items_drop"]),1 if window else 2)
                drop, = [d for d in result["get_items_drop"] if d["item_index"]==weapon]
                self.assertEqual((drop["item_index"], drop["item_count"]), (weapon, 1))
                slot, = [v for v in self.inventory(self.client).values() if v["item_index"] == weapon]
                memory, = self.send(self.client, 82321, items=[slot])["items_get"]
                self.assertEqual((memory["item_index"], memory["get_item_count"]), (97751, 1))
        inventory = self.inventory(self.client)
        self.assertEqual(sum(v["item_count"] for v in inventory.values() if v["item_index"] == 97751),
                         before + len(sources))

    def test_picked_shards_stack_reload_and_reinforce_the_correct_slot(self):
        from QuestsHandlers import scavenging
        self.db.set_currency("guest-A", gold=10000)
        req = dict(quest_index=20001, quest_level=1)
        with patch.object(scavenging, "randrange", return_value=99), \
                patch.object(scavenging._materials, "choice", side_effect=[97002,97102] * 2):
            battle = self.send(self.client, 80407, **req)
        self.assertCountEqual([d["item_index"] for mob in battle["monster_data"] for d in mob["drop_items"]],
                              [97002,97102] * 2)
        self.db._load()
        with patch.object(scavenging, "campaign_materials", side_effect=AssertionError):
            self.assertEqual(self.send(self.client, 80407, **req), battle)
        self.assert_rejected(self.client, 80403, 306, items_drop=[dict(item_index=97002, item_count=3)])
        picked = [dict(item_index=97002, item_count=2), dict(item_index=97102, item_count=1)]
        self.send(self.client, 80403, items_drop=picked)
        self.assert_rejected(self.client, 80403, 9997, items_drop=picked)
        self.db._load()
        for index, count, target in [(97002,2,45000),(97102,1,55000)]:
            inv = self.inventory(self.client)
            stone, = [s for s in inv.values() if s["item_index"] == index]
            self.assertEqual(stone["item_count"], count)
            slot = next(s for s in inv.values() if s["item_index"] == target)
            result = self.send(self.client, 80211, ugr_stone=[dict(stone, item_count=1)],
                               inven_sn=slot["inven_sn"], item_index=target, level_point=0)
            piece = result["upgrade_item"]
            self.assertTrue(piece["item_index"] != target or piece["item_exp"] > 0)
            self.assertEqual(result["remain_stone"][0]["item_count"], count - 1)

    def test_old_active_roll_remains_collectible_after_update(self):
        req = dict(quest_index=20001, quest_level=1)
        with patch.dict(os.environ, IRE_SOLO="0"):
            original = self.send(self.client, 80407, **req)
        self.db._load()
        resumed = self.send(self.client, 80407, **req)
        self.assertEqual(resumed["monster_data"], original["monster_data"])
        self.assertEqual(resumed["item_data"], original["item_data"])
        result = self.send(self.client, 80403, items_drop=[dict(item_index=30000, item_count=8)])
        self.assertEqual(len(result["total_remain_items"]), 8)
        self.assert_rejected(self.client, 80403, 9997)

    def test_boss_drop_survives_a_delayed_pickup_once_only_on_wins(self):
        from QuestsHandlers import scavenging

        req = dict(quest_index=20001, quest_level=1)
        for outcome in ("missed", "collected", "failed"):
            with patch.object(scavenging, "randrange", return_value=60) as draw:
                stage = self.send(self.client, 80407, **req)
                draw.assert_called_once_with(100)
            item, = [drop for a in stage["monster_data"] for drop in a["drop_items"] if drop["item_type"] not in (301, 302)]
            self.assertIn(item["item_index"], (30005, 45005))
            self.db._load()
            with patch.object(scavenging, "randrange", side_effect=AssertionError):
                self.assertEqual(stage, self.send(self.client, 80407, **req))
            self.assert_rejected(self.client, 80403, 306, items_drop=[item, item])
            before = self.inventory(self.client)
            if outcome == "failed":
                self.send(self.client, 80405)
                self.assertEqual(before, self.inventory(self.client))
            else:
                picked = [item] if outcome == "collected" else []
                result = self.send(self.client, 80403, items_drop=picked)
                self.assertEqual(result["get_items_drop"], [item])
                gained = [slot for sn, slot in self.inventory(self.client).items() if sn not in before]
                self.assertEqual(sum(v["item_index"] == item["item_index"] for v in gained), 1)
                self.assertFalse(any(v["item_index"] == 96500 for v in gained))
            self.assert_rejected(self.client, 80403, 9997, items_drop=[item])

    def test_respawning_guards_pay_only_on_victory_across_all_nine_seal_stages(self):
        from expansion import world_rules
        from QuestsHandlers import scavenging
        from QuestsHandlers.quests_handler import quests

        with self.db.packet():
            cleared = self.db.get_player("guest-A")["quests"]["cleared_map"]
            cleared.update({f"{i}:1": True for i in range(20001, 20063)})
        self.assertEqual(len(world_rules.SEALS), 9)
        for index in world_rules.SEALS:
            req = dict(quest_index=index, quest_level=1)
            for percentile in (0, 60, 99):
                with self.subTest(index=index, percentile=percentile):
                    with patch.object(scavenging, "randrange", return_value=percentile) as draw:
                        start = self.send(self.client, 80407, **req)
                        self.assertTrue(start["object_data"])
                        self.assertFalse(any(m["drop_items"] for m in start["monster_data"]))
                        self.db._load()
                        self.assertEqual(self.send(self.client, 80407, **req), start)
                        draw.assert_called_once_with(100)
                    active = self.db.get_player("guest-A")["quests"]["active"]
                    self.assertEqual(active["loot"], {"96500": len(start["item_data"])})
                    prize = active.get("boss_drop")
                    if percentile < 70:
                        self.assertIn(prize, quests.get_exact(index, 1)["drop_items"])
                        # A guard kill cannot also be reported as a pickup.
                        for count in (1, 10):
                            self.assert_rejected(self.client, 80403, 306,
                                                 items_drop=[dict(item_index=prize, item_count=count)])
                    else:
                        self.assertIsNone(prize)
                    ore = [dict(item_index=96500, item_count=1)] if percentile == 60 else []
                    with patch.object(scavenging, "randrange", side_effect=AssertionError):
                        result = self.send(self.client, 80403, items_drop=ore)
                    expected = ([96500] if ore else []) + ([prize] if prize else [])
                    self.assertCountEqual([(i["item_index"], i["item_count"]) for i in result["get_items_drop"]],
                                          [(i, 1) for i in expected])
                    self.assert_rejected(self.client, 80403, 9997, **req)

    def test_seal_defeat_and_discovery_do_not_duplicate_the_clear_roll(self):
        from QuestsHandlers import scavenging, discovery
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20011:1"] = True
        req = dict(quest_index=20012, quest_level=1)
        with patch.object(scavenging, "randrange", return_value=0):
            before = self.inventory(self.client)
            self.send(self.client, 80407, **req)
            self.send(self.client, 80405, **req)
            self.assertEqual(self.inventory(self.client), before)
            self.assert_rejected(self.client, 80403, 9997, **req)
            self.send(self.client, 80407, **req)
        with patch.object(discovery, "randrange", return_value=0), \
                patch.object(discovery, "randint", return_value=1), \
                patch.object(discovery, "choice", side_effect=lambda pool: pool[pool.index(40494)]):
            result = self.send(self.client, 80403, add_reward_item=100)
        self.assertEqual([x["item_index"] for x in result["get_items_drop"]], [40494])
        self.assertEqual([x["item_index"] for x in result["get_quest_Items"]], [40494])
        self.assert_rejected(self.client, 80403, 9997, **req)

    def test_skip_packet_is_rejected_and_normal_flags_only_clear_the_current_stage(self):
        req = dict(quest_index=20001, quest_level=1)
        start = self.send(self.client, 80407, **req)
        # Previously valid pause action for the first two stages.
        bits = (0xB5 << 5) | (1 << 13) | (1 << 19) | (2 << 22) | (2 << 26)
        self.assert_rejected(self.client, 80403, 403, quest=[bool(bits & 1 << i) for i in range(32)])
        self.assertEqual(start, self.send(self.client, 80407, **req))
        self.send(self.client, 80403, quest=[False] * 5)
        self.db._load()
        cleared = self.db.get_player("guest-A")["quests"]["cleared_map"]
        self.assertTrue(cleared["20001:1"])
        self.assertNotIn("20002:1", cleared)
        self.assert_rejected(self.client, 80407, 403, quest_index=20003, quest_level=1)

    def test_replay_matches_quest_guide_before_adding_objective_bonuses(self):
        # At level 4 Awakening (recommended 1) pays full value. The first
        # overlevel reduction applies on the next run, after reaching level 5.
        from player_db import _level_starts
        for earned, level, xp, gold, bonus_xp, bonus_gold in (
                (39, 4, 10, 164, 2, 12), (44, 5, 8, 152, 2, 8), (_level_starts()[62], 63, 2, 32, 0, 0)):
            with self.subTest(level=level):
                with self.db.packet():
                    self.db.get_player("guest-A")["character_exp"] = earned
                before = self.profile(self.client)
                self.assertEqual(before["character_level"], level)
                self.send(self.client, 80407, quest_index=20001, quest_level=1)
                result = self.send(self.client, 80403, quest=[True, True, False],
                                   add_reward_exp=100, add_reward_gold=25)
                self.assertEqual((result["reward_exp"], result["reward_gold"]), (xp, gold))
                self.assertEqual(result["remain_exp"], earned + xp + bonus_xp)
                self.assertEqual(result["remain_gold"], before["character_gold"] + gold + bonus_gold)
                self.db._load()
                self.assertEqual(self.profile(self.client)["character_exp"], result["remain_exp"])
