"""Offline Android 251 challenge progression, using only disposable saves."""
import csv
import json
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


DAY = 86400
DATA = ROOT / "DB_Data"


def rows(name):
    with (DATA / f"SystemData_{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


class SoloChallenges(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.quests = {(int(r["Index"]), int(r["QuestLevel"])): r for r in rows("Quest")}
        cls.experience = {int(r["Level"]): int(r["Start_Exp"]) for r in rows("Player")}
        cls.scenes = {}
        # Repeated build entries use the first matching scene in Android.
        for _, scene, objects in json.loads((DATA / "Android251_Spawners.json").read_text())["levels"]:
            cls.scenes.setdefault(scene, {r[2]: (r[1], r[4]) for r in objects if r[3]})

    def setUp(self):
        super().setUp()
        solo = patch.dict(os.environ, IRE_SOLO="1")
        solo.start()
        self.addCleanup(solo.stop)
        # Keep the simulated event calendar out of lazily imported modules.
        clock = patch("QuestsHandlers.challenges.time")
        calendar = clock.start()
        self.addCleanup(clock.stop)
        timer = patch("QuestsHandlers.encounters.time", calendar)
        timer.start()
        self.addCleanup(timer.stop)
        self.clock = calendar.time
        self.clock.return_value = 20500 * DAY + 7200
        self.c = self.create()

    def seed(self, level):
        with self.db.packet():
            p = self.db.get_player("guest-A")
            p["character_exp"] = self.experience[level]
            p["quests"]["cleared_map"] = {"20025:1": True, "20032:1": True}

    def last_despair_ticket(self):
        self.seed(19)
        req = dict(despair_index=270001, despair_lev=1)
        for spent in range(1, 5):
            self.send(self.c, 83103, **req)
            self.send(self.c, 83107)
            self.assertEqual(self.send(self.c, 83101)["try_count"], spent)
        stage = self.send(self.c, 83103, **req)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.send(self.c, 83101)["try_count"], 4)
        self.assertEqual(self.db.get_player("guest-A")["despair"]["tries"], 5)
        return req, stage

    def test_last_despair_ticket_reopens_and_success_is_once(self):
        with patch("time.time", self.clock):
            echo = self.send(self.c, 82205, index=185040)["get_buff"]
            self.clock.return_value += echo["remain_sec"] - 1
            req, stage = self.last_despair_ticket()
            self.assertEqual(stage["character_buff"], [dict(type=101, remain_sec=1)])
            expires = self.db.get_player("guest-A")["battle"]["expires"]
            self.clock.return_value += 10
            for _ in range(2):
                self.assertEqual(self.send(self.c, 83103, **req), dict(stage, character_buff=[]))
                self.assertEqual(self.send(self.c, 83101)["try_count"], 4)
                self.assertEqual(self.db.get_player("guest-A")["battle"]["expires"], expires)
            clear = dict(despair_index=270001, despair_level=1, clear_rank=1)
            result = self.send(self.c, 83105, **clear)
            self.assertEqual((result["reward_exp"], result["reward_gold"]), (216, 362))
            self.db._load()
            self.assert_rejected(self.c, 83105, 9997, **clear)
            self.assert_rejected(self.c, 83103, 1018, **req)
            state = self.send(self.c, 83101)
            self.assertEqual((state["floor_status"], state["try_count"], state["soul_point"]), (1, 0, 1))

    def test_last_despair_ticket_failure_and_expiry_consume_the_attempt(self):
        for expired in (False, True):
            req, stage = self.last_despair_ticket()
            self.assertEqual(self.send(self.c, 83103, **req), stage)
            if expired:
                self.clock.return_value = self.db.get_player("guest-A")["battle"]["expires"]
            else:
                self.send(self.c, 83107)
            self.db._load()
            self.assertEqual(self.send(self.c, 83101)["try_count"], 5)
            self.assert_rejected(self.c, 83107, 9997)
            self.assert_rejected(self.c, 83103, 1017, **req)
            self.send(self.c, 83111)
            self.assertEqual(self.send(self.c, 83101)["try_count"], 0)

    def test_last_despair_attempt_does_not_consume_next_days_tickets(self):
        self.clock.return_value = 20501 * DAY - 5
        req, stage = self.last_despair_ticket()
        self.clock.return_value += 6
        self.assertEqual(self.send(self.c, 83101)["try_count"], 0)
        self.assertEqual(self.send(self.c, 83103, **req), stage)
        self.send(self.c, 83107)
        self.assertEqual(self.send(self.c, 83101)["try_count"], 0)
        self.send(self.c, 83103, **req)
        self.assertEqual(self.send(self.c, 83101)["try_count"], 1)

    def test_salvation_after_restoring_only_a_higher_story_difficulty(self):
        self.db.set_currency("guest-A", bone=5)
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"] = {"20025:2": True}
        self.db._load()
        c, _ = self.login("guest-A")
        sn = self.send(c, 80551)["salvation_data"][0]["character_sn"]
        self.send(c, 80555, target_character_sn=sn, use_bone=5, quest_index=29700, quest_level=1)
        self.send(c, 80559)
        self.assertEqual(self.send(c, 80551)["my_rank"]["win_count"], 1)

    def test_despair_after_restoring_only_a_higher_story_difficulty(self):
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"] = {"20032:5": True}
        self.db._load()
        c, _ = self.login("guest-A")
        self.send(c, 83103, despair_index=270001, despair_lev=1)
        self.send(c, 83105, despair_index=270001, despair_level=1, clear_rank=1)
        self.assertEqual(self.send(c, 83101)["floor_status"], 1)

    def test_story_unlocks_at_the_two_task_viewer_gates(self):
        c = self.c
        self.db.set_currency("guest-A", bone=5)
        for index in range(20000, 20033):
            if index == 20025:
                sn = self.send(c, 80551)["salvation_data"][0]["character_sn"]
                self.assert_rejected(c, 80555, 403, target_character_sn=sn, use_bone=5,
                                     quest_index=29700, quest_level=1)
            if index == 20032:
                self.assert_rejected(c, 83103, 403, despair_index=270001, despair_lev=1)
            self.send(c, 80407, quest_index=index, quest_level=1)
            self.send(c, 80403, quest=[True]*3+[False]*2)
            if index == 20025:
                sn = self.send(c, 80551)["salvation_data"][0]["character_sn"]
                self.send(c, 80555, target_character_sn=sn, use_bone=5, quest_index=29700, quest_level=1)
                self.send(c, 80559)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 83101)["league_type"], 1)
        self.send(c, 83103, despair_index=270001, despair_lev=1)
        self.send(c, 83105, despair_index=270001, despair_level=1, clear_rank=1)
        self.assertEqual(self.send(c, 83101)["floor_status"], 1)
        self.assertEqual(self.send(c, 80551)["my_rank"]["win_count"], 1)

    def test_all_250_floors_in_level_leagues_and_rank_bonuses(self):
        c = self.c
        for league in range(1, 6):
            self.seed(1 + (league - 1) * 20)
            if league > 1:
                self.clock.return_value += 3 * DAY
            self.assertEqual(self.send(c, 83101)["league_type"], league)
            profile = self.profile(c)
            exp, gold, souls = profile["character_exp"], profile["character_gold"], 0
            for floor in range(1, 51):
                index = 270000 + floor
                row = self.quests[index, league]
                scene = self.scenes[str(index)]
                self.assertEqual(row["QuestType"], "Despair")
                state = self.send(c, 83101)
                self.assertEqual((state["league_type"], state["floor_status"], state["try_count"],
                                  state["soul_point"], state["my_rank"]), (league, floor-1, 0, souls, 1))
                req = dict(despair_index=index, despair_lev=league)
                stage = self.send(c, 83103, **req)
                if floor == 1:
                    self.db._load()
                    self.assertEqual(self.send(c, 83103, **req), stage)
                    self.assertEqual(self.send(c, 83101)["try_count"], 1)
                    self.assert_rejected(c, 83103, 1018, **dict(req, despair_index=index+1))
                    self.assert_rejected(c, 83103, 1018, **dict(req, despair_lev=league+1))
                expected = set(map(int, row["Monsters"].split(","))) - {0}
                for actor in stage["monster_data"]:
                    script, _ = scene[actor["uid"]]
                    self.assertEqual(actor["spawner_type"], 1)
                    if script == "FairySpawner":
                        self.assertEqual(actor["index"], 300001+(league-1)*10000+(floor-1)//10)
                    else:
                        self.assertEqual(script, "MonsterSpawner")
                        self.assertIn(actor["index"], expected)
                for obj in stage["object_data"]:
                    self.assertEqual(scene[obj["uid"]][0], "SealStoneSpawner")
                    self.assertEqual(obj["spawner_type"], 5)
                actors = stage["comrade_data"]
                self.assertEqual(len({a["comrade_data"]["character_sn"] for a in actors}), len(actors))
                for actor in actors:
                    script = {3: "CorruptSpawner", 4: "DespairCompanionSpawner"}[actor["spawner_type"]]
                    self.assertEqual(scene[actor["uid"]][0], script)
                    self.assertTrue(actor["comrade_data"]["character_name"].startswith("NPC "))
                    self.assertGreaterEqual(len(actor["comrade_data"]["wear_item"]), 6)
                if floor % 10 == 9:
                    self.assertIn(3, [a["spawner_type"] for a in actors])
                rank = 1 + (floor-1) % 6
                args = dict(despair_index=index, despair_level=league, clear_rank=rank)
                result = self.send(c, 83105, **args)
                paid = 2 * int(row["Gold"]) * (2 if floor in (5,10,15,20,25,30,35,38,40,45,50) else 1)
                gold += paid
                exp += 2 * int(row["EXP"])
                # DespairSuccess displays floor(base * bonus) in addition to base.
                souls += league + int(league * (0.3, 0.2, 0.15, 0.1, 0.05, 0)[rank-1])
                self.assertEqual((result["remain_gold"], result["remain_exp"]), (gold, exp))
                self.assertEqual((result["reward_gold"], result["reward_exp"]), (paid, 2 * int(row["EXP"])))
                if floor == 50:
                    self.assert_rejected(c, 83105, 9997, **args)
                    self.assert_rejected(c, 83103, 1018, **req)
                    self.db._load()
                    c, _ = self.login("guest-A")
                    final = self.send(c, 83101)
                    self.assertEqual((final["league_type"],final["floor_status"],final["soul_point"]),
                                     (league, 50, souls))
        board, = self.send(c, 83109, league_type=5)["rank_list"]
        self.assertEqual((board["soul_point"], board["last_floor"], board["rank_no"]), (souls, 50, 1))
        self.assertEqual(self.send(c, 83109, league_type=4)["rank_list"], [])
        self.assertEqual(self.db.list_players(), ["guest-A"])
        self.clock.return_value += self.send(c, 83101)["remaind_sec"]
        reset = self.send(c, 83101)
        self.assertEqual((reset["floor_status"], reset["soul_point"], reset["remaind_sec"]), (0, 0, 3*DAY))

    def test_despair_failure_reset_and_paid_consumables(self):
        self.seed(61)
        c = self.c
        self.db.set_currency("guest-A", bone=5, gem=120)
        req = dict(despair_index=270001, despair_lev=4)
        self.send(c, 83103, **req)
        self.assertEqual(self.send(c, 83113, use_type=307, trade_type=2)["remain_count"], 0)
        self.assert_rejected(c, 83113, 1010, use_type=307, trade_type=2)
        self.assertEqual(self.send(c, 83113, use_type=305, trade_type=1)["remain_gem"], 0)
        self.assert_rejected(c, 83113, 502, use_type=305, trade_type=1)
        args = dict(despair_index=270001, despair_level=4, clear_rank=1)
        self.assert_rejected(c, 83105, 9999, **dict(args, clear_rank=7))
        self.assert_rejected(c, 83105, 9999, **args, add_reward_gold=101)
        self.send(c, 83105, **args)
        self.assertEqual(self.send(c, 83101)["soul_point"], 5)
        next_req = dict(req, despair_index=270002)
        for _ in range(5):
            self.send(c, 83103, **next_req)
            self.assert_rejected(c, 83111, 1018)
            self.send(c, 83107)
            self.assert_rejected(c, 83107, 9997)
        self.assert_rejected(c, 83103, 1017, **next_req)
        self.assertEqual(self.send(c, 83111)["remain_gem"], 0)
        self.assert_rejected(c, 83111, 1018)
        state = self.send(c, 83101)
        self.assertEqual((state["floor_status"], state["soul_point"], state["try_count"],
                          state["reset_count"], state["league_type"]), (0, 5, 0, 1, 4))
        self.send(c, 83103, **req)
        self.send(c, 83105, **args)
        self.clock.return_value += state["remaind_sec"]
        next_week = self.send(c, 83101)
        self.assertEqual((next_week["soul_point"], next_week["reset_count"]), (0, 0))

    def test_all_salvation_scenes_and_leagues(self):
        c = self.c
        self.db.set_currency("guest-A", bone=50)
        for n, level in enumerate((20, 21, 40, 41, 60, 61, 80, 81, 90, 1)):
            self.seed(level)
            index = 29700+n
            league = (1, 2, 2, 3, 3, 4, 4, 5, 5, 1)[n]
            state = self.send(c, 80551)
            self.assertEqual(state["league_type"], league)
            self.assertEqual(state["my_rank"]["total_point"], 0)
            if n:
                self.assertEqual(state["remain_season_end_sec"], 7*DAY)
            sn = state["salvation_data"][0]["character_sn"]
            req = dict(quest_index=index, quest_level=1, target_character_sn=sn, use_bone=5)
            self.assert_rejected(c, 80555, 401, **dict(req, quest_level=2))
            self.assert_rejected(c, 80555, 9999, **dict(req, use_bone=4))
            start = self.send(c, 80555, **req)
            self.assertEqual(start["remain_bone"], 50 - 5*(n+1))
            actor = start["corrupt_data"]
            self.assertEqual(self.scenes[str(index)][actor["uid"]][0], "CorruptSpawner")
            self.assertEqual(actor["comrade_data"]["character_sn"], sn)
            self.assert_rejected(c, 80559, 9999, add_reward_exp=201)
            result = self.send(c, 80559, add_reward_exp=0, quest=[False]*5)
            self.assertEqual((result["get_fame"], result["remain_fame"], result["my_rank"]), (1, 1, 1))
            self.assertEqual(result["remain_season_end_sec"], state["remain_season_end_sec"])
            self.assertEqual(self.send(c, 80553, league_type=league)["rank_list"][0]["win_count"], 1)
            self.assertEqual(self.send(c, 80553, league_type=league%5+1)["rank_list"], [])
            self.clock.return_value += state["remain_season_end_sec"]

    def blood_mail(self):
        return [p for p in self.send(self.c, 80701)["post_list"] if p["post_type"] == 8]

    def test_all_ten_blood_memory_rotations_loadouts_gold_and_post_settlement(self):
        c = self.c
        self.seed(49)
        self.assert_rejected(c, 82101, 9996, bm_index=177000)
        self.seed(50)
        self.db.set_currency("guest-A", bone=50)
        gold = self.profile(c)["character_gold"]
        for n in range(10):
            index = 177000+n
            row = self.quests[index, 1]
            event = self.send(c, 82501)["bloodmemory"]
            self.assertEqual((event["status"], event["bm_index"]), (1, index))
            self.assert_rejected(c, 82101, 513, bm_index=177000+(n+1)%10)
            self.assertEqual(self.send(c, 82111, bm_index=index)["myrank"]["try_count"], 0)
            start = self.send(c, 82101, bm_index=index)
            self.assertEqual(start["remain_bone"], 50 - n*5)
            slots = [int(x) for x in row["Monsters"].split(",")]
            expected = {uid: slots[int(name.split("_")[1])-1]
                        for uid, (script, name) in self.scenes[str(index)].items() if script == "BossSpawner"}
            actual = {boss["uid"]: boss["index"] for boss in start["boss_data"] if boss["spawner_type"] == 2}
            self.assertEqual(actual, {k: v for k, v in expected.items() if v}, index)
            self.db._load()
            self.assertEqual(self.send(c, 82101, bm_index=index), start)
            self.assert_rejected(c, 82107, 9999, play_time_sec=601.0)
            self.assert_rejected(c, 82107, 306, play_time_sec=15.0, items_drop=[dict(item_index=97200, item_count=1)])
            win = self.send(c, 82107, play_time_sec=40.5)
            gold += int(row["Gold"])
            self.assertEqual((win["get_gold"], win["remain_gold"], win["total_remain_items"]), (300000, gold, []))
            self.assert_rejected(c, 82107, 9997, play_time_sec=40.5)
            second = self.send(c, 82101, bm_index=index)
            self.assertEqual(second["remain_bone"], 50-(n+1)*5)
            record = self.send(c, 82107, play_time_sec=20.75)
            self.assertEqual((record["get_gold"], record["remain_gold"], record["rank"]), (0, gold, 1))
            mine = self.send(c, 82111, bm_index=index)["myrank"]
            self.assertEqual((mine["try_count"], mine["clear_time"], mine["try_count_new_record"]), (2, 20.75, 2))
            self.assertEqual(self.send(c, 82109, bm_index=index)["ranks"], [mine])
            self.assertEqual(self.blood_mail(), [])
            self.clock.return_value += event["remain_sec"]
            self.db._load()
            letter, = self.blood_mail()
            self.assertEqual((letter["quest_index"], letter["attach_item_index"], letter["attach_item_count"]),
                             (index, 97200, 20))
            self.assertEqual(self.blood_mail(), [letter])
            claim = dict(sn_list=[letter["post_sn"]])
            item, = self.send(c, 80703, **claim)["item_list"]
            self.assertEqual((item["item_index"], item["get_item_count"]), (97200, 20))
            self.db._load()
            self.assertEqual(self.send(c, 80703, **claim)["item_list"], [])
            self.assertEqual(self.blood_mail(), [])
        self.assertEqual(self.send(c, 82501)["bloodmemory"]["bm_index"], 177000)
        self.assertEqual(self.send(c, 82101, bm_index=177000)["remain_bone"], 0)

    def test_paid_blood_memory_reopen_updates_buffs_and_balances_without_recharging(self):
        c = self.c
        self.seed(50)
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20039:1"] = True
            self.db.set_currency("guest-A", bone=5, gold=0)
        with patch("time.time", self.clock):
            self.send(c, 82205, index=185000)
            self.clock.return_value += 599
            self.send(c, 82101, bm_index=177000)
            self.send(c, 82105)
            paid = self.send(c, 82101, bm_index=177000)
            self.assertEqual(paid["character_buff"], [dict(type=225, remain_sec=1)])
            self.assertEqual((paid["remain_bone"], paid["remain_gold"]), (0, 0))
            expires = self.db.get_player("guest-A")["battle"]["expires"]
            self.clock.return_value += 2
            self.db._load()
            c, _ = self.login("guest-A")
            self.send(c, 82205, index=185010)
            self.send(c, 82205, index=185020)
            retry = self.send(c, 82101, bm_index=177000)
            self.assertEqual(retry, dict(paid, character_buff=[], remain_gold=8000, remain_bone=21))
            self.assertEqual(self.db.get_player("guest-A")["battle"]["expires"], expires)
            self.assertEqual(self.send(c, 82107, play_time_sec=2.0)["remain_gold"], 300000 + 8000)
            self.assertEqual(self.send(c, 82111, bm_index=177000)["myrank"]["try_count"], 2)
            self.assertEqual(self.profile(c)["character_bone"], 21)

    def test_blood_memory_reopen_price_preserves_record_and_next_paid_start(self):
        self.seed(63)
        self.db.set_currency("guest-A", bone=15, gold=0)
        args = dict(bm_index=177000)
        c = self.c
        first = self.send(c, 82101, **args)
        self.assertEqual(first["remain_bone"], 15)
        self.assertEqual(self.send(c, 82111, **args)["myrank"]["try_count"], 0)
        self.assertEqual(self.send(c, 82101, **args), first)
        self.assertEqual(self.send(c, 82107, play_time_sec=60.0)["get_gold"], 300000)
        self.assertEqual(self.send(c, 82111, **args)["myrank"]["try_count"], 1)
        paid = self.send(c, 82101, **args)
        self.assertEqual(paid["remain_bone"], 10)
        self.db._load()
        c, _ = self.login("guest-A")
        for _ in range(2):
            menu = self.send(c, 82111, **args)
            self.assertEqual(menu["myrank"]["try_count"], 0)
            self.assertEqual(menu["myrank"]["try_count_new_record"], 1)
            rank, = self.send(c, 82109, **args)["ranks"]
            self.assertEqual((rank["try_count"], rank["clear_time"]), (2, 60.0))
            self.assertEqual(self.send(c, 82101, **args), paid)
        self.send(c, 82105)
        self.assertEqual(self.send(c, 82111, **args)["myrank"]["try_count"], 2)
        self.assertEqual(self.send(c, 82101, **args)["remain_bone"], 0)
        self.assertEqual(self.send(c, 82107, play_time_sec=55.0)["get_gold"], 0)
        self.assert_rejected(c, 82107, 9997, play_time_sec=55.0)
        self.assertEqual(self.send(c, 82111, **args)["myrank"]["try_count_new_record"], 3)

    def test_blood_memory_stale_free_price_cannot_charge_or_survive_rollover(self):
        self.seed(63)
        self.db.set_currency("guest-A", bone=5)
        c = self.c
        self.send(c, 82101, bm_index=177000)
        self.assertEqual(self.send(c, 82111, bm_index=177000)["myrank"]["try_count"], 0)
        self.clock.return_value = self.db.get_player("guest-A")["battle"]["expires"]
        self.db._load()
        self.assert_rejected(c, 82101, 9997, bm_index=177000)
        self.assertEqual(self.profile(c)["character_bone"], 5)
        self.assertEqual(self.send(c, 82111, bm_index=177000)["myrank"]["try_count"], 1)
        self.assertEqual(self.send(c, 82101, bm_index=177000)["remain_bone"], 0)
        self.assertEqual(self.send(c, 82111, bm_index=177000)["myrank"]["try_count"], 0)
        self.clock.return_value += self.send(c, 82501)["bloodmemory"]["remain_sec"]
        self.assert_rejected(c, 82101, 513, bm_index=177000)
        self.assertEqual(self.send(c, 82101, bm_index=177001)["remain_bone"], 0)
        self.clock.return_value += 9 * (DAY//3)
        self.assertEqual(self.send(c, 82101, bm_index=177000)["remain_bone"], 0)

    def test_blood_memory_entry_before_deadline_and_midnight_finish(self):
        c = self.c
        self.seed(50)
        self.db.set_currency("guest-A", bone=4)
        self.send(c, 82101, bm_index=177000)
        self.send(c, 82105)
        self.assert_rejected(c, 82101, 317, bm_index=177000)
        self.assert_rejected(c, 82107, 9997, play_time_sec=5.0)
        self.clock.return_value += self.send(c, 82501)["bloodmemory"]["remain_sec"]
        self.assertEqual(self.blood_mail(), [])
        self.clock.return_value += DAY//3 - 5
        self.send(c, 82101, bm_index=177001)
        self.clock.return_value += 60
        self.db._load()
        self.assertEqual(self.send(c, 82501)["bloodmemory"]["bm_index"], 177002)
        self.assertEqual(self.send(c, 82111, bm_index=177001)["myrank"]["try_count"], 0)
        win = self.send(c, 82107, play_time_sec=57.5)
        self.assertEqual((win["rank"], win["quest_index"], win["get_gold"]), (1, 177001, 300000))
        self.assert_rejected(c, 82107, 9997, play_time_sec=57.5)
        c, _ = self.login("guest-A")
        self.assertEqual([m["quest_index"] for m in self.blood_mail()], [177001])
        self.send(c, 82101, bm_index=177002)
        self.clock.return_value += 601
        self.assert_rejected(c, 82107, 9997, play_time_sec=58.0)

    def test_preserve_unclaimed_daily_prize_and_one_live_ticket(self):
        self.seed(64)
        self.db.set_currency("guest-A",bone=30)
        index=177000
        self.send(self.c,82101,bm_index=index)
        self.send(self.c,82107,play_time_sec=60.)
        paid=self.send(self.c,82101,bm_index=index)
        with self.db.packet():
            player=self.db.get_player("guest-A")
            rec=player["blood_records"][str(index)]
            rec["day"]//=3
            rec.pop("rotation_sec")
            rec.pop("winner_count")
        self.db._load()
        self.assertFalse(self.blood_mail())
        self.assertEqual(self.send(self.c,82101,bm_index=index),paid)
        self.assertEqual(self.send(self.c,82107,play_time_sec=54.)["get_gold"],0)
        self.clock.return_value+=28800
        letter,=self.blood_mail()
        self.assertEqual((letter["attach_item_index"],letter["attach_item_count"]),(97200,1))
        self.db._load()
        self.assertEqual(self.blood_mail(),[letter])
