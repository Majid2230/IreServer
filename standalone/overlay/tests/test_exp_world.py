"""Play the expanded solo routes using encrypted Android-251 requests.

Catalog-independent tests still run on a checkout before the table bake.
The integration tests run against the generated CSVs and a disposable save.
"""
import csv
import json
import os
import unittest
from collections import Counter
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet
from expansion import vanilla_world, world, world_rules


def rows(name):
    with (ROOT / "DB_Data" / ("SystemData_" + name + ".csv")).open(
            encoding="utf-8-sig", newline="") as src:
        yield from csv.DictReader(src)


class WorldAuthoring(unittest.TestCase):
    def test_complete_rosters(self):
        monsters = {int(row["Index"]): row for row in rows("Monster")}
        self.assertEqual(len(world.ROSTER), 63)
        self.assertEqual(len(world.HUNTS), 12)
        for n, roster in enumerate(world.ROSTER, 1):
            self.assertIn(len(roster), (3, 4, 5))
            for template in roster:
                self.assertIn(template, monsters)
        levels = [int(monsters[k]["Level"]) for k, _, _ in world.HUNTS]
        self.assertEqual(sorted(set(levels)), levels)
        self.assertEqual(len(set(world_rules.RIFT_WEAPONS)), len(world_rules.RIFT_WEAPONS))
        self.assertEqual(len(set(world_rules.RIFT_ARMOR)), len(world_rules.RIFT_ARMOR))
        self.assertFalse(set(world_rules.RIFT_WEAPONS).intersection(world_rules.RIFT_ARMOR))


class WorldRoutes(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        cls.quests = {(int(row["Index"]), int(row["QuestLevel"])): row for row in rows("Quest")}
        if (20001, 6) not in cls.quests:
            raise unittest.SkipTest("Build the expanded catalog before running the new routes")
        cls.window = (176000, 57) in cls.quests
        cls.sixth = 5 if cls.window else 6
        cls.monsters = {int(row["Index"]): row for row in rows("Monster")}
        cls.grade_rows = [row for row in rows("WorldBoss") if int(row["Index"]) in world_rules.GATES]
        source = json.loads((ROOT / "DB_Data/Android251_Spawners.json").read_text())
        cls.points = {name: entries for _, name, entries in source["levels"]}
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.enterContext(patch.dict(os.environ, IRE_ALTERNATE_CYCLE="1" if self.window else "0"))
        self.c = self.create()

    def mark(self, index, level):
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"][f"{index}:{level}"] = True

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")

    def test_story_ending_roles_all_cycles(self):
        for level in range(1, 7):
            self.mark(20062, level)
            if self.window:
                os.environ["IRE_ALTERNATE_CYCLE"] = "1" if level == 6 else "0"
            start = self.send(self.c, 80407, quest_index=20063, quest_level=min(level,self.sixth))
            actors = {r["uid"]: r["index"] for r in start["monster_data"]}
            self.assertEqual(actors[world_rules.DRAKO], 179110 + min(4, level - 1))
            self.assertEqual(actors[world_rules.KERR],
                             19650 + 5*(level-1) if level < 6 else world_rules.campaign_id(20063, 4))
            self.assertTrue(all(actor in self.monsters for actor in actors.values()))
            self.send(self.c, 80405)

    def test_ng5_chapter_packages(self):
        packages = {}
        for row in rows("Package"):
            packages.setdefault(int(row["Index"]), []).append((int(row["ItemIndex"]), int(row["RewardAmount"])))
        ends = (20005, 20014, 20025, 20039, 20050, 20057, 20063)
        for i in range(20001, 20064):
            reward = int(self.quests[i, 6]["FirstClearReward"])
            if i not in ends:
                self.assertEqual(reward, int(self.quests[i, 5]["FirstClearReward"]))
                continue
            chapter = ends.index(i)
            self.assertEqual(reward, 135500 + 5 * chapter)
            self.assertEqual(int(self.quests[i, 5]["FirstClearReward"]), 135400 + 5 * chapter)
            if i == 20063:
                self.assertEqual(packages[reward], [(163075, 2), (163175, 2), (97203, 30)])
                continue
            box = (163025, 163125, 163225, 163325, 163025, 163125)[chapter]
            count = (1, 1, 1, 3, 2, 2)[chapter]
            shards = (12, 14, 17, 20, 23, 26)[chapter]
            expected = [(box, 2*count), (97027, 2*shards), (97127, 2*shards)]
            self.assertEqual(packages[reward], expected)
            self.mark(i - 1, 6)
            for prizes in (expected, []):
                self.send(self.c, 80407, quest_index=i, quest_level=self.sixth)
                win = self.send(self.c, 80403)
                self.assertEqual([(r["item_index"], r["item_count"]) for r in win["get_first_clear_item"]], prizes)

    def test_sixth_campaign_and_one_time_pair(self):
        begin = dict(quest_index=20001, quest_level=self.sixth)
        self.assert_rejected(self.c, 80407, 403, **begin)
        self.mark(20063, 5)
        self.assert_rejected(self.c, 80407, 403, quest_index=20002, quest_level=self.sixth)
        self.send(self.c, 80407, **begin)
        self.send(self.c, 80405)
        self.assert_rejected(self.c, 80403, 9997)
        for index in range(20001, 20064):
            with self.subTest(quest=index):
                req = dict(quest_index=index, quest_level=self.sixth)
                start = self.send(self.c, 80407, **req)
                self.assertTrue(start["monster_data"])
                allowed = set(map(int, self.quests[index, 6]["Monsters"].split(","))) - {0}
                for entry in start["monster_data"]:
                    self.assertIn(entry["index"], allowed)
                    self.assertIn(entry["index"], self.monsters)
                if index in world_rules.SEALS:
                    self.assertEqual(len(start["object_data"]), 3)
                    for entry in start["object_data"]:
                        self.assertEqual(entry["index"], world_rules.campaign_id(index, 9))
                        self.assertEqual(self.monsters[entry["index"]]["Group"], "SealStone")
                else:
                    self.assertEqual(start["object_data"], [])
                if index == 20063:
                    self.reload()
                    self.assertEqual(self.send(self.c, 80407, **req), start)
                win = self.send(self.c, 80403, quest=[True] * 3)
                self.assertTrue(win["is_new_clear"])
                self.assertEqual((win["quest_index"], win["quest_level"]), (index, self.sixth))
        weapon, weapon2, armor, armor2, amber = win["get_first_clear_item"]
        self.assertEqual((amber["item_index"], amber["item_count"]), (97203, 30))
        self.assertIn(weapon["item_index"], world_rules.RIFT_WEAPONS)
        self.assertIn(armor["item_index"], world_rules.RIFT_ARMOR)
        self.assertEqual([r["item_count"] for r in [weapon, weapon2, armor, armor2]], [1, 1, 1, 1])
        self.assertIn(weapon2["item_index"], world_rules.RIFT_WEAPONS)
        self.assertIn(armor2["item_index"], world_rules.RIFT_ARMOR)
        self.assertNotEqual(weapon["item_index"], weapon2["item_index"])
        self.assertNotEqual(armor["item_index"], armor2["item_index"])
        self.assert_rejected(self.c, 80403, 9997)
        self.reload()
        saved = [r["item_index"] for r in self.inventory(self.c).values()]
        self.assertIn(weapon["item_index"], saved)
        self.assertIn(armor["item_index"], saved)
        self.assertIn(weapon2["item_index"], saved)
        self.assertIn(armor2["item_index"], saved)
        self.assertNotIn(163075, saved)
        self.assertNotIn(163175, saved)
        self.assertEqual(sum(r["item_count"] for r in self.inventory(self.c).values()
                             if r["item_index"] == 97203), 30)
        self.send(self.c, 80407, quest_index=20063, quest_level=self.sixth)
        repeat = self.send(self.c, 80403)
        self.assertFalse(repeat["is_new_clear"])
        self.assertEqual(repeat["get_first_clear_item"], [])
        self.assertCountEqual([r["item_index"] for r in self.inventory(self.c).values()], saved)

    def test_gates_and_paid_retries(self):
        if self.window:
            return self.assert_legacy_promotion()
        self.db.set_currency("guest-A", bone=5000)
        for index in world_rules.GATES:
            self.assert_rejected(self.c, 82704, 403, boss_index=index, boss_grade=1)
        unlocked = set()
        for index in (176080, 176050, 176060, 176070):
            self.mark(*world_rules.GATES[index])
            unlocked.add(index)
            tasks = {t["index"] for t in self.send(self.c, 82501)["boss"]}
            self.assertEqual(tasks.intersection(world_rules.GATES), unlocked)
            req = dict(boss_index=index, boss_grade=1)
            play = self.send(self.c, 82704, **req)
            self.reload()
            self.assertEqual(self.send(self.c, 82704, **req), play)
            self.send(self.c, 82708)
            self.assert_rejected(self.c, 82710, 9997)
            again = self.send(self.c, 82704, **req)
            self.assertLess(again["remain_bone"], play["remain_bone"])
            self.assertFalse(again["is_first_try"])
            self.send(self.c, 82708)

    def test_all_new_grades_loot_and_repeat_access(self):
        from expansion import gear, rifts
        if self.window:
            return self.assert_legacy_routes()
        self.mark(20063, 5)
        self.db.set_currency("guest-A", bone=50000, gem=0)
        self.assertEqual(Counter(int(row["Index"]) for row in self.grade_rows),
                         {176050: 15, 176060: 15, 176070: 15, 176080: 12})
        covered = set()
        for row in self.grade_rows:
            index, grade = int(row["Index"]), int(row["BossGrade"])
            quest = self.quests[index, grade]
            room = self.points[str(world_rules.SCENES[index])]
            uid, = [entry[2] for entry in room if entry[1] == "BossSpawner"]
            last = (index, grade+1) not in self.quests
            count = int(row["LevelUpClearCount"])
            self.assertEqual(count, 1 if index == 176080 and not last else 3)
            req = dict(boss_index=index, boss_grade=grade)
            for turn in range(count):
                stage = self.send(self.c, 82704, **req)
                actor, = stage["boss_data"]
                self.assertEqual(actor["uid"], uid)
                self.assertEqual(actor["index"], int(quest["Monsters"].split(",")[0]))
                self.assertEqual(self.monsters[actor["index"]]["Level"], row["BossLevel"])
                picks = [actor["parts%d_item" % k] for k in (1, 2, 3)]
                prizes = [r["item_index"] for r in picks]
                self.assertTrue(all(prizes))
                if index != 176080:
                    depth = 4 + (grade-1)//5
                    self.assertEqual(prizes[:2], list(gear.mats(depth)))
                    tokens = [rifts.offering(depth, k) for k in range(5)]
                    self.assertIn(prizes[-1], tokens)
                    covered.add(prizes[-1])
                result = self.send(self.c, 82710, items_drop=picks)
                self.assertEqual(result["get_items_drop"], picks)
                self.assertEqual(result["boss_level"], grade)
                advance = turn == count-1 and not last
                self.assertEqual((result["ClearCount"], result["level_up_type"]),
                                 (0, 2) if advance else (turn+1, 0))
            if last:
                self.assert_rejected(self.c, 82704, 403, **req)
                self.reload()
                self.assertEqual(self.send(self.c, 82702, boss_index=index)["boss_grade"], grade-1)
                self.send(self.c, 82704, boss_index=index, boss_grade=grade-1)
                self.send(self.c, 82708)
        self.assertEqual(covered, {rifts.offering(d,p) for p in range(5) for d in (4,5,6)})
        posts = [p for p in self.send(self.c, 80701)["post_list"] if p["post_type"] == 150]
        self.assertEqual(Counter(p["attach_item_count"] for p in posts), {50: 11, 200: 42})

    def assert_legacy_routes(self):
        # All 197 rows are fought in SoloBossProgression, including every
        # original grade. Check all gear and token windows on the merged path.
        from expansion import gear, rifts
        from QuestsHandlers.quests_handler import worldboss
        from QuestsHandlers.quests_bosscrack_handler import _build_boss_spawn_data
        from QuestsHandlers.quests_handler import quests
        self.assertEqual(Counter(i for i, _ in worldboss.by_grade), vanilla_world.TOTAL)
        seen = set()
        for i, total in vanilla_world.TOTAL.items():
            levels = [int(self.quests[i, n]["RecommendLevel"]) for n in range(1, total+1)]
            self.assertEqual(levels, sorted(levels))
            for n in range(1, total+1):
                q = quests.get_exact(i, n)
                actor, = _build_boss_spawn_data(q, i, n)
                m = actor["index"]
                if 181100 < m < 181160:
                    d = 4 + ((m-181100) % 20 - 1)//5
                    self.assertEqual(tuple(actor["parts%d_item" % k]["item_index"]
                                           for k in (1, 2)), gear.mats(d))
                    self.assertIn(actor["parts3_item"]["item_index"],
                                  [rifts.offering(d, p) for p in range(5)])
                    seen.add(m)
                elif 182900 < m <= 182912:
                    seen.add(m)
        self.assertEqual(len(seen), 57)

    def assert_legacy_promotion(self):
        self.db.set_currency("guest-A", bone=50000)
        for index, level in vanilla_world.FIRST.items():
            self.mark(*world_rules.GATES[vanilla_world.CHAINS[index]])
            for _ in range(3):
                self.send(self.c, 82704, boss_index=index, boss_grade=1)
                self.send(self.c, 82710)
            self.reload()
            info = self.send(self.c, 82700, boss_index=index)
            self.assertEqual((info["boss_top_grade"], info["boss_grade"]), (level, level))
            with patch.dict(os.environ, IRE_ALTERNATE_CYCLE="0"):
                self.assertEqual(info, self.send(self.c, 82700, boss_index=index))
            stage = self.send(self.c, 82704, boss_index=index, boss_grade=level)
            self.assertIn(stage["boss_data"][0]["index"], {181101, 181121, 181141})
            self.send(self.c, 82708)
        posts = [p for p in self.send(self.c, 80701)["post_list"] if p["post_type"] == 150]
        self.assertEqual(len(posts), 3)

    def test_earned_ranks_in_separate_slots(self):
        self.mark(20063, 4)
        with patch.dict(os.environ, IRE_ALTERNATE_CYCLE="0"):
            self.send(self.c, 80407, quest_index=20001, quest_level=5)
            self.send(self.c, 80403, quest=[True]*3)
        self.mark(20063, 5)
        def slots():
            rows = self.send(self.c, 80409)["quest_info"]
            return [r["quest_level"] for stage in rows if stage["quest_index"] == 20001
                    for r in stage["clear_rank_info"]]
        self.assertEqual(slots(), [] if self.window else [5])
        self.send(self.c, 80407, quest_index=20001, quest_level=self.sixth)
        self.send(self.c, 80405, quest_index=20001, quest_level=self.sixth)
        data = self.db.get_player("guest-A")["quests"]
        self.assertEqual(data["fail_count"].get("20001:6"), 1)
        self.assertNotIn("20001:5", data["fail_count"])
        self.send(self.c, 80407, quest_index=20001, quest_level=self.sixth)
        self.send(self.c, 80403, quest_index=20001, quest_level=self.sixth)
        self.reload()
        self.assertEqual(slots(), [5] if self.window else [5, 6])
        data = self.db.get_player("guest-A")["quests"]
        self.assertEqual(data["clear_count"]["20001:6"], 1)
        self.assertEqual(data["clear_count"]["20001:5"], 1)
        if self.window:
            with patch.dict(os.environ, IRE_ALTERNATE_CYCLE="0"):
                self.assertEqual(slots(), [5])
                self.assert_rejected(self.c, 80407, 401, quest_index=20001, quest_level=6)

    def test_original_cycles_use_leveled_native_rigs(self):
        # The private edition resolves only existing, identical-rig tiers.
        # The supplied Seal variants do not have higher-level identical rigs.
        for cycle in (2, 3, 4, 5):
            lower = 30 + 20*(cycle-2)
            for index in range(20001, 20063):
                row = self.quests[index, cycle]
                for key in map(int, row["Monsters"].split(",")):
                    if key and key not in (19350, 19400):
                        self.assertIn(int(self.monsters[key]["Level"]), range(lower+1, lower+21))
        self.mark(20063, 4)
        with patch.dict(os.environ, IRE_ALTERNATE_CYCLE="0"):
            start = self.send(self.c, 80407, quest_index=20001, quest_level=5)
            species = {r["index"] for r in start["monster_data"]}
            self.assertIn(15004, species)
            self.assertTrue(species <= {10030, 10080, 15004})
            self.assertEqual(int(self.monsters[15004]["MaxHP"]), 39800)

    def test_two_first_cycle_level_outliers_use_same_rig_and_scene_objectives(self):
        for index, old, new, level, event in ((20038,16200,16206,18,0),
                                               (20050,19116,19100,21,187390)):
            self.mark(index-1, 1)
            before, after = self.monsters[old], self.monsters[new]
            for binding in ("Name", "Group", "Resource", "Tribe", "Localize", "Icon",
                            "ElementType", "AbnormalType"):
                self.assertEqual(before[binding], after[binding])
            self.assertEqual(int(after["Level"]), level)
            stage = self.send(self.c, 80407, quest_index=index, quest_level=1)
            enemies = [a["index"] for a in stage["monster_data"]]
            self.assertNotIn(old, enemies)
            self.assertEqual(enemies.count(new), 1)
            if index == 20038:
                self.assertEqual(len(stage["object_data"]), 3)
            else:
                self.assertIn(19300, enemies)
            win = self.send(self.c, 80403)
            self.assertEqual(win["tutorial_index"], event)
