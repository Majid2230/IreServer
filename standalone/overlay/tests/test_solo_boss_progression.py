"""Solo boss, rift and raid progression against the encrypted Android 251 interface."""
from bisect import bisect_right
from collections import Counter
from ctypes import c_float
import csv
import json
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


DATA = ROOT / "DB_Data"


def rows(kind):
    with (DATA / f"SystemData_{kind}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class SoloBossProgression(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        manifest = json.loads((DATA / "Android251_Spawners.json").read_text())
        cls.scenes = {name: entries for _, name, entries in manifest["levels"]}
        cls.quests = {(int(q["Index"]), int(q["QuestLevel"])): q for q in rows("Quest")}
        cls.monsters = {int(m["Index"]): m for m in rows("Monster")}
        cls.items = {int(i["Index"]) for i in rows("Item")}
        cls.start_exp = [int(r["Start_Exp"]) for r in rows("Player")]

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.send(self.c, 84105, guild_name="Solstice", emblem=1)

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.db.list_players(), ["guest-A"])

    def actors(self, index, stage):
        """Check all original scene IDs and every breakable part metadata lookup."""
        from expansion.world_rules import scene_id
        scene = self.scenes[str(scene_id(index))]
        bosses = stage["boss_data"]
        from expansion import returns
        guards = [uid for uid,_,_ in returns.SPAWNS.get(index,())]
        self.assertCountEqual([boss["uid"] for boss in bosses],
                              [r[2] for r in scene if r[1] == "BossSpawner"]+guards)
        for boss in bosses:
            self.assertEqual(boss["spawner_type"], 2)
            monster = self.monsters[boss["index"]]
            for n in range(1, 4):
                part = boss[f"parts{n}_item"]
                if int(monster[f"Parts{n}DropLoopCount"]):
                    self.assertIn(part["item_index"], self.items)
                    self.assertGreater(part["item_count"], 0)
                else:
                    self.assertEqual(part["item_index"], 0)
            for item in boss["drop_items"]:
                self.assertIn(item["item_index"], self.items)
        for ally in stage["comrade_data"]:
            self.assertEqual(ally["spawner_type"], 4)
            self.assertIn(ally["uid"], [r[2] for r in scene if r[1].endswith("CompanionSpawner")])
            self.assertIn(ally["comrade_data"]["character_sn"], range(1, 16))
        return bosses

    def preview(self, quest, previous_exp):
        # WorldBossSection and CrackSection use the level before the win.
        level = bisect_right(self.start_exp, previous_exp)
        change = max(-80, min(0, (int(quest["RecommendLevel"]) + 3 - level) * 5))
        revise = c_float(change / 100).value

        def label(field):
            amount = int(quest[field])
            return int(c_float(amount + c_float(amount * revise).value).value)

        depths = {int(r['Index']): int(r['Difficulty']) for r in rows('Crack')}
        depth = depths.get(int(quest['Index']), 0)
        rate = 4 if depth >= 4 else 3 if depth == 3 else 2
        return rate * label("EXP"), 2 * rate * label("Gold")

    def test_prowler_level_63_matches_guide_before_skill_bonuses(self):
        with self.db.packet():
            player = self.db.get_player("guest-A")
            player["quests"]["cleared_map"]["20014:1"] = True
            player["character_exp"] = self.start_exp[62]
            self.db.set_currency("guest-A", gold=0, bone=7)
        self.assertEqual(self.profile(self.c)["character_level"], 63)
        self.send(self.c, 82704, boss_index=176000, boss_grade=1)
        result = self.send(self.c, 82710, add_reward_item=50, add_reward_gold=11)
        self.assertEqual((result["reward_exp"], result["reward_gold"]), (60, 240))
        self.assertEqual((result["get_exp"], result["get_gold"]), (8, 4))
        self.assertEqual((result["remain_exp"], result["remain_gold"]), (self.start_exp[62] + 68, 244))
        self.reload()
        profile = self.profile(self.c)
        self.assertEqual((profile["character_exp"], profile["character_gold"]), (self.start_exp[62] + 68, 244))
        self.assert_rejected(self.c, 82710, 9997)

    def test_rift_uses_unity_single_precision_floor(self):
        with self.db.packet():
            player = self.db.get_player("guest-A")
            player["quests"]["cleared_map"]["20001:1"] = True
            player["character_exp"] = self.start_exp[44]
            self.db.set_currency("guest-A", gold=0, gem=60)
        self.send(self.c, 82005, crack_index=175000, is_gem=True)
        self.send(self.c, 82009, crack_index=175000, crack_level=1)
        result = self.send(self.c, 82015, add_reward_exp=3, add_reward_gold=4)
        self.assertEqual((result["reward_exp"], result["reward_gold"]), (530, 1244))
        self.assertEqual((result["get_exp"], result["get_gold"]), (4, 12))
        self.reload()
        profile = self.profile(self.c)
        self.assertEqual((profile["character_exp"], profile["character_gold"]), (self.start_exp[44] + 534, 1256))
        self.assert_rejected(self.c, 82015, 9997)

    def test_level_adjustment_threshold_and_legacy_profile(self):
        from QuestsHandlers.encounters import level_rewards
        row = dict(exp=151, gold=301, recommend_level=10)
        for level, expected in [(1, (151, 301)), (13, (151, 301)), (14, (143, 285)),
                                (29, (30, 60)), (90, (30, 60))]:
            self.assertEqual(level_rewards(dict(character_level=level), row), expected)
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.assertEqual(level_rewards(dict(character_level=90), row), (151, 301))

    def test_all_world_boss_grades_and_single_use_level_mail(self):
        # The additional grades and their gates are exercised in test_exp_world.
        costs = [r for r in rows("WorldBoss") if int(r["Index"]) <= 176040]
        window = (176000, 57) in self.quests
        self.enterContext(patch.dict(os.environ, IRE_ALTERNATE_CYCLE="0"))
        self.assertEqual(Counter(int(r["Index"]) for r in costs),
                         {176000: 57, 176010: 29, 176020: 28, 176030: 42, 176040: 41}
                         if window else {176000: 30, 176010: 29, 176020: 28, 176030: 27, 176040: 26})
        bone = sum(int(r["StartPrice"]) * int(r["LevelUpClearCount"]) for r in costs)
        self.db.set_currency("guest-A", bone=bone, gold=0, gem=0)
        exp = self.profile(self.c)["character_exp"]
        gold = fame = cleared = 0
        mails = []
        for row in costs:
            index, grade = int(row["Index"]), int(row["BossGrade"])
            q = self.quests[index, grade]
            req = dict(boss_index=index, boss_grade=grade)
            last = (index, grade + 1) not in self.quests
            required = int(row["LevelUpClearCount"])
            self.assertIn(required, (1, 3) if window else (3,))
            for n in range(1, required+1):
                stage = self.send(self.c, 82704, **req)
                bone -= int(row["StartPrice"])
                self.assertEqual((stage["remain_bone"], stage["is_first_try"]), (bone, n == 1))
                if n == 1:
                    boss, = self.actors(index, stage)
                    self.assertEqual(boss["index"], int(q["Monsters"].split(",")[0]))
                    self.assertEqual(self.monsters[boss["index"]]["Level"], row["BossLevel"])
                    self.assertEqual(len(stage["comrade_data"]), 1)
                    if grade == 1:
                        self.reload()
                    self.assertEqual(self.send(self.c, 82704, **req), stage)
                drops = [boss["parts3_item"]] if n == 1 else []
                result = self.send(self.c, 82710, items_drop=drops, quest=[True] * 3)
                self.assertEqual(result["get_items_drop"], drops)
                from expansion.honing import TIMED
                import time
                weekday = ("Mon","Tue","Wed","Thu","Fri","Sat","Sun")[time.gmtime(self.clock.return_value).tm_wday]
                timed = weekday in row["BonusDays"].split(",")
                if timed:
                    mat, = result["get_quest_Items"]
                    self.assertIn(mat["item_index"], TIMED[index])
                    self.assertEqual(mat["item_count"], 1)
                else:
                    self.assertEqual(result["get_quest_Items"], [])
                self.assertEqual(sum(i["get_item_count"] for i in result["total_remain_items"]), sum(2 if 98760 <= item["item_index"] <= 98763 else 1 for item in drops) + timed)
                self.assertEqual((result["boss_level"], result["is_new_clear"]), (grade, n == 1))
                advance = n == required and not last
                self.assertEqual((result["ClearCount"], result["level_up_type"]),
                                 (0, 2 if int(row["LevelupRewardGem"]) else 1) if advance else (n, 0))
                xp_gain, gold_gain = self.preview(q, exp)
                self.assertEqual((result["reward_exp"], result["reward_gold"]), (xp_gain, gold_gain))
                gold += gold_gain
                exp += xp_gain
                fame += int(q["Earn_GuildFame"])
                self.assertEqual((result["remain_gold"], result["remain_exp"]), (gold, exp))
                cleared += 1
            if last:
                self.assert_rejected(self.c, 82704, 403, **req)
                self.assert_rejected(self.c, 82710, 9997)
                self.reload()
                info = self.send(self.c, 82700, boss_index=index)
                self.assertEqual((info["boss_grade"], info["boss_top_grade"], info["clear_count"]), (grade, grade, 3))
            elif int(row["LevelupRewardGem"]):
                mails.append((index, int(self.quests[index, grade + 1]["RecommendLevel"]), int(row["LevelupRewardGem"])))
        self.assertEqual((cleared, bone, len(mails)), (569, 0, 188) if window else (420, 0, 135))
        self.assertEqual(self.send(self.c, 84103)["fame"], fame)
        posts = [p for p in self.send(self.c, 80701)["post_list"] if p["post_type"] == 150]
        self.assertCountEqual([(p["quest_index"], p["day_count"], p["attach_item_count"]) for p in posts], mails)
        self.assertEqual(self.profile(self.c)["character_gem"], 0)
        keys = [p["post_sn"] for p in posts]
        self.assertEqual(self.send(self.c, 80703, sn_list=keys)["remain_gem"], 35950 if window else 27000)
        self.reload()
        self.assertEqual(self.send(self.c, 80703, sn_list=keys)["remain_gem"], 35950 if window else 27000)

    def test_world_boss_loss_resumes_with_next_paid_attempt(self):
        self.db.set_currency("guest-A", bone=14)
        req = dict(boss_index=176000, boss_grade=1)
        self.assertEqual(self.send(self.c, 82704, **req)["remain_bone"], 7)
        self.send(self.c, 82708)
        self.assert_rejected(self.c, 82710, 9997)
        self.reload()
        retry = self.send(self.c, 82704, **req)
        self.assertEqual((retry["remain_bone"], retry["is_first_try"]), (0, False))
        self.assert_rejected(self.c, 82710, 306, items_drop=[dict(item_index=98760, item_count=100)])
        # QuestRecorder.PickupDropItems merges repeated materials by item ID.
        actor, = retry["boss_data"]
        drops = Counter(actor[f"parts{n}_item"]["item_index"] for n in range(1, 4))
        collected = [dict(item_index=idx, item_count=qty) for idx, qty in drops.items()]
        result = self.send(self.c, 82710, items_drop=collected)
        self.assertEqual(result["ClearCount"], 1)
        self.assertEqual({i["item_index"]: i["get_item_count"] for i in result["total_remain_items"]}, drops)
        self.assert_rejected(self.c, 82710, 9997, items_drop=collected)
        self.assert_rejected(self.c, 82704, 317, **req)

    def test_all_rifts_from_highest_campaign_records(self):
        config = rows("Crack")
        self.assertEqual(len(config), 50)
        self.assertEqual(sum(int(q["Index"]) < 175300 and int(q["Index"])%100 != 50 for q in config),16)
        self.assert_rejected(self.c, 82005, 403, crack_index=175000, is_gem=True)
        # Old saves may contain only the highest difficulty for each stage.
        with self.db.packet():
            cleared = self.db.get_player("guest-A")["quests"]["cleared_map"]
            cleared.update({"20001:1": True, "20025:2": True, "20032:2": True, "20035:6": True, "20063:6": True})
        gem = 20000
        self.db.set_currency("guest-A", gem=gem)
        awarded = 0
        for n, rule in enumerate(config):
            index = int(rule["Index"])
            q = self.quests[index, 1]
            pay_gem = n % 2 == 1
            if pay_gem:
                gem -= int(rule["SummonGem"])
            elif int(rule["OfferingAmount"]):
                self.db.add_item("guest-A", int(rule["OfferingIndex"]), int(rule["OfferingAmount"]))
            opened = self.send(self.c, 82005, crack_index=index, is_gem=pay_gem)
            self.assertEqual(opened["remain_gem"], gem)
            card, = opened["cracks_data"]
            self.assertEqual((card["crack_index"], card["status_type"], card["play_end_sec"]), (index, 2, 3600))
            self.assert_rejected(self.c, 82005, 952, crack_index=index, is_gem=True)
            req = dict(crack_index=index, crack_level=1, friends=[])
            self.send(self.c, 82009, **req)
            self.send(self.c, 82013)
            self.assert_rejected(self.c, 82015, 9997)
            # Gaining levels can rotate the two recommended allies. Only
            # pay to reset when a currently displayed helper is tired.
            cards = self.send(self.c, 80605)["friends_data"]
            if any(p["summon_date"] != "1970-01-01T00:00:00Z" for p in cards):
                gem -= 30
                self.assertEqual(self.send(self.c, 80615)["remain_gem"], gem)
            req["friends"] = [p["character_sn"] for p in cards]
            stage = self.send(self.c, 82009, **req)
            self.assertEqual(len(stage["comrade_data"]), 2)
            bosses = self.actors(index, stage)
            for boss in bosses:
                expected_level = "176" if boss["index"] == 183506 else q["RecommendLevel"]
                self.assertEqual(self.monsters[boss["index"]]["Level"], expected_level)
            if index == 175103:
                self.assertEqual({b["uid"]: b["index"] for b in bosses}, {
                    "ea1ceb31-e1d1-45b7-a59c-2b8cff20ca04": 179034,
                    "b5822c90-0bde-41fe-a7fd-3d3d37b1f8f8": 179033})
            self.reload()
            self.assertEqual(self.send(self.c, 82009, **req), stage)
            pickup = next(b["drop_items"][0] for b in bosses if b["drop_items"])
            before = self.profile(self.c)
            expected = self.preview(q, before["character_exp"])
            # Verify the original guaranteed rewards alone. Independent
            # clear rolls (including repeats) are exercised by test_forgotten_rewards.
            with patch("expansion.forgotten_rewards.randrange", return_value=99):
                win = self.send(self.c, 82015, items_drop=[pickup], quest=[True] * 3)
            self.assertEqual((win["reward_exp"], win["reward_gold"]), expected)
            self.assertEqual(win["remain_exp"], before["character_exp"] + expected[0])
            self.assertEqual(win["remain_gold"], before["character_gold"] + expected[1])
            reported = win["get_items_drop"]
            expected_drops = [d for b in bosses for d in b["drop_items"]] if len(bosses)>1 else [pickup]
            def totals(rows):
                result = Counter()
                for item in rows:
                    result[item["item_index"]] += item["item_count"]
                return result
            self.assertEqual(totals(reported), totals(expected_drops))
            shards = [i["item_count"] for i in win["get_quest_Items"] if i["item_index"]==96200]
            self.assertEqual(shards, [(3,5,8,14,17,25)[int(rule["Difficulty"])-1]])
            self.assertNotIn(96200, totals(reported))
            # The pickup and a first-clear reward may be the same stack.
            # Reconcile each item across all slots, including split stacks.
            expected_items = Counter()
            actual_items = Counter()
            for grant in [*reported, *win["get_quest_Items"]]:
                expected_items[grant["item_index"]] += grant["item_count"]
            for slot in win["total_remain_items"]:
                actual_items[slot["item_index"]] += slot["get_item_count"]
            self.assertEqual(actual_items, expected_items, index)
            if 175600 <= index <= 175602:
                self.assertEqual([g["item_index"] for g in win["get_quest_Items"]],
                                 (([97600,96200], [97601,96200], [25009,97602,96200])[index-175600]))
            if index < 175300:
                self.assertEqual([x["item_index"] for x in win["get_quest_Items"]], [96200])
            self.assert_rejected(self.c, 82015, 9997, items_drop=[pickup])
            self.assertEqual(self.send(self.c, 82003)["cracks_data"], [])
            awarded += int(q["Earn_GuildFame"])
        self.assertEqual(self.send(self.c, 84103)["fame"], awarded)
        self.assertFalse(any(p["post_type"] == 13 for p in self.send(self.c, 80701)["post_list"]))

    def donate(self):
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = 38444
            self.db.set_currency("guest-A", gold=5000)
        self.send(self.c, 84117, give_coin=5, trade_type=0)

    def test_all_raid_difficulties_and_retries(self):
        self.donate()
        for level, damage in ((1, 50000), (2, 200000), (3, 800000)):
            req = dict(boss_index=750000, boss_level=level)
            self.assertEqual(self.send(self.c, 84183, **req)["remain_guild_coin"], 5 - level)
            self.assertEqual([m["spwan_count"] for m in self.send(self.c, 84187)["mem_list"]], [0, 0])
            for i in range(2 if level == 1 else 1):
                with patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count", return_value=level) as draw:
                    stage = self.send(self.c, 84191, friends=[], **req)
                    draw.assert_called_once_with(world_or_rift=False)
                self.assertEqual(stage["comrade_data"], [])
                actors = self.actors(750000, stage)
                self.assertEqual([a["index"] for a in actors], [179899 + level, 179902 + level])
                self.assertEqual(sum(len(a["drop_items"]) for a in actors), level)
                self.reload()
                with patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count") as draw:
                    self.assertEqual(self.send(self.c, 84191, friends=[], **req), stage)
                    draw.assert_not_called()
                self.assertEqual(self.send(self.c, 84181)["play_count"], i + 1)
                self.assert_rejected(self.c, 84193, 9999, attack_damage=damage, helper=[dict(character_sn=10, attack_damage=1)])
                drop = actors[-1]["parts3_item"]
                finish = self.send(self.c, 84193, helper=[], attack_damage=damage, items_drop=[drop])
                self.assertEqual(finish["total_damage"], (i + 1) * damage)
                self.assertEqual(finish["total_remain_items"][0]["get_item_count"], level)
                self.assert_rejected(self.c, 84193, 1057, attack_damage=damage)
            self.assertEqual(self.send(self.c, 84181)["raid_type"], 2)
            self.assert_rejected(self.c, 84185, 1058, **req)
            item = self.send(self.c, 84195, **req)["reward_item"]
            self.assertEqual((item["item_index"], item["get_item_count"]), (160040, (5,8,15)[level-1]))
            self.reload()
            self.assert_rejected(self.c, 84195, 1056, **req)
            self.send(self.c, 84185, **req)
            self.assert_rejected(self.c, 84183, 1051, **req)
            self.clock.return_value += 28800
        self.assertEqual(self.send(self.c, 84103)["fame"], 25 + 50 + 100 + 200)

    def test_superseded_raid_disconnect_and_event_expiration(self):
        self.donate()
        req = dict(boss_index=750000, boss_level=1)
        self.send(self.c, 84183, **req)
        self.send(self.c, 84191, **req)
        self.send(self.c, 80407, quest_index=20001, quest_level=1)
        self.assert_rejected(self.c, 84193, 1057, attack_damage=50000)
        self.send(self.c, 84191, **req)
        self.assert_rejected(self.c, 80403, 9997)
        self.clock.return_value += 300
        self.assert_rejected(self.c, 84193, 1057, attack_damage=50000)
        # The superseded and disconnected attempts each consumed one of 15.
        for _ in range(13):
            self.send(self.c, 84191, **req)
            self.send(self.c, 84193, attack_damage=0)
        self.assertEqual(self.send(self.c, 84181)["play_count"], 15)
        self.assert_rejected(self.c, 84191, 1053, **req)
        self.clock.return_value += 28800 - 300
        self.assertEqual(self.send(self.c, 84181)["raid_type"], 0)
        self.assert_rejected(self.c, 84195, 1056, **req)
        self.assertEqual(self.send(self.c, 84181)["boss_spawn"], [])

    def test_opt_in_loading_grace_keeps_absolute_deadlines(self):
        self.enterContext(patch.dict(os.environ, IRE_CAMPAIGN_GRACE_SECONDS="3600"))
        self.donate()
        self.send(self.c, 82704, boss_index=176000, boss_grade=1)
        self.clock.return_value += 901
        self.send(self.c, 82710)
        self.send(self.c, 80407, quest_index=20001, quest_level=1)
        self.send(self.c, 80403)
        self.send(self.c, 82005, crack_index=175000, is_gem=True)
        self.send(self.c, 82009, crack_index=175000, crack_level=1)
        self.clock.return_value += 901
        self.assertEqual(self.send(self.c, 82003)["cracks_data"][0]["play_end_sec"], 2699)
        self.send(self.c, 82015)
        self.db.add_item("guest-A", 97510, 1)
        self.send(self.c, 82005, crack_index=175000, is_gem=False)
        self.send(self.c, 82009, crack_index=175000, crack_level=1)
        self.clock.return_value += 3600
        self.assert_rejected(self.c, 82015, 9997)
        self.assertEqual(self.send(self.c, 82003)["cracks_data"], [])
        req = dict(boss_index=750000, boss_level=1)
        self.send(self.c, 84183, **req)
        self.send(self.c, 84191, **req)
        self.clock.return_value += 901
        self.send(self.c, 84193, attack_damage=50000)
        left = self.send(self.c, 84181)["remain_play_sec"]
        self.assertEqual(left, 28800 - 901)
        self.clock.return_value += left - 30
        self.send(self.c, 84191, **req)
        self.clock.return_value += 30
        self.assert_rejected(self.c, 84193, 1057, attack_damage=50000)
        self.assertEqual(self.send(self.c, 84181)["raid_type"], 0)
