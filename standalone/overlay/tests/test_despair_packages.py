"""Bridge of Despair floor rewards through the encrypted Android interface."""
from collections import Counter
import csv
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class DespairPackages(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        data = ROOT / "DB_Data"
        with (data / "SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.items = {int(row["Index"]) for row in csv.DictReader(f)}
        # Read the named milestones independently of the package-number rule.
        names = ("브론즈", "실버", "골드", "플래티넘", "얼티밋")
        milestones = {f"절망의 나락 {name} {floor}단계": (league, floor)
                      for league, name in enumerate(names, 1) for floor in range(5, 51, 5)}
        with (data / "SystemData_Package.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.packages = {milestones[row["Name"]]: row for row in csv.DictReader(f) if row["Name"] in milestones}

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20032:1"] = True
        self.assertEqual(self.send(self.c, 83101)["league_type"], 1)

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.db.list_players(), ["guest-A"])

    def totals(self):
        totals = Counter()
        for slot in self.inventory(self.c).values():
            totals[slot["item_index"]] += slot["item_count"]
        return totals

    def test_fifty_package_ids_previews_and_exact_inventory_across_leagues(self):
        from QuestsHandlers.despair_prizes import package_id
        from scripts.local_tables import despair
        self.assertEqual(len(self.packages), 50)
        # Match the numeric keys from the Unity quest rows. The builder
        # also forwards a Boss field that is absent from this CSV export.
        with (ROOT / "DB_Data/SystemData_Quest.csv").open(encoding="utf-8-sig", newline="") as f:
            quests = [dict(q, QuestType=11, Boss=0, Index=int(q["Index"]), QuestLevel=int(q["QuestLevel"]))
                      for q in csv.DictReader(f) if q["QuestType"] == "Despair"]
        floors = [r for r in despair(quests) if r["QuestLevel"] <= 5]
        for league in range(1, 6):
            self.assertEqual([(r["Name"], r["QuestIndex"]) for r in floors if r["QuestLevel"] == league],
                             [(number, 270000 + number) for number in range(1, 51)])
        previews = {(q["QuestIndex"], q["QuestLevel"]): (q["RewardItemIndex"], q["RewardItemAmount"])
                    for q in floors}
        self.assertEqual(len(previews), 250)
        expected = self.totals()
        awarded = set()
        from player_db import _level_starts
        for league in range(1, 6):
            with self.db.packet():
                self.db.get_player("guest-A")["character_exp"] = _level_starts()[20*(league-1)]
            if league > 1:
                self.clock.return_value += 7 * 86400
            self.assertEqual(self.send(self.c, 83101)["league_type"], league)
            for floor in range(1, 51):
                index = 270000 + floor
                row = self.packages.get((league, floor))
                package = package_id(index, league)
                self.assertEqual(package, int(row["Index"]) if row else 0)
                self.assertEqual(previews[index, league], (package, int(bool(row))))
                start = dict(despair_index=index, despair_lev=league)
                stage = self.send(self.c, 83103, **start)
                if floor == 5:
                    self.reload()
                    self.assertEqual(stage, self.send(self.c, 83103, **start))
                clear = dict(despair_index=index, despair_level=league, clear_rank=1)
                slots = self.send(self.c, 83105, **clear)["total_remain_items"]
                if not row:
                    self.assertEqual(slots, [])
                    continue
                self.assertEqual(row["RewardType"], "Item")
                item, amount = int(row["ItemIndex"]), int(row["RewardAmount"])
                self.assertIn(item, self.items)
                self.assertGreater(amount, 0)
                expected[item] += amount
                slot, = slots
                self.assertEqual((slot["item_index"], slot["item_count"], slot["get_item_count"]),
                                 (item, expected[item], amount))
                self.assert_rejected(self.c, 83105, 9997, **clear)
                awarded.add(package)
            self.reload()
            self.assertEqual(self.totals(), expected)
        self.assertEqual(len(awarded), 50)
        self.assertTrue(awarded.isdisjoint(range(139995, 140005)))
        for index, league in ((270000, 1), (270055, 5), (270005, 0), (270005, 9)):
            self.assertEqual(package_id(index, league), 0)

    def test_rejected_win_preserves_attempt_and_success_reports_every_changed_stack(self):
        from QuestsHandlers.quests_handler import _items_index
        with self.db.packet():
            self.db.get_player("guest-A")["despair"]["floor"] = 24
        stack = self.db.add_item("guest-A", 97200, 995)
        start = dict(despair_index=270025, despair_lev=1)
        clear = dict(despair_index=270025, despair_level=1)
        stage = self.send(self.c, 83103, **start)
        self.assert_rejected(self.c, 83105, 1018, **dict(clear, despair_level=2))
        self.assert_rejected(self.c, 83105, 9999, **clear, add_reward_gold=101)
        with patch.object(_items_index, "package_entries", return_value=[]):
            self.assert_rejected(self.c, 83105, 9995, **clear)
        self.reload()
        self.assertEqual(self.send(self.c, 83103, **start), stage)
        slots = self.send(self.c, 83105, **clear)["total_remain_items"]
        self.assertEqual({s["item_index"] for s in slots}, {97200})
        self.assertEqual(sorted((s["item_count"], s["get_item_count"]) for s in slots), [(6, 6), (999, 4)])
        self.reload()
        self.assertEqual(self.inventory(self.c)[stack["inven_sn"]]["item_count"], 999)
        self.assertEqual(self.totals()[97200], 1005)
        self.assertEqual(self.send(self.c, 83101)["floor_status"], 25)
        self.assert_rejected(self.c, 83105, 9997, **clear)

    def test_failure_and_timeout_pay_nothing_then_real_reset_allows_reclear(self):
        with self.db.packet():
            self.db.get_player("guest-A")["despair"]["floor"] = 4
        first = self.totals()
        start = dict(despair_index=270005, despair_lev=1)
        clear = dict(despair_index=270005, despair_level=1)
        self.send(self.c, 83103, **start)
        self.send(self.c, 83107)
        self.assert_rejected(self.c, 83105, 9997, **clear)
        self.send(self.c, 83103, **start)
        self.clock.return_value += 120
        self.assert_rejected(self.c, 83105, 9997, **clear)
        self.assertEqual(self.totals(), first)
        self.send(self.c, 83103, **start)
        self.send(self.c, 83105, **clear)
        self.assertEqual(self.totals() - first, {163005: 1})
        self.assert_rejected(self.c, 83103, 1018, **start)
        # DESPAIRRESET allows another drop only after a fresh climb.
        self.send(self.c, 83103, despair_index=270006, despair_lev=1)
        self.send(self.c, 83107)
        self.send(self.c, 83111)
        self.reload()
        self.assert_rejected(self.c, 83103, 1018, **start)
        for index in range(270001, 270006):
            self.send(self.c, 83103, despair_index=index, despair_lev=1)
            self.send(self.c, 83105, despair_index=index, despair_level=1)
        self.reload()
        self.assertEqual(self.totals() - first, {163005: 2})
