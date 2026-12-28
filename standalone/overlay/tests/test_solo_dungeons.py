"""Encrypted Android 251 dungeon packets on a single disposable save."""
import csv
import json
import os
from collections import Counter
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


DATA = ROOT / "DB_Data"
DUNGEONS = (215001, 215002, 215003, 215011, 215012, 215013, 215021, 215022, 215023)


def table(name):
    with (DATA / f"SystemData_{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class SoloDungeons(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        manifest = json.loads((DATA / "Android251_Spawners.json").read_text())
        cls.scenes = {name: entries for _, name, entries in manifest["levels"]}
        cls.quests = {(int(q["Index"]), int(q["QuestLevel"])): q for q in table("Quest")
                      if q["QuestType"] == "Dungeon"}
        cls.monsters = {int(m["Index"]): m for m in table("Monster")}
        cls.levels = {int(p["Level"]): int(p["Start_Exp"]) for p in table("Player")}

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.db.list_players(), ["guest-A"])

    def unlocked(self, gem=0):
        with self.db.packet():
            # Older saves can retain only the highest clear per quest.
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20051:2"] = True
            self.db.set_currency("guest-A", gem=gem, gold=0)

    def runs(self):
        entries = self.send(self.c, 82810)["dungeon_list"]
        self.assertCountEqual([e["dungeon_index"] for e in entries], DUNGEONS + (215000, 215010, 215020))
        return {e["dungeon_index"]: (e["dungeon_try_count"], e["dungeon_remain_time"]) for e in entries
                if e["dungeon_index"] in DUNGEONS}

    def test_unlock_after_campaign_20051(self):
        self.assertEqual(set(self.runs().values()), {(1, 0)})
        self.db.set_currency("guest-A", gem=1000)
        for i in range(20000, 20051):
            self.send(self.c, 80407, quest_index=i, quest_level=1)
            self.send(self.c, 80403, quest=[True] * 3)
        grade = (self.profile(self.c)["character_level"] - 1) // 6 + 1
        for i in DUNGEONS:
            for payment in ("Gem", "Item"):
                self.assert_rejected(self.c, 82812, 403, dungeon_index=i, dungeon_lev=grade, buy_type=payment)
        # The Expansion tutorial (187405) promises the first entry key.
        self.assertNotIn(97400, [s["item_index"] for s in self.inventory(self.c).values()])
        with patch("QuestsHandlers.scavenging._patrol.randrange", side_effect=lambda n: n-1), \
                patch("QuestsHandlers.scavenging.randrange", return_value=0):
            battle = self.send(self.c, 80407, quest_index=20051, quest_level=1)
        pickup, = [d for a in battle["monster_data"] for d in a["drop_items"] if d["item_type"] not in (301, 302)]
        first = self.send(self.c, 80403, quest=[True] * 3)
        key, = first["get_quest_Items"]
        self.assertEqual((key["item_index"], key["item_count"]), (97400, 1))
        self.assertEqual(first["get_items_drop"], [pickup])
        self.assertCountEqual([v["item_index"] for v in first["total_remain_items"]], [97400, pickup["item_index"]])
        slot, = [v for v in first["total_remain_items"] if v["item_index"] == 97400]
        self.assertEqual((slot["item_index"], slot["get_item_count"], slot["item_count"]), (97400, 1, 1))
        self.reload()
        with patch("QuestsHandlers.scavenging.randrange", return_value=99):
            self.send(self.c, 80407, quest_index=20051, quest_level=1)
        repeat = self.send(self.c, 80403, quest=[True] * 3)
        self.assertEqual((repeat["get_quest_Items"], repeat["total_remain_items"]), ([], []))
        self.assertEqual(self.inventory(self.c)[slot["inven_sn"]]["item_count"], 1)
        profile = self.profile(self.c)
        grade = (profile["character_level"] - 1) // 6 + 1
        for i in (214999, 215004, 215030):
            self.assert_rejected(self.c, 82812, 401, dungeon_index=i, dungeon_lev=grade, buy_type="Gem")
        self.assert_rejected(self.c, 82812, 401, dungeon_index=215001, dungeon_lev=21, buy_type="Gem")
        self.assert_rejected(self.c, 82812, 9999, dungeon_index=215001, dungeon_lev=grade, buy_type="Gold")
        gems = profile["character_gem"]
        for i in DUNGEONS:
            stage = self.send(self.c, 82812, dungeon_index=i, dungeon_lev=grade, buy_type="Gem")
            gems -= 50
            self.assertEqual(stage["remain_gem"], gems)
            self.send(self.c, 82816)
        self.reload()
        self.assertEqual(set(self.runs().values()), {(2, 3600)})
        self.assertEqual(self.profile(self.c)["character_gem"], gems)

    def check_scene(self, scene, index, grade, quest):
        self.assertEqual(scene["dungeon_index"], index)
        self.assertEqual(scene["object_data"], [])
        drops = {int(i) for i in quest["DropItems"].split(",")} - {0}
        for kind, (script, field) in enumerate((("ItemSpawner", "item_data"),
                                                 ("MonsterSpawner", "monster_data"),
                                                 ("BossSpawner", "boss_data"))):
            points = {p[2]: p[4] for p in self.scenes[str(index)] if p[1] == script}
            self.assertCountEqual([spawn["uid"] for spawn in scene[field]], points.keys())
            for spawn in scene[field]:
                self.assertEqual(spawn["spawner_type"], kind)
                loot = list(spawn["drop_items"])
                if kind == 0:
                    self.assertEqual(len(loot), 1)
                    self.assertEqual(loot[0]["item_index"], 96501 + (grade >= 6) + (grade >= 12))
                    self.assertEqual(loot[0]["item_count"], 1)
                    continue
                else:
                    monster = self.monsters[spawn["index"]]
                    name = points[spawn["uid"]].removeprefix("[Boss] ").split(" (")[0]
                    if name == "LostKnight":
                        self.assertIn(monster["Name"], ("LostKnightSword", "LostKnightHalberd"))
                    else:
                        self.assertEqual(monster["Name"], name.replace("Estern", "Eastern"))
                    offset = 0 if monster["Resource"].startswith("Normal/") else 1
                    self.assertEqual(int(monster["Level"]), 6 * grade + offset)
                    if kind == 2:
                        self.assertIn(len(loot), (1, 2, 3))
                        loot.extend(spawn[f"parts{n}_item"] for n in range(1, 4))
                    else:
                        self.assertLessEqual(len(loot), 2)
                        if points[spawn["uid"]].startswith("[Boss]"):
                            drop,=loot
                            k=drop["item_index"]
                            if k in (97351,97353,97200,97201,97202):
                                self.assertEqual(drop["item_count"],2)
                            else:
                                self.assertIn(k,drops)
                                self.assertTrue(56500<=k<=76515 and (k-56500)%5000 in (0,5,10,15))
                                self.assertEqual(drop["item_count"],1)
                            continue
                        rank = int(grade >= 6) + int(grade >= 12)
                        for item in loot:
                            allowed = {97002 + 5 * rank, 97102 + 5 * rank}
                            if index % 10 != 3:
                                allowed |= drops.intersection({97200, 97201, 97202})
                            self.assertIn(item["item_index"], allowed)
                            self.assertIn(item["item_count"],(1,2,3) if item["item_index"]>=97200 else (1,))
                        continue
                for item in loot:
                    self.assertIn(item["item_index"], drops)
                    self.assertEqual(item["item_count"], 1)

    def test_every_dungeon_and_grade(self):
        self.assertIn(max(self.levels), (90,120,150))
        self.send(self.c, 84105, guild_name="Solstice", emblem=1)
        self.unlocked()
        keys = self.db.add_item("guest-A", 97400, 180)["inven_sn"]
        gold = fame = wins = 0
        for index in DUNGEONS:
            for grade in range(1, 21):
                quest = self.quests[index, grade]
                self.assertEqual((quest["PrevIndex"], quest["PrevLevel"]), ("20051", "1"))
                # The expansion reaches grade 20. Also exercise grades 16–20
                # by direct packet when testing the original level-90 data.
                level = min(max(self.levels), 6 * (grade - 1) + 1)
                with self.db.packet():
                    self.db.get_player("guest-A")["character_exp"] = self.levels[level]
                self.assertEqual(self.profile(self.c)["character_level"], level)
                start = dict(dungeon_index=index, dungeon_lev=grade, buy_type="Item")
                reply = self.send(self.c, 82812, **start)
                self.assertEqual(reply["item_data"]["item_count"], 179 - wins)
                stage, = reply["dungeonData"]
                self.check_scene(stage, index, grade, quest)
                pickups = []
                if grade == 20:
                    self.reload()
                    self.assertEqual(self.send(self.c, 82812, **start), reply)
                    if stage["boss_data"]:
                        pickups = [stage["boss_data"][0]["parts3_item"]]
                    else:
                        spawn = (stage["item_data"] or stage["monster_data"])[0]
                        pickups = spawn["drop_items"]
                clear = dict(dungeon_index=index, dungeon_level=grade, quest=[True] * 3, items_drop=pickups)
                result = self.send(self.c, 82814, **clear)
                wins += 1
                fame += int(quest["Earn_GuildFame"])
                gold += 4 * int(quest["Gold"])
                self.assertEqual(result["clear_rank"], 2)
                self.assertEqual((result["reward_exp"], result["reward_gold"]),
                                 (2 * int(quest["EXP"]), 4 * int(quest["Gold"])))
                self.assertEqual(result["remain_gold"], gold)
                reported, saved = Counter(), Counter()
                for entry in pickups:
                    reported[entry["item_index"]] += entry["item_count"]
                for boss in stage["boss_data"]:
                    for drop in boss["drop_items"]:
                        saved[drop["item_index"]] += drop["item_count"]
                # grant returns changed serials in inventory order. A
                # recovered stack can precede a manually picked fragment.
                paid = Counter()
                for slot in result["get_items_drop"]:
                    paid[slot["item_index"]] += slot["get_item_count"]
                self.assertEqual(paid, reported | saved)
                if pickups:
                    self.assert_rejected(self.c, 82814, 9997, **clear)
        self.assertEqual(wins, 180)
        self.reload()
        self.assertNotIn(keys, self.inventory(self.c))
        self.assertEqual(self.profile(self.c)["character_gold"], gold)
        self.assertEqual(self.send(self.c, 84103)["fame"], fame)
        self.assertEqual(set(self.runs().values()), {(21, 3600)})

    def test_keys_payment_and_independent_cooldowns(self):
        self.unlocked(gem=99)
        key = dict(dungeon_index=215002, dungeon_lev=1, buy_type="Item")
        gems = dict(key, buy_type="Gem")
        self.assert_rejected(self.c, 82812, 1016, **key)
        serial = self.db.add_item("guest-A", 97400, 2)["inven_sn"]
        self.send(self.c, 80257, inven_sn=serial, islock=True)
        self.assert_rejected(self.c, 82812, 1016, **key)
        self.send(self.c, 80257, inven_sn=serial, islock=False)
        stage = self.send(self.c, 82812, **key)
        self.assertEqual(stage["item_data"]["item_count"], 1)
        self.assertEqual(stage["item_data"]["inven_sn"], serial)
        self.assert_rejected(self.c, 82812, 9999, **gems)
        self.reload()
        self.assertEqual(self.send(self.c, 82812, **key), stage)
        self.clock.return_value += 30
        self.send(self.c, 82816)
        self.assert_rejected(self.c, 82816, 9997)
        self.assert_rejected(self.c, 82814, 9997, dungeon_index=215002, dungeon_level=1)
        self.assert_rejected(self.c, 82812, 302, **gems)
        self.assertEqual(self.runs()[215002], (2, 3600))
        self.assertEqual(self.runs()[215001], (1, 0))
        self.clock.return_value += 3599
        self.reload()
        self.assertEqual(self.runs()[215002], (2, 1))
        self.clock.return_value += 1
        self.assertEqual(self.runs()[215002], (1, 0))
        self.assertEqual(self.send(self.c, 82812, **gems)["remain_gem"], 49)
        self.send(self.c, 82816)
        stage = self.send(self.c, 82812, **key)
        self.assertEqual(stage["item_data"]["item_count"], 0)
        self.assertNotIn(serial, self.inventory(self.c))
        pickup, = stage["dungeonData"][0]["item_data"][0]["drop_items"]
        clear = dict(dungeon_index=215002, dungeon_level=1, items_drop=[pickup])
        self.assert_rejected(self.c, 82814, 9997, **dict(clear, dungeon_level=2))
        self.assert_rejected(self.c, 82814, 306, **dict(clear, items_drop=[dict(item_index=97400, item_count=100)]))
        slot, = self.send(self.c, 82814, **clear)["get_items_drop"]
        self.reload()
        self.assertEqual(self.runs()[215002], (3, 3600))
        kept = self.inventory(self.c)[slot["inven_sn"]]
        self.assertEqual((kept["item_index"], kept["item_count"]), (pickup["item_index"], slot["item_count"]))
        self.assert_rejected(self.c, 82814, 9997, **clear)

    def test_revive_price_and_limit_survive_reconnect(self):
        self.unlocked(gem=3350)
        start = dict(dungeon_index=215023, dungeon_lev=1, buy_type="Gem")
        revive = dict(use_type=305, trade_type=1)
        stage = self.send(self.c, 82812, **start)
        gems = 3300
        for death in range(1, 11):
            reply = self.send(self.c, 82818, **revive)
            gems -= 60 * death
            self.assertEqual((reply["remain_count"], reply["remain_gem"], reply["return_type"]),
                             (10 - death, gems, 305))
            if death == 5:
                self.reload()
                self.assertEqual(self.send(self.c, 82812, **start), dict(stage, remain_gem=gems))
        self.assert_rejected(self.c, 82818, 502, **revive)
        self.send(self.c, 82816)
        self.assert_rejected(self.c, 82818, 9997, **revive)
        self.assertEqual(self.profile(self.c)["character_gem"], 0)

    def test_combat_expiry_and_supersession(self):
        self.unlocked(gem=150)
        start = dict(dungeon_index=215003, dungeon_lev=1, buy_type="Gem")
        clear = dict(dungeon_index=215003, dungeon_level=1)
        self.send(self.c, 82812, **start)
        self.clock.return_value += 1500
        self.assert_rejected(self.c, 82814, 9997, **clear)
        self.assert_rejected(self.c, 82818, 9997, use_type=305, trade_type=1)
        self.assertEqual(self.send(self.c, 82812, **start)["remain_gem"], 50)
        self.assert_rejected(self.c, 82818, 302, use_type=305, trade_type=1)
        self.send(self.c, 80407, quest_index=20000, quest_level=1)
        self.assert_rejected(self.c, 82814, 9997, **clear)
        with patch.dict(os.environ, IRE_CAMPAIGN_GRACE_SECONDS="3600"):
            self.send(self.c, 82812, **start)
            self.clock.return_value += 1501
            self.send(self.c, 82814, **clear)
            self.clock.return_value += 3600
            self.assertEqual(self.runs()[215003], (1, 0))

    def test_level_six_dungeon_guide_reward_preview(self):
        self.unlocked(gem=50)
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = self.levels[6]
        self.send(self.c, 82812, dungeon_index=215001, dungeon_lev=1, buy_type="Gem")
        result = self.send(self.c, 82814, dungeon_index=215001, dungeon_level=1, add_reward_exp=1, add_reward_gold=2)
        self.assertEqual((result["reward_exp"], result["reward_gold"]), (450, 2376))
        self.assertEqual((result["get_exp"], result["get_gold"]), (0, 12))
        self.reload()
        profile = self.profile(self.c)
        self.assertEqual((profile["character_exp"], profile["character_gold"]), (self.levels[6] + 450, 2388))

    def test_retry_refreshes_consumed_key_and_expiring_buff(self):
        self.unlocked(gem=100)
        buff = self.send(self.c, 82205, index=185040)["get_buff"]
        self.assertEqual(buff["type"], 101)
        self.clock.return_value += buff["remain_sec"] - 5
        self.db.add_item("guest-A", 97400, 2)
        start = dict(dungeon_index=215011, dungeon_lev=1, buy_type="Item")
        old = self.send(self.c, 82812, **start)
        self.assertEqual(old["character_buff"], [dict(type=101, remain_sec=5)])
        self.assertEqual(old["item_data"]["item_count"], 1)
        self.clock.return_value += 6
        self.db.add_item("guest-A", 97400)
        self.reload()
        retry = self.send(self.c, 82812, **start)
        self.assertEqual(retry["dungeonData"], old["dungeonData"])
        self.assertEqual(retry["character_buff"], [])
        self.assertEqual(retry["item_data"], dict(old["item_data"], item_count=2))
        self.send(self.c, 82816)
        second = self.send(self.c, 82812, **dict(start, buy_type="Gem"))
        self.assertEqual(second["remain_gem"], 0)

    def test_reopen_last_key_and_last_gems_from_the_guide(self):
        for index, payment in ((215001, "Item"), (215002, "Gem")):
            with self.subTest(payment=payment):
                self.unlocked(gem=50 if payment == "Gem" else 0)
                if payment == "Item":
                    self.db.add_item("guest-A", 97400)
                start = dict(dungeon_index=index, dungeon_lev=1, buy_type=payment)
                scene = self.send(self.c, 82812, **start)
                expiry = self.db.get_player("guest-A")["battle"]["expires"]
                self.clock.return_value += 90
                self.reload()
                self.assertNotIn(97400, [s["item_index"] for s in self.inventory(self.c).values()])
                self.assertEqual(self.profile(self.c)["character_gem"], 0)
                offers = self.runs()
                self.assertEqual(offers[index], (0, 0))
                self.assertEqual([i for i, (price, _) in offers.items() if price == 0], [index])
                self.assert_rejected(self.c, 82812, 9997, **dict(start, dungeon_lev=2))
                # CreateDungeonByGem checks Gem >= OpenGem * dungeon_try_count.
                for _ in range(2):
                    self.assertEqual(self.send(self.c, 82812, **dict(start, buy_type="Gem")), scene)
                self.assertEqual(self.db.get_player("guest-A")["battle"]["expires"], expiry)
                self.send(self.c, 82816, achieve_update_datas=[])
                self.assertEqual(self.runs()[index], (2, 3600))
                self.assert_rejected(self.c, 82812, 302, **dict(start, buy_type="Gem"))
                self.assert_rejected(self.c, 82814, 9997, dungeon_index=index, dungeon_level=1)

    def test_stale_zero_gem_confirmation_cannot_charge(self):
        self.unlocked(gem=100)
        start = dict(dungeon_index=215003, dungeon_lev=1, buy_type="Gem")
        self.send(self.c, 82812, **start)
        self.clock.return_value += 1499
        self.assertEqual(self.runs()[215003], (0, 0))
        self.clock.return_value += 1
        self.reload()
        self.assert_rejected(self.c, 82812, 9997, **start)
        self.assertEqual(self.profile(self.c)["character_gem"], 50)
        self.assertEqual(self.runs()[215003], (1, 0))
        self.assertEqual(self.send(self.c, 82812, **start)["remain_gem"], 0)
        self.assertEqual(self.runs()[215003], (0, 0))
        self.send(self.c, 80407, quest_index=20000, quest_level=1)
        self.assert_rejected(self.c, 82812, 9997, **start)
        self.send(self.c, 80403, quest=[True] * 3)
        self.assertEqual(self.runs()[215003], (1, 0))

    def test_paid_revive_restarts_timer_without_accumulating_time(self):
        self.unlocked(gem=230)
        self.send(self.c, 82812, dungeon_index=215003, dungeon_lev=1, buy_type="Gem")
        revive = dict(use_type=305, trade_type=1)
        self.clock.return_value += 1499
        self.assertEqual(self.send(self.c, 82818, **revive)["remain_gem"], 120)
        self.clock.return_value += 1499
        self.reload()
        self.assertEqual(self.send(self.c, 82818, **revive)["remain_gem"], 0)
        self.clock.return_value += 1499
        self.reload()
        result = self.send(self.c, 82814, dungeon_index=215003, dungeon_level=1)
        self.assertEqual(result["reward_gold"], 4 * int(self.quests[215003, 1]["Gold"]))
        self.unlocked(gem=110)
        self.send(self.c, 82812, dungeon_index=215011, dungeon_lev=1, buy_type="Gem")
        self.clock.return_value += 10
        self.send(self.c, 82818, **revive)
        self.clock.return_value += 1500
        self.assert_rejected(self.c, 82814, 9997, dungeon_index=215011, dungeon_level=1)

    def test_ore_and_legacy_gear_survive_resuming_the_original_room(self):
        from QuestsHandlers.quests_bosscrack_handler import _itemdata_entry
        from QuestsHandlers.otherquests_handler import _dungeon_loot
        self.unlocked(gem=50)
        start = dict(dungeon_index=215002, dungeon_lev=1, buy_type="Gem")
        original = self.send(self.c, 82812, **start)
        room, = original["dungeonData"]
        self.assertEqual([b["drop_items"][0]["item_index"] for b in room["item_data"]], [96501]*2)
        gear, shard = _itemdata_entry(56500), _itemdata_entry(97002)
        with self.db.packet():
            session = self.db.get_player("guest-A")["dungeon_state"]["session"]
            for snapshot in (session["start"], original):
                old = snapshot["dungeonData"][0]
                for mob in old["monster_data"]:mob["drop_items"]=[]
                old["monster_data"][0]["drop_items"] = [gear]
                old["item_data"][0]["drop_items"] = [shard]
            session["loot"] = _dungeon_loot(session["start"]["dungeonData"])
        self.reload()
        self.assertEqual(self.send(self.c, 82812, **start), original)
        self.db._load()
        clear = dict(dungeon_index=215002, dungeon_level=1)
        self.assert_rejected(self.c, 82814, 306, **clear, items_drop=[gear, gear])
        won = self.send(self.c, 82814, **clear, items_drop=[gear, shard])
        self.assertCountEqual([slot["item_index"] for slot in won["get_items_drop"]], [56500, 97002])

    def test_uncollected_materials_not_granted_then_retry_at_new_grade(self):
        self.unlocked()
        self.db.add_item("guest-A", 97400, 2)
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = self.levels[7] - 1
        first = dict(dungeon_index=215001, dungeon_lev=1, buy_type="Item")
        from QuestsHandlers import scavenging
        with patch.object(scavenging._dungeon, "randrange",return_value=51):
            stage, = self.send(self.c, 82812, **first)["dungeonData"]
        self.assertEqual(len(stage["monster_data"]), 22)
        offered = [d["item_index"] for m in stage["monster_data"] for d in m["drop_items"]]
        self.assertEqual(sum(d["item_count"] for m in stage["monster_data"] for d in m["drop_items"] if d["item_index"]==97200),12)
        self.assertTrue(set(offered) <= {97002, 97102, 97200, 97351})
        self.assertIn(97351,offered)
        clear = dict(dungeon_index=215001, dungeon_level=1, quest=[False] * 5)
        for gear in (56500, 50000):
            self.assert_rejected(self.c, 82814, 306, **clear, items_drop=[dict(item_index=gear, item_count=1)])
        reply = self.send(self.c, 82814, items_drop=[], **clear)
        self.assertEqual(reply["get_items_drop"], [])
        self.assertEqual(reply["remain_exp"], 139 + 450)
        self.assertEqual(self.profile(self.c)["character_level"], 10)
        # DungeonMgr.ExitQuest(true) spends another key without a list request.
        retry = self.send(self.c, 82812, **dict(first, dungeon_lev=2))
        self.assertEqual(retry["item_data"]["item_count"], 0)
        self.check_scene(retry["dungeonData"][0], 215001, 2, self.quests[215001, 2])
        self.assert_rejected(self.c, 82814, 9997, **clear)
        self.send(self.c, 82816)
        self.reload()
        self.assertEqual(self.runs()[215001], (3, 3600))
        self.assertEqual(self.profile(self.c)["character_gold"], reply["remain_gold"])

    def test_success_rejects_impossible_ability_points_without_using_attempt(self):
        self.unlocked(gem=50)
        self.send(self.c, 82812, dungeon_index=215001, dungeon_lev=1, buy_type="Gem")
        clear = dict(dungeon_index=215001, dungeon_level=1)
        caps = {s["Type"]: int(s["MaxValue"]) for s in table("PlayerSkill")}
        for skill, field in (("Exp", "exp"), ("Gold", "gold"), ("Item", "item"), ("Tooth", "bone")):
            for bad in (-1, caps["AddReward" + skill] + 1, True, 2.5):
                self.assert_rejected(self.c, 82814, 9999, **clear, **{"add_reward_" + field: bad})
        self.send(self.c, 82814, **clear)
        self.assertEqual(self.runs()[215001], (2, 3600))

    def test_guide_reopen_matches_fresh_revive_popup_and_keeps_entry_limit(self):
        self.unlocked(gem=2810)
        start = dict(dungeon_index=215002, dungeon_lev=1, buy_type="Gem")
        revive = dict(use_type=305, trade_type=1)
        opening = self.send(self.c, 82812, **start)
        self.assertEqual(self.send(self.c, 82818, **revive)["remain_gem"], 2700)
        self.reload()
        self.assertEqual(self.runs()[215002], (0, 0))
        gems = 2700
        for death in range(1, 10):
            # The guide starts a fresh QuestRecorder. A retransmission alone
            # must never lower the next revive fee or replenish the limit.
            self.assertEqual(self.send(self.c, 82812, **start), dict(opening, remain_gem=gems))
            result = self.send(self.c, 82818, **revive)
            gems -= 60 * death
            self.assertEqual((result["remain_gem"], result["remain_count"]), (gems, 9 - death))
        self.assert_rejected(self.c, 82818, 502, **revive)
        self.send(self.c, 82816)
        self.assertEqual(self.profile(self.c)["character_gem"], 0)
