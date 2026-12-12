"""Solo achievement visibility and claims through the original encrypted API."""
import csv
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


ARENA = {120012, 123610}


def indices(rows):
    return {row["index"] for row in rows}


class SoloAchievements(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        with (ROOT / "DB_Data/SystemData_Achievement.csv").open(encoding="utf-8-sig", newline="") as data:
            self.rows = list(csv.DictReader(data))
        self.all_ids = {int(row["Index"]) for row in self.rows}
        self.temporary = {int(row["Index"]) for row in self.rows if row["Type"] == "SubQuest"}

    def test_create_reconnect_and_list_omit_arena_and_battle_only_tasks(self):
        client, _ = self.login("guest-A")
        created = self.send(client, 80101, character_name="Raven", weapon_item_type=3, device_type=2)
        self.db._load()
        client, _ = self.login("guest-A")
        for packet in (created, self.send(client, 80103), self.send(client, 80901)):
            self.assertEqual(indices(packet["achievement_list"]), self.all_ids - ARENA - self.temporary)
        self.assertFalse(ARENA & set(map(int, self.db.get_player("guest-A")["achievements"])))
        with patch.dict(os.environ, IRE_SOLO="0"):
            shared = self.create("shared", "Briar")
            self.assertEqual(indices(self.send(shared, 80901)["achievement_list"]), self.all_ids)

    def test_stale_client_updates_cannot_create_arena_progress_or_rewards(self):
        c = self.create()
        stale = [dict(index=120012, grade=1, count=3), dict(index=123610, grade=1, count=10)]
        self.assertEqual(self.send(c, 80903, update_datas=stale)["achieves"], [])
        offline = dict(index=120005, grade=1, count=2)
        updates = self.send(c, 80903, update_datas=stale + [offline])["achieves"]
        self.assertEqual(indices(updates), {120005})
        self.assertEqual(updates[0]["current_complete_count"], 2)
        self.send(c, 80407, quest_index=20001, quest_level=1)
        win = self.send(c, 80403, achieve_update_datas=stale + [dict(offline, count=3)])
        self.assertTrue({120001, 120005}.issubset(indices(win["achieve_update_datas"])))
        self.assertFalse(ARENA & indices(win["achieve_update_datas"]))
        self.send(c, 80407, quest_index=20002, quest_level=1)
        loss = self.send(c, 80405, achieve_update_datas=stale)
        self.assertEqual(loss["achieve_update_datas"], [])
        for claim in stale:
            self.assert_rejected(c, 80905, 801, achieve_data=claim)
        self.assertFalse(ARENA & set(map(int, self.db.get_player("guest-A")["achievements"])))

    def test_imported_records_are_preserved_but_cannot_be_claimed_in_solo(self):
        c = self.create()
        saved = {"120012": {"grade": 1, "count": 3}, "123610": {"grade": 1, "count": 10},
                 "124007": {"grade": 1, "count": 2}}
        with self.db.packet():
            player = self.db.get_player("guest-A")
            player["achievements"].update({k: dict(v) for k, v in saved.items()})
            player["achievements"]["120001"]["count"] = 4
            player["achievement_day"] -= 1
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(indices(self.send(c, 80103)["achievement_list"]), self.all_ids - ARENA - self.temporary)
        self.assertEqual(self.db.get_player("guest-A")["achievements"]["120001"]["count"], 0)
        for key, entry in saved.items():
            data = dict(entry, index=int(key))
            self.assert_rejected(c, 80905, 801, achieve_data=data)
            self.assertEqual(self.send(c, 80903, update_datas=[data])["achieves"], [])
        self.db._load()
        store = self.db.get_player("guest-A")["achievements"]
        self.assertEqual({key: store[key] for key in saved}, saved)

    def test_daily_milestones_still_fit_the_available_solo_tasks(self):
        c = self.create()
        visible = indices(self.send(c, 80901)["achievement_list"])
        daily = [r for r in self.rows if r["Type"] == "Daily" and int(r["Index"]) in visible]
        tasks = {r["Subject"] for r in daily if r["Subject"] != "DailyComplete"}
        self.assertEqual(len(tasks), 11)
        self.assertTrue({"SalvationSuccess", "CrackBattleStart", "PlunderStart"}.issubset(tasks))
        thresholds = [int(r["SubjectCount"]) for r in daily if r["Subject"] == "DailyComplete"]
        self.assertEqual(thresholds, [4, 7, 10])
        # Model Achievement_DailyComplete counting completed non-tracker
        # dailies at each milestone. No arena task contributes to the key.
        reports = [dict(index=int(row["Index"]), grade=1, count=int(row["SubjectCount"]))
                   for row in daily if row["Subject"] != "DailyComplete"]
        completed = 0
        for grade, count in enumerate(thresholds, 1):
            self.send(c, 80903, update_datas=reports[completed:count])
            entries = self.send(c, 80901)["achievement_list"]
            completed = sum(r["completed"] for r in entries if 120001 <= r["index"] <= 120011)
            self.assertEqual(completed, count)
            progress = dict(index=120000, grade=grade, count=completed)
            self.send(c, 80903, update_datas=[progress])
            award = self.send(c, 80905, achieve_data=progress)
        self.assertEqual((award["item"]["item_index"], award["item"]["item_count"]), (97400, 1))
        self.assert_rejected(c, 80905, 801, achieve_data=progress)
