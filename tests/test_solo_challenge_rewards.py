"""Challenge receipts against disposable encrypted Android 2.5.1 sessions."""
import csv
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


CLEAN = dict(isdamage=False, recovery_use_count=0, quest=[False] * 5)


def progress(index, count, grade=1):
    return dict(index=index, grade=grade, count=count)


class SoloChallengeRewards(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")

    def entry(self, index, pid=80901):
        return next(r for r in self.send(self.c, pid)["achievement_list"] if r["index"] == index)

    def count(self, index):
        return self.entry(index)["current_complete_count"]

    def unlock(self, *stages):
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"].update(
                {f"{stage}:1": True for stage in stages})

    def campaign(self, index=20001, **fields):
        self.send(self.c, 80407, quest_index=index, quest_level=1)
        return self.send(self.c, 80403, **fields)

    def test_ss_requires_positive_evidence_and_a_successful_eligible_attempt(self):
        spoof = [progress(123500, 200)]
        self.assertEqual(self.send(self.c, 80903, update_datas=spoof)["achieves"], [])
        self.assert_rejected(self.c, 80403, 9997, **CLEAN)
        self.campaign(20000, **CLEAN)
        self.send(self.c, 80407, quest_index=20001, quest_level=1)
        self.send(self.c, 80405, achieve_update_datas=spoof)
        self.assertEqual(self.count(120001), 0)
        for fields in ({}, {"isdamage": False}, {"recovery_use_count": 0},
                       dict(CLEAN, isdamage=True), dict(CLEAN, isdamage=0), dict(CLEAN, isdamage="false"),
                       dict(CLEAN, recovery_use_count=1), dict(CLEAN, recovery_use_count=False),
                       dict(CLEAN, revive_use_count=1)):
            result = self.campaign(**dict(fields, quest=[True] * 3, achieve_update_datas=spoof))
            self.assertEqual(result["clear_rank"], 2)
        self.assertEqual(self.count(123500), 0)
        self.assert_rejected(self.c, 80905, 801, achieve_data=spoof[0])
        win = self.campaign(**CLEAN, achieve_update_datas=spoof)
        self.assertEqual(win["clear_rank"], 1)
        goal, = [r for r in win["achieve_update_datas"] if r["index"] == 123500]
        self.assertEqual((goal["completed"], goal["current_complete_count"]), (True, 1))
        self.assert_rejected(self.c, 80403, 9997, **CLEAN)
        self.reload()
        self.assertEqual(self.campaign(isdamage=True, recovery_use_count=0)["clear_rank"], 5)
        history = self.send(self.c, 80409)["quest_info"]
        stage = next(q for q in history if q["quest_index"] == 20001)
        self.assertEqual(stage["clear_rank_info"][0]["clear_Rank"], 1)
        self.assertEqual(self.count(123500), 1)

    def test_saved_revives_override_clean_reports_and_despair_is_separate(self):
        self.unlock(20014, 20032, 20051)
        self.db.set_currency("guest-A", gem=500, bone=100)
        self.send(self.c, 80407, quest_index=20001, quest_level=1)
        self.send(self.c, 80221, use_type=305, trade_type=-1)
        self.reload()
        self.assertNotEqual(self.send(self.c, 80403, **CLEAN)["clear_rank"], 1)
        self.send(self.c, 82704, boss_index=176000, boss_grade=1)
        self.send(self.c, 80221, use_type=305, trade_type=1)
        self.assertNotEqual(self.send(self.c, 82710, **CLEAN)["clear_rank"], 1)
        self.send(self.c, 82812, dungeon_index=215001, dungeon_lev=1, buy_type="Gem")
        self.send(self.c, 82818, use_type=305, trade_type=1)
        result = self.send(self.c, 82814, **CLEAN, dungeon_index=215001, dungeon_level=1, revive_use_count=0)
        self.assertNotEqual(result["clear_rank"], 1)
        self.send(self.c, 83103, despair_index=270001, despair_lev=1)
        self.send(self.c, 83105, despair_index=270001, despair_level=1, clear_rank=1,
                  achieve_update_datas=[progress(123500, 1)])
        self.assertEqual(self.count(123500), 0)

    def test_all_four_eligible_modes_and_unclaimed_rank_milestones(self):
        self.unlock(20014, 20051, 20062)
        self.assertEqual(self.campaign(20063, **CLEAN)["clear_rank"], 1)
        self.send(self.c, 82704, boss_index=176000, boss_grade=1)
        self.assertEqual(self.send(self.c, 82710, **CLEAN)["clear_rank"], 1)
        self.send(self.c, 82812, dungeon_index=215001, dungeon_lev=1, buy_type="Gem")
        result = self.send(self.c, 82814, **CLEAN, dungeon_index=215001, dungeon_level=1, revive_use_count=0)
        self.assertEqual(result["clear_rank"], 1)
        for previous in range(3, 11):
            win = self.campaign(**CLEAN, achieve_update_datas=[progress(123500, previous)])
            entry, = [a for a in win["achieve_update_datas"] if a["index"] == 123500]
            self.assertEqual(entry["current_complete_count"], previous + 1)
        self.reload()
        self.assertEqual(self.entry(123500, 80103)["current_complete_count"], 11)
        self.assertEqual(self.count(121200), 11)
        gems = self.profile(self.c)["character_gem"]
        for grade, earned in ((1, 30), (2, 105)):
            claim = progress(123500, 11, grade)
            receipt = self.send(self.c, 80905, achieve_data=claim)
            self.assertEqual(receipt["achieve_data"], progress(123500, 11, grade + 1))
            self.assertEqual(receipt["remain_gem"], gems + earned)
            self.reload()
            self.assert_rejected(self.c, 80905, 801, achieve_data=claim)
        self.assertFalse(self.entry(123500)["completed"])

    def test_unclaimed_daily_milestones_and_expansion_key_use_the_final_cap(self):
        tracker = progress(120000, 10)
        self.send(self.c, 80903, update_datas=[tracker])
        self.assert_rejected(self.c, 80905, 801, achieve_data=tracker)
        with (ROOT / "DB_Data/SystemData_Achievement.csv").open(encoding="utf-8-sig") as stream:
            reports = [progress(int(r["Index"]), int(r["SubjectCount"])) for r in csv.DictReader(stream)
                       if 120001 <= int(r["Index"]) <= 120011]
        self.send(self.c, 80903, update_datas=reports)
        self.send(self.c, 80905, achieve_data=reports[0])
        self.send(self.c, 80903, update_datas=[tracker])
        self.assertEqual(self.count(120000), 10)
        sn = self.db.add_item("guest-A", 97400, 2)["inven_sn"]
        gems = self.profile(self.c)["character_gem"]
        for grade, accumulated in ((1, 30), (2, 100), (3, 100)):
            claim = progress(120000, 10, grade)
            receipt = self.send(self.c, 80905, achieve_data=claim)
            self.assertEqual(receipt["remain_gem"], gems + accumulated)
            self.assertEqual(receipt["achieve_data"], progress(120000, 10, grade + 1))
            self.reload()
            self.assert_rejected(self.c, 80905, 801, achieve_data=claim)
        key = receipt["item"]
        self.assertEqual((key["inven_sn"], key["item_count"], key["get_item_count"]), (sn, 3, 1))
        self.clock.return_value += 86400
        self.reload()
        self.assertEqual(self.count(120000), 0)
        self.assertEqual(self.inventory(self.c)[sn]["item_count"], 3)

    def test_buff_facilities_do_not_credit_production_and_amber_delta_matches_android(self):
        self.unlock(20012, 20018, 20039, 20047)
        for index in (185000, 185040):
            self.send(self.c, 82205, index=index)
        self.assertEqual(self.count(120011), 0)
        for count, index in enumerate((185010, 185020, 185030), 1):
            self.send(self.c, 82205, index=index)
            self.assert_rejected(self.c, 82205, 1007, index=index)
            self.assertEqual(self.count(120011), count)
        self.reload()
        claim = progress(120011, 3)
        item = self.send(self.c, 80905, achieve_data=claim)["item"]
        self.assertEqual((item["item_index"], item["item_count"], item["get_item_count"]), (97200, 26, 20))
        self.reload()
        self.assertEqual(self.inventory(self.c)[item["inven_sn"]]["item_count"], 26)
        self.assert_rejected(self.c, 80905, 801, achieve_data=claim)

    def test_full_inventory_preserves_raid_daily_until_a_slot_is_free(self):
        self.db.set_currency("guest-A", bone=10)
        target = self.send(self.c, 82603, expedition_index=185010)["target_list"][0]
        self.send(self.c, 82605, expedition_index=185010, target_character_sn=target["character_sn"])
        self.send(self.c, 82611)
        first = self.db.add_item("guest-A", 97200, 995)["inven_sn"]
        capacity = self.db.get_player("guest-A")["inven_index"]
        spare = self.db.add_item("guest-A", 45000, capacity - len(self.inventory(self.c)))
        claim = progress(120009, 1)
        self.assert_rejected(self.c, 80905, 324, achieve_data=claim)
        self.reload()
        self.db.consume_inventory_slot("guest-A", spare["inven_sn"], 1)
        item = self.send(self.c, 80905, achieve_data=claim)["item"]
        self.assertNotEqual(item["inven_sn"], first)
        self.assertEqual((item["item_index"], item["item_count"], item["get_item_count"]), (97200, 10, 10))
        self.reload()
        self.assertEqual(self.inventory(self.c)[first]["item_count"], 995)
        self.assertEqual(self.inventory(self.c)[item["inven_sn"]], item)
        self.assert_rejected(self.c, 80905, 801, achieve_data=claim)

    def test_batch_upgrade_credits_consumed_stones_once(self):
        self.campaign()
        stone, = self.send(self.c, 80411)["item_list"]
        weapon = next(s for s in self.inventory(self.c).values() if s["item_index"] == 45000)
        self.send(self.c, 80211, inven_sn=weapon["inven_sn"], item_index=45000, level_point=0, ugr_stone=[stone])
        self.assertEqual(self.count(120004), 3)
        self.send(self.c, 80903, update_datas=[progress(120004, 3)])
        self.reload()
        self.assertEqual(self.count(120004), 3)
