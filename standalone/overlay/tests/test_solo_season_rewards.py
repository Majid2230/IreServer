"""Solo rank awards over encrypted Android 2.5.1 requests and temporary saves."""
import csv
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


DAY = 86400
MONDAY = (1464 * 14 - 3) * DAY


class SoloSeasonRewards(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        calendar = self.enterContext(patch("QuestsHandlers.challenges.time"))
        self.enterContext(patch("QuestsHandlers.encounters.time", calendar))
        self.now = calendar.time
        self.now.return_value = MONDAY
        with (ROOT / "DB_Data/SystemData_Player.csv").open(encoding="utf-8-sig") as f:
            self.exp = {int(r["Level"]): int(r["Start_Exp"]) for r in csv.DictReader(f)}

    def hero(self, device="guest-A", level=1):
        self.c = self.create(device, "Hero" + device[-1])
        with self.db.packet():
            p = self.db.get_player(device)
            p["character_exp"] = self.exp[level]
            p["quests"]["cleared_map"] = {"20025:1": True, "20032:1": True}
        self.send(self.c, 80701)
        self.send(self.c, 80703)  # Clear the two starter letters.
        self.db.set_currency(device, gem=0, bone=50)

    def hunt(self, win=True):
        board = self.send(self.c, 80551)
        target = next(x for x in board["salvation_data"] if not x["isplay"])
        self.send(self.c, 80555, quest_index=29700, quest_level=1,
                  target_character_sn=target["character_sn"], use_bone=5)
        self.send(self.c, 80559 if win else 80561)

    def climb(self, win=True):
        board = self.send(self.c, 83101)
        index, league = 270001 + board["floor_status"], board["league_type"]
        self.send(self.c, 83103, despair_index=index, despair_lev=league)
        if win:
            self.send(self.c, 83105, despair_index=index, despair_level=league, clear_rank=1)
        else:
            self.send(self.c, 83107)

    def posts(self):
        return [p for p in self.send(self.c, 80701)["post_list"] if p["post_type"] in (110, 170)]

    def assert_prizes(self, cards, expected):
        self.assertEqual(len({p["post_sn"] for p in cards}), len(expected))
        self.assertTrue(all(p["day_count"] == 1 for p in cards))
        self.assertCountEqual([(p["post_type"], p["attach_type"], p["attach_item_index"],
                                p["attach_item_count"]) for p in cards], expected)

    def test_five_leagues_match_client_tables_and_each_has_one_visible_attachment_per_post(self):
        from QuestsHandlers.leagues import leagues
        rows = leagues()
        self.assertEqual([r["League"] for r in rows], [1, 2, 3, 4, 5])
        for league, row in enumerate(rows, 1):
            self.assertEqual(len(row), 19)
            self.assertTrue(all(type(v) is int for v in row.values()))
            for group in range(1, 7):
                self.assertGreater(row[f"RewardGroup{group}"], 0)
                self.assertEqual(row[f"GuildFameRewardGroup{group}"], 0)
                amount = row[f"PeroniaRewardGroup{group}"]
                self.assertTrue(amount > 0 if group < 6 else amount == 0)
            self.now.return_value = MONDAY
            self.hero("guest-" + str(league), 1 + 20 * (league - 1))
            self.hunt()
            self.climb()
            self.assertEqual(self.posts(), [])
            self.now.return_value += 14 * DAY
            cards = self.posts()
            currency, material = row["RewardGroup1"], row["PeroniaRewardGroup1"]
            self.assert_prizes(cards, [(110, 2, 0, currency), (110, 4, 97250, material),
                                       (170, 3, 0, currency), (170, 4, 97251, material)])
            claim = self.send(self.c, 80703)
            self.assertEqual((claim["remain_gem"], claim["remain_bone"]), (currency, currency + 45))
            refreshed = self.profile(self.c)
            self.assertEqual((refreshed["character_gem"], refreshed["character_bone"]),
                             (currency, currency + 45))
            self.assertEqual(claim["post_list"], [])
            self.assertFalse(self.send(self.c, 82507)["is_new_post"])
            self.assertCountEqual([(i["item_index"], i["get_item_count"]) for i in claim["item_list"]],
                                  [(97250, material), (97251, material)])

    def test_weekly_and_fortnightly_boundaries_reload_partial_claim_and_replay(self):
        self.hero()
        self.hunt()
        self.hunt()
        self.climb()
        self.climb()
        self.now.return_value += 3 * DAY - 1
        self.assertFalse(self.send(self.c, 82507)["is_new_post"])
        self.now.return_value += 1
        self.db._load()
        self.assertTrue(self.send(self.c, 82507)["is_new_post"])
        first = self.posts()
        self.assert_prizes(first, [(170, 3, 0, 100), (170, 4, 97251, 30)])
        other = self.send(self.c, 80551)
        self.assertEqual((other["remain_season_end_sec"], other["my_rank"]["total_point"]), (4 * DAY, 2))
        climb = self.send(self.c, 83101)
        self.assertEqual((climb["floor_status"], climb["soul_point"]), (0, 0))
        coins = next(p["post_sn"] for p in first if p["attach_type"] == 3)
        part = self.send(self.c, 80703, sn_list=[coins, coins])
        self.assertEqual((part["remain_bone"], part["item_list"]), (140, []))
        self.assertEqual(self.profile(self.c)["character_bone"], 140)
        self.assertEqual(part["post_list"], self.posts())
        self.assertEqual(len(part["post_list"]), 1)
        self.climb()
        self.now.return_value += 4 * DAY
        self.db._load()
        self.c, _ = self.login("guest-A")
        second = self.posts()
        self.assert_prizes(second, [(170, 4, 97251, 30), (170, 3, 0, 100), (170, 4, 97251, 30),
                                    (110, 2, 0, 100), (110, 4, 97250, 30)])
        self.assertEqual(self.posts(), second)
        serials = [p["post_sn"] for p in first + second]
        claim = self.send(self.c, 80703, sn_list=serials)
        self.assertEqual((claim["remain_bone"], claim["remain_gem"]), (240, 100))
        self.assertCountEqual([(i["item_index"], i["get_item_count"]) for i in claim["item_list"]],
                              [(97250, 30), (97251, 60)])
        self.db._load()
        replay = self.send(self.c, 80703, sn_list=serials)
        self.assertEqual((replay["remain_bone"], replay["remain_gem"], replay["item_list"]), (240, 100, []))
        refreshed = self.profile(self.c)
        self.assertEqual((refreshed["character_bone"], refreshed["character_gem"]), (240, 100))
        self.assertFalse(self.send(self.c, 82501)["is_new_post"])
        self.now.return_value += 42 * DAY
        self.assertEqual(self.posts(), [])

    def test_rank_reset_before_inbox_preserves_earned_league_and_skips_inactive_seasons(self):
        self.hero()
        self.hunt()
        self.climb()
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = self.exp[81]
        self.now.return_value += 56 * DAY
        next_hunt = self.send(self.c, 80551)
        self.assertEqual((next_hunt["league_type"], next_hunt["my_rank"]["total_point"]), (5, 0))
        self.hunt()
        self.assert_prizes(self.posts(), [(110, 2, 0, 100), (110, 4, 97250, 30),
                                          (170, 3, 0, 100), (170, 4, 97251, 30)])
        self.send(self.c, 80703)
        self.now.return_value += 14 * DAY
        self.assert_prizes(self.posts(), [(110, 2, 0, 300), (110, 4, 97250, 50)])

    def test_despair_last_floor_pays_played_league_on_direct_claim_all(self):
        self.hero()
        self.send(self.c, 83101)
        with self.db.packet():
            self.db.get_player("guest-A")["despair"]["floor"] = 49
        self.climb()
        self.assertEqual(self.send(self.c, 83101)["league_type"], 1)
        bone = self.profile(self.c)["character_bone"]
        self.now.return_value += 4 * DAY
        first = self.send(self.c, 80703)
        self.assertEqual(first["remain_bone"], bone + 100)
        material, = first["item_list"]
        self.assertEqual((material["item_index"], material["get_item_count"]), (97251, 30))
        self.assertEqual(self.send(self.c, 80703)["item_list"], [])
        self.assertEqual(self.posts(), [])

    def test_no_prizes_for_browsing_losses_or_legacy_results(self):
        self.hero()
        self.hunt(win=False)
        self.climb(win=False)
        self.now.return_value += 14 * DAY
        self.assertEqual(self.posts(), [])
        self.send(self.c, 80551)
        self.send(self.c, 83101)
        self.now.return_value += 14 * DAY
        self.assertEqual(self.posts(), [])
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.climb()
        self.now.return_value += 14 * DAY
        self.assertEqual(self.posts(), [])

    def test_legacy_season_epoch_preserves_climb_and_pays_exactly_once(self):
        self.hero()
        self.hunt()
        self.climb()
        with self.db.packet():
            p=self.db.get_player("guest-A")
            for mode,period in (("salvation",14),("despair",7)):
                record=p[mode]
                record.pop("period_days")
                record["solo_prize"]["season"]=(record["day"]+3)//period
        self.db._load()
        self.assertEqual(self.posts(),[])
        self.assertEqual(self.send(self.c,83101)["floor_status"],1)
        self.assertEqual(self.send(self.c,80551)["my_rank"]["total_point"],1)
        self.now.return_value+=3*DAY
        self.assertEqual(len(self.posts()),2)
        self.assertEqual(self.send(self.c,83101)["floor_status"],0)
        self.now.return_value+=4*DAY
        self.assertEqual(len(self.posts()),4)
        self.send(self.c,80703)
        self.now.return_value+=21*DAY
        self.assertEqual(self.posts(),[])
