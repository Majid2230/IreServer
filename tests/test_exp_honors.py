"""Outer Court gallery, ranked badges and permanent cosmetic rewards."""
import csv
import json
import os
import unittest
from unittest.mock import patch

from expansion import gear, honors, progression, return_gear
from replay import ROOT
from test_server import EncryptedBMNet


NOW = 1780000000
WEEK = (NOW // 86400 + 3) // 7


class Honors(unittest.TestCase):
    def setUp(self):
        self.p = dict(character_level=120, inventory=[])
        self.s = self.p["crossroads"] = dict(page="honor")
        self.now = NOW

    def view(self):
        title, status, hint, art, actions = honors.screen(self.p, self.s, self.now)
        self.assertIn(art, (17, 20, 12, 21))
        self.assertTrue(1 <= len(actions) <= 6)
        for value, limit in zip([title, status, hint]+actions, [30, 60, 85]+[32]*len(actions)):
            self.assertTrue(0 < len(value) <= limit, value)
            self.assertTrue(value.isascii(), value)
            self.assertFalse(set(value) & set("|^"), value)
        return title, status, hint, actions

    def tap(self, *buttons):
        for button in buttons:
            self.view()
            honors.play(self.p, self.s, button, self.now)

    def test_all_active_pieces_and_upgrades_exclude_retired_and_ordinary_gear(self):
        self.assertEqual([len(group) for group in honors.GALLERY], [20, 12, 25, 10, 7])
        self.assertEqual(len(honors.ALL), 74)
        self.assertEqual(len(honors.VARIANTS), 67*15+7)
        self.tap(0)
        visited = set()
        for i, group in enumerate(honors.GALLERY):
            self.tap(i)
            for trophy in group:
                name, status, hint, _ = self.view()
                self.assertEqual(name, trophy.title)
                self.assertIn("Missing", status)
                self.assertIn("Depth", hint)
                self.assertIn("Every 25 victories" if i == 4 else "%", hint)
                for grade in range(1 if i == 4 else 15):
                    index = trophy.index + grade
                    self.p["inventory"] = [dict(item_index=index, item_count=1)]
                    self.assertIn("Owned", self.view()[1])
                    honors.record_items(self.p)
                    visited.add(index)
                self.p["inventory"] = []
                self.assertIn("Found", self.view()[1])
                self.tap(1)
            self.tap(3)
        self.assertEqual(visited, set(honors.VARIANTS))
        self.assertIn("74 of 74", self.view()[1])
        self.tap(3, 2)
        self.assertEqual(self.s["trophy_pos"], 0)
        for (depth, tier), lines in gear.LEGACY_LINES.items():
            for line in lines:
                self.assertNotIn(gear._gear_id(depth, tier, line, 16), honors.VARIANTS)
        for depth in (4, 5, 6):
            for profile in range(5):
                self.assertTrue(visited.isdisjoint(gear.main_gear(depth, profile)))
        self.assertFalse(honors._owned([dict(item_index=next(iter(visited)), item_count=0)]))

    def test_former_gallery_and_new_mot_marks_are_independent(self):
        previous = {i for i in honors.ALL if i < return_gear.BASE and i not in gear.SUN_CHAOS[2:]}
        self.assertEqual(len(previous),35)
        self.p["honor_trophies"] = sorted(previous)
        for group,old_count in zip(honors.GALLERY,(9,4,15,5,2)):
            self.assertEqual({t.index for t in group[:old_count]},
                             {t.index for t in group if t.index in previous})
        myth = gear.bonus_gear(6,8,"Mythical")
        chaos = gear.bonus_gear(6,8,"Chaos")
        self.p["inventory"] = [dict(item_index=myth[0]+14,item_count=1),
                               dict(item_index=chaos[4]+5,item_count=1)]
        honors.record_items(self.p)
        self.assertEqual(set(self.p["honor_trophies"]), previous | {myth[0],chaos[4]})
        self.assertNotIn(chaos[0],self.p["honor_trophies"])
        self.assertNotIn(myth[4],self.p["honor_trophies"])

    def test_gallery_wrap_and_skip_to_unseen(self):
        group = honors.GALLERY[1]
        self.p["honor_trophies"] = [t.index for t in group[:-1]]
        self.tap(0, 1, 2)
        self.assertEqual(self.view()[0], group[-1].title)
        self.tap(1)
        self.assertEqual(self.view()[0], group[0].title)
        self.tap(0)
        self.assertEqual(self.view()[0], group[-1].title)
        self.tap(3, 5, 5)
        self.assertEqual(self.s["page"], "front")

    def test_every_badge_once_and_confirmation_before_spending(self):
        self.s.update(live_wins={str(i): 77 for i in range(11)}, classes=list(range(7)),
                      counters=5, flawless=9)
        self.assertEqual(honors.balance(self.s), 11)
        self.tap(2)
        for page in range(2):
            for feat in range(4):
                self.tap(feat)
                self.assertIn("Earned", self.view()[1])
                self.tap(0)
            self.tap(4)
        self.tap(5, 1)
        for color, before in enumerate((11, 10, 8, 5), 1):
            self.tap(color, 1)
            self.assertEqual(honors.balance(self.s), before)
            self.tap(color, 0)
            self.assertEqual(honors.tint(self.s), color)
            self.tap(0, color, color)
            self.assertEqual(honors.balance(self.s), before - color)
        self.assertEqual(self.s["dyes"], [1, 2, 3, 4])
        self.assertEqual(set(self.p), {"character_level", "inventory", "crossroads"})

    def test_cash_coins_practice_and_old_records_do_not_buy_a_dye(self):
        self.p.update(currency=dict(gem=999999, gold=999999), arena=dict(remaining=80))
        self.s.update(rivals={"1": True}, badges={"0": True}, practice=True, dye=1)
        self.assertEqual(honors.tint(self.s), 0)
        self.tap(1, 1, 0)
        self.assertEqual(self.s["page"], "honor_ledger")
        self.assertNotIn("dyes", self.s)
        self.assertEqual(honors.balance(self.s), 0)
        self.tap(4, 3)
        self.assertIn("Try Sword", self.view()[2])

    def test_weekly_requires_cap_distinct_wins_and_current_week(self):
        self.s.update(live_week=WEEK, week_wins=[0, 1, 1, 99])
        self.tap(3, 0)
        self.assertEqual(honors.balance(self.s), 0)
        self.s["week_wins"].append(8)
        self.p["character_level"] = 119
        self.tap(0)
        self.assertEqual(honors.balance(self.s), 0)
        self.p["character_level"] = 120
        self.tap(0, 0)
        self.assertEqual(honors.balance(self.s), 1)
        self.now = ((WEEK+1)*7 - 3)*86400
        self.tap(0)
        self.assertIn("0 of 3", self.view()[1])
        self.s.update(live_week=WEEK+1, week_wins=[2, 7, 10])
        self.tap(0, 0)
        self.assertEqual(honors.balance(self.s), 2)
        self.now = NOW
        self.s["live_week"] = WEEK
        self.tap(0)
        self.assertEqual(honors.balance(self.s), 2)


class HonorPackets(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.enterContext(patch("time.time", return_value=NOW))
        self.c = self.create()
        self.seq = 0

    def tap(self, *actions, replay=False):
        for a in actions:
            packet = dict(profile="guest-A", tap=a, seq=self.seq - int(replay))
            response = self.c.post("/patch/", json={"pid": 91525, "packet": packet})
            self.assertEqual(response.status_code, 200, response.data)
            fields = response.get_data(as_text=True).split("|")
            self.seq += int(a != -1 and not replay)
            self.assertEqual((len(fields), int(fields[0])), (14, self.seq))
        return fields

    def test_catalog_coverage_sale_login_rollback_and_restart(self):
        from player_db import _level_starts
        if not progression.active(_level_starts()):
            self.skipTest("Requires the edition 26 player and item catalogs")
        with (ROOT/"DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig") as f:
            rows = {int(r["Index"]): r for r in csv.DictReader(f)}
        for i, group in enumerate(honors.GALLERY):
            for trophy in group:
                for j in range(1 if i == 4 else 15):
                    row = rows[trophy.index+j]
                    self.assertEqual(row["Rarity"], "Mythical" if i in (0, 2) else "Chaos")
                    if i < 4:
                        self.assertEqual(int(row["Grade"]), 16+j)
        first, second = honors.GALLERY[1][:2]
        with self.assertRaises(RuntimeError):
            with self.db.packet():
                self.db.add_item("guest-A", second.index)
                raise RuntimeError("discard test drop")
        self.assertNotIn("honor_trophies", self.db.get_player("guest-A"))
        with self.db.packet():
            slot = self.db.add_item("guest-A", first.index + 12)
        self.assertEqual(self.db.get_player("guest-A")["honor_trophies"], [first.index])
        with self.db.packet():
            self.db.consume_inventory_slot("guest-A", slot["inven_sn"], 1)
        self.db.add_item("guest-A", second.index)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.db.get_player("guest-A")["honor_trophies"], [first.index, second.index])
        self.assertIn("Found", self.tap(200, 2, 0, 1)[3])
        self.assertIn("Owned", self.tap(1)[3])

    def test_badge_purchase_replay_and_reconnect_to_live_cape(self):
        self.tap(200, 2)
        with self.db.packet():
            self.db.get_player("guest-A")["crossroads"]["live_wins"] = {"0": 1}
        before = self.profile(self.c)
        result = self.tap(1, 1, 0)
        self.assertEqual(self.tap(0, replay=True), result)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.tap(-1), result)
        self.assertIn("Wearing Teal", result[3])
        after = self.profile(self.c)
        for key in ("character_gold", "character_gem", "character_mileage"):
            self.assertEqual(after[key], before[key])
        live = self.tap(5, 5, 1, 2)
        self.assertEqual(live[7].split(",")[-1], "1")

    def test_last_chapter_ignores_duplicates_and_cached_points(self):
        catalog = json.loads((ROOT/"DB_Data/SystemData_Collection.json").read_text())
        entries = [dict(collect_index=r["Index"], collect_type=r["Category"]+1, collect_grade=r["Grade"])
                   for r in catalog]
        with self.db.packet():
            self.db.get_player("guest-A")["collections"] = dict(entries=entries[:-1]*2, points=500)
        self.assertIn("Seal locked", self.tap(200, 2, 4, 0)[6])
        if len(entries) != honors.CODEX:
            return
        with self.db.packet():
            self.db.get_player("guest-A")["collections"]["entries"].append(entries[-1])
        self.assertIn("Midnight blue", self.tap(1, 5, 2, 4, 0)[3])
        self.assertIn("Midnight blue", self.tap(4, 0)[3])
        self.db._load()
        state = self.db.get_player("guest-A")["crossroads"]
        self.assertEqual(honors.tint(state), 5)
        self.assertEqual(honors.balance(state), 0)
