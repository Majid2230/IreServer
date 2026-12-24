"""Scene provenance and encrypted encounter tests for supplied Android 2.5.1."""
from collections import Counter
import json
import os
from unittest import TestCase
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class SceneCatalog(TestCase):
    def test_original_enemy_uids_and_supplement(self):
        data = ROOT / "DB_Data"
        legacy = json.loads((data / "QuestIndex_Spawners.json").read_text())
        manifest = json.loads((data / "Android251_Spawners.json").read_text())
        self.assertEqual(manifest["versionCode"], 132)
        self.assertEqual(len(manifest["levels"]), 246)
        count = Counter()
        for i, scene, rows in manifest["levels"]:
            self.assertEqual(len(rows), len({r[0] for r in rows}))
            count.update(r[1] for r in rows)
            old = legacy.get(f"level{i}_export", {})
            self.assertEqual(Counter((r["type"], r["guid"]) for group in old.values() for r in group),
                             Counter((r[1][:-7], r[2]) for r in rows if r[1] in ("MonsterSpawner", "BossSpawner")))
        self.assertEqual(count["MonsterSpawner"], 2208)
        self.assertEqual(count["BossSpawner"], 91)
        self.assertEqual(count["ItemSpawner"], 187)
        self.assertEqual(count["CrackCompanionSpawner"], 60)
        self.assertEqual([row[1] for row in manifest["levels"][240:242]], ["750000", "GuildRaid_Sasin_01"])


class Encounters(EncryptedBMNet):
    def befriend(self, me, friend):
        sn = self.profile(friend)["character_sn"]
        self.send(me, 80607, character_sn_res=sn)
        self.send(friend, 80609, request_sn=self.profile(me)["character_sn"], is_accept=True)
        return sn

    def test_prologue_uses_scripted_bosses_and_has_no_countdown(self):
        from QuestsHandlers.quests_handler import monsters, spawner_index
        scene = {s["name"]: s["guid"] for s in spawner_index.scenes["20000"]}
        packet = json.loads((ROOT / "QuestsHandlers/index20000.txt").read_text())
        reference = {s["uid"]: s["index"] for s in json.loads(packet["packet"])["monster_data"]}
        bosses = {scene["[Boss] Drako"]: "EliteBoss/Drako_EliteBoss_For_Prologue",
                  scene["[Boss] Kerr"]: "Boss/Kerr_For_Prologue"}
        with patch("time.time", return_value=1780000000) as clock:
            client = self.create()
            self.inventory(client)
            req = dict(quest_index=20000, quest_level=1, quest_type=0)
            start = self.send(client, 80407, **req)
            enemies = {s["uid"]: s for s in start["monster_data"]}
            self.assertEqual(set(enemies), set(reference))
            for uid, resource in bosses.items():
                self.assertEqual(enemies[uid]["spawner_type"], 1)
                self.assertEqual(enemies[uid]["index"], reference[uid])
                self.assertEqual(monsters.get(enemies[uid]["index"])["resource"], resource)

            # An interrupted pre-fix tutorial may have a cached, unplayable roll.
            with self.db.packet():
                player = self.db.get_player("guest-A")
                player["battle"]["expires"] = int(clock.return_value) + 300
                for enemy in player["quests"]["active"]["start"]["monster_data"]:
                    if enemy["uid"] in bosses:
                        enemy["index"] = 10000
            self.db._load()
            client, _ = self.login("guest-A")
            self.assertEqual(self.send(client, 80407, **req), start)
            # PrologueMgr.CheckTime returns immediately, even if the player
            # spends longer than the generic time limit reading prompts.
            clock.return_value += 900
            self.assertTrue(self.send(client, 80403, quest=[False] * 5)["is_new_clear"])
            self.assert_rejected(client, 80403, 9997)
            self.send(client, 80407, quest_index=20001, quest_level=1)
            clock.return_value += 900
            self.assert_rejected(client, 80403, 9997)

    def test_archived_profile_limits_the_loading_allowance_to_story(self):
        from QuestsHandlers import encounters
        row = {"index": 20001, "level": 1, "limit_time": 300}
        with patch.dict(os.environ, {"IRE_CAMPAIGN_GRACE_SECONDS": "3600"}), patch("time.time", return_value=1000):
            player = {"quests": {}}
            encounters.begin(player, "campaign", row)
            self.assertEqual(player["battle"]["expires"], 4900)
            encounters.begin(player, "campaign", row, until=1250)
            self.assertEqual(player["battle"]["expires"], 1250)
            encounters.begin(player, "boss", row)
            self.assertEqual(player["battle"]["expires"], 1300)

    def test_first_fight_boxes_assists_and_durable_pickup_budget(self):
        c = self.create()
        self.send(c, 80407, quest_index=20000, quest_level=1)
        self.send(c, 80403)
        ally = self.befriend(c, self.create("second", "Ash"))
        self.create("third", "Briar")
        start = self.send(c, 80407, quest_index=20001, quest_level=1)
        self.assertEqual(len(start["monster_data"]), 27)
        self.assertEqual(sum(s["index"] == 15000 for s in start["monster_data"]), 1)
        self.assertEqual({s["uid"] for s in start["item_data"]}, {
            "5da4783f-eff8-4231-a3f1-7bacf81bf610", "66de5ff7-cb4a-4438-a589-2f47690590b1",
            "7902b673-406e-4e21-b8c8-906c8f8e638a"})
        self.assertTrue(all(s["spawner_type"] == 0 and s["drop_items"] for s in start["item_data"]))
        self.assertEqual({s["spawner_type"] for s in start["comrade_data"]}, {3, 4})
        helper = next(s for s in start["comrade_data"] if s["spawner_type"] == 4)
        self.assertEqual(helper["comrade_data"]["character_sn"], ally)
        self.assertEqual(helper["uid"], "711fbd36-826f-4316-96d9-ac4e5e145775")
        self.db._load()
        self.assertEqual(start, self.send(c, 80407, quest_index=20001, quest_level=1))
        item = start["item_data"][0]["drop_items"][0]
        self.assert_rejected(c, 80403, 306, items_drop=[item, dict(item, item_count=8)])
        self.assert_rejected(c, 80403, 306, items_drop=[dict(item, item_index=96550)])
        before = self.inventory(c)
        clear = self.send(c, 80403, items_drop=[dict(item, item_count=2)], quest=[True] * 3)
        self.assertEqual((clear["reward_exp"], clear["reward_gold"]), (5, 41))
        self.assertEqual(len(clear["total_remain_items"]), 2)
        self.assertEqual({i["inven_sn"] for i in clear["total_remain_items"]}, self.inventory(c).keys() - before.keys())
        self.assert_rejected(c, 80403, 9997, items_drop=[item])

    def test_all_rift_companions_and_two_selections(self):
        from QuestsHandlers.quests_bosscrack_handler import cracks
        from QuestsHandlers.quests_handler import spawner_index
        for index in cracks.by_index:
            points = spawner_index.find_spawners_for_quest(index, ("Companion",))
            self.assertEqual(len(points), 2, index)
            self.assertEqual({p["script"] for p in points}, {"CrackCompanionSpawner"})
        c = self.create()
        for i in (20000, 20001):
            self.send(c, 80407, quest_index=i, quest_level=1)
            self.send(c, 80403)
        friends = [self.befriend(c, self.create(name, name)) for name in ("Birch", "Oak")]
        self.send(c, 82005, crack_index=175000, is_gem=True)
        for invalid in ([9999], friends * 2, friends[:1] * 2):
            self.assert_rejected(c, 82009, 704, crack_index=175000, friends=invalid)
        opened = self.send(c, 82009, crack_index=175000, friends=friends)
        self.assertEqual({s["uid"] for s in opened["comrade_data"]},
                         {"b9a1579a-8c45-45d3-8784-989f29ea9a39", "24858a3d-4dc0-48f6-b153-c69e21e5f557"})
        self.assertEqual([s["comrade_data"]["character_sn"] for s in opened["comrade_data"]], friends)
        self.assert_rejected(c, 82009, 9999, crack_index=175000, friends=[])
        self.send(c, 82013)

    def test_facility_grades_from_real_scene_and_defender(self):
        from QuestsHandlers.plunder import symbol
        from QuestsHandlers.otherquests_handler import _ensure_exped_state
        raider = self.create()
        owner = self.create("defender", "Cedar")
        other_sn = self.profile(owner)["character_sn"]
        self.db.set_currency("guest-A", gold=1000000, bone=10000)
        for kind, index, base, count, uid in (
            (2, 185010, 19900, 20, "a726c885-d4ad-4ccf-babc-177d3105cdd1"),
            (3, 185020, 19930, 19, "ec287e47-1cce-4a07-bcb5-d8b9e18f2ab5"),
            (4, 185030, 19960, 17, "b1ab0184-1d0e-4e5c-bf2e-99fdf941174b"),
        ):
            self.assertIsNone(symbol(index, 0))
            self.assertIsNone(symbol(index, count+1))
            self.assertEqual([symbol(index, g+1) for g in range(count)], list(range(base, base+count)))
            for grade in [1, count // 2 + 1, count]:
                with self.db.packet():
                    _ensure_exped_state("defender")["levels"][str(kind)] = grade
                found = self.send(raider, 82603, expedition_index=index)
                self.assertEqual(found["target_list"][0]["expedition_level"], grade)
                start = self.send(raider, 82605, expedition_index=index, target_character_sn=other_sn)
                self.assertEqual(start["object_data"], [dict(uid=uid, spawner_type=5, index=base + grade - 1)])
                self.assertEqual(start["comrade_data"][0]["spawner_type"], 3)
                self.send(raider, 82611)
                self.assert_rejected(raider, 82609, 9997)

    def test_plunder_with_helpers_retake_and_single_claim(self):
        raider = self.create()
        owner = self.create("defender", "Cedar")
        allies = [self.befriend(raider, self.create(name, name)) for name in ("Ash", "Holly")]
        self.db.adjust_currency("guest-A", bone=10)
        self.send(raider, 82603, expedition_index=185010)
        req = dict(expedition_index=185010, target_character_sn=self.profile(owner)["character_sn"])
        self.assert_rejected(raider, 82605, 1010, friends=[req["target_character_sn"]], **req)
        self.assert_rejected(raider, 82605, 1002, friends=allies * 2, **req)
        start = self.send(raider, 82605, friends=allies, **req)
        self.assertEqual([s["uid"] for s in start["comrade_data"]], [
            "43529e93-c8ae-44fa-9eca-b3bce738ef55", "50b1114c-0bf8-42a5-a808-7c668736d734",
            "24d05746-2324-4d18-b54f-4fe51faf0764"])
        self.assertEqual(self.send(raider, 82609)["get_count"], 8000)
        self.assert_rejected(raider, 82609, 9997)
        self.db._load()
        self.send(owner, 82605, expedition_index=185010, target_character_sn=self.profile(raider)["character_sn"],
                  is_retake=True)
        self.assertEqual(self.send(owner, 82609)["get_count"], 4000)
        self.assertEqual(self.send(raider, 82615, expedition_index=185010)["get_count"], 4000)
        self.assert_rejected(raider, 82615, 1015, expedition_index=185010)

    def test_explicit_salvation_scene_and_price(self):
        c = self.create()
        target = self.profile(self.create("challenger", "Hazel"))["character_sn"]
        self.db.set_currency("guest-A", bone=20)
        req = dict(quest_index=29707, quest_level=1, target_character_sn=target, use_bone=5)
        self.assert_rejected(c, 80555, 9999, **dict(req, use_bone=0))
        start = self.send(c, 80555, **req)
        self.assertEqual(start["corrupt_data"]["uid"], "d60f9eae-bde5-4b45-a20d-4afbdf961305")
        self.assertEqual(start, self.send(c, 80555, **req))
        self.assertEqual(self.profile(c)["character_bone"], 15)
        self.send(c, 80559)
        self.assert_rejected(c, 80559, 9997)

    def test_boss_repeat_and_pickup_validation(self):
        from QuestsHandlers.quests_bosscrack_handler import worldboss, _build_boss_spawn_data
        from QuestsHandlers.quests_handler import quests
        self.assertEqual(len(worldboss.by_grade), 197 if (20001, 6) in quests.by_key else 140)
        for i, level in worldboss.by_grade:
            self.assertTrue(_build_boss_spawn_data(quests.get_exact(i, level), i, level))
        c = self.create()
        for create, success, args, result in (
            (82704, 82710, dict(boss_index=176000, boss_grade=1), {}),
            (82101, 82107, dict(bm_index=177002), dict(play_time_sec=28.5))):
            entry = self.send(c, create, **args)
            self.db._load()
            self.assertEqual(self.send(c, create, **args), entry)
            self.assert_rejected(c, success, 306, items_drop=[dict(item_index=999, item_count=3)], **result)
            self.send(c, success, **result)
            self.assert_rejected(c, success, 9997, **result)

    def test_dungeon_boss_and_box_uids(self):
        from QuestsHandlers.otherquests_handler import dungeons
        from QuestsHandlers.quests_handler import spawner_index
        c = self.create()
        self.db.set_currency("guest-A", gem=10000)
        for dungeon in dungeons.all():
            i = dungeon["index"]
            req = dict(dungeon_index=i, dungeon_lev=1, buy_type=1)
            created = self.send(c, 82812, **req)
            self.assertEqual(self.send(c, 82812, **req), created)
            scene = created["dungeonData"][0]
            for name, kind in (("monster_data", "Monster"), ("boss_data", "Boss"), ("item_data", "Item")):
                self.assertEqual({x["uid"] for x in scene[name]},
                                 {p["guid"] for p in spawner_index.find_spawners_for_quest(i, (kind,))})
            self.assert_rejected(c, 82814, 306, dungeon_index=i, items_drop=[dict(item_index=99, item_count=1)])
            self.send(c, 82814, dungeon_index=i)
            self.assert_rejected(c, 82814, 9997, dungeon_index=i)
        self.assert_rejected(c, 82818, 9997, use_type=305, trade_type=1)

    def test_all_despair_floors_without_inactive_placeholders(self):
        c = self.create()
        for league in range(1, 6):
            for floor in range(1, 51):
                index = 270000 + floor
                start = self.send(c, 83103, despair_index=index, despair_lev=league)
                actors = start["monster_data"] + start["object_data"] + start["comrade_data"]
                self.assertEqual(len(actors), len({a["uid"] for a in actors}))
                self.assertTrue(all(not a["uid"].startswith(("6ad118ab-", "73096185-")) for a in actors))
                self.assertIn(300001 + (league - 1) * 10000 + (floor - 1) // 10,
                              [m["index"] for m in start["monster_data"]])
                if floor % 10 == 9:
                    self.assertTrue(any(m["spawner_type"] == 3 for m in start["comrade_data"]))
                if floor % 10 == 4:
                    base = {4: 300040, 14: 300140, 24: 300240, 34: 300340, 44: 300443}[floor]
                    self.assertEqual({s["index"] for s in start["object_data"]}, {base + 10000 * (league-1)})
                else:
                    self.assertFalse(start["object_data"])
                self.send(c, 83105, despair_index=index, despair_level=league, clear_rank=2)
        self.assertEqual(self.send(c, 83101)["floor_status"], 50)
