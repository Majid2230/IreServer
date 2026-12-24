"""Collection Book grades, permanent buffs, and Android's timed buff slots."""
import csv
import json
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


DATA = ROOT / "DB_Data"
NO_AWARD = {"type": 0, "remain_sec": 0}


def rows(table):
    with (DATA / f"SystemData_{table}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def request(row):
    return dict(collection_index=row["Index"], collection_type=row["Category"] + 1,
                collection_grade=row["Grade"])


class SoloCollectionBuffs(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.book = json.loads((DATA / "SystemData_Collection.json").read_text())
        cls.skills = [r for r in rows("PlayerSkill") if r["Type"].startswith("Collect")]

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")

    def test_sold_starter_cloak_counts_once_without_replacing_it(self):
        from test_bulk_sales import item_data
        row = next(r for r in self.book if r["Index"]==741209)
        with self.db.packet():
            p = self.db.get_player("guest-A")
            slot = next(s for s in p["inventory"] if s["item_index"]==25000)
            slot["item_state"] = 0
        self.send(self.c,80213,items=[item_data(self.inventory(self.c)[slot["inven_sn"]])])
        self.reload()
        before = self.inventory(self.c)
        self.assertNotIn(slot["inven_sn"],before)
        gems = self.profile(self.c)["character_gem"]
        with self.db.packet():
            p = self.db.get_player("guest-A")
            bundle = p["starter_bundle"]
            p["starter_bundle"] = [j for j in bundle if j!=25000]
        self.assert_rejected(self.c,80247,839,**request(row))
        with self.db.packet():
            self.db.get_player("guest-A")["starter_bundle"] = bundle
        self.assertEqual(self.send(self.c,80247,**request(row))["remain_gem"],gems+50)
        self.reload()
        self.assert_rejected(self.c,80247,9999,**request(row))
        self.assertEqual(self.inventory(self.c),before)

    def test_old_claims_and_legendary_variants_survive_upgrade(self):
        old = [r for r in self.book if r["Index"] < 741000]
        self.assertEqual(len(old),495)
        keep = {r["Index"]:dict(collect_index=r["Index"],collect_type=r["Category"]+1,
                                collect_grade=r["Grade"]) for r in old}
        with self.db.packet():
            player = self.db.get_player("guest-A")
            player["collections"] = dict(points=495,entries=list(keep.values()),completed=list(keep))
            for idx in (951015,951065,951115,951165):
                self.db.add_item("guest-A",idx)
        self.reload()
        gems = self.profile(self.c)["character_gem"]
        first = next(r for r in self.book if r["Index"]==741001 and r["Grade"]==1)
        self.assert_rejected(self.c,80247,9999,**request(old[0]))
        self.assert_rejected(self.c,80247,839,**request(first))
        self.db.add_item("guest-A",951215)
        result = self.send(self.c,80247,**request(first))
        self.assertEqual(result["remain_gem"],gems+40)
        self.assertEqual(result["get_character_buff"],NO_AWARD)
        self.reload()
        self.assert_rejected(self.c,80247,9999,**request(first))
        self.assertEqual(self.profile(self.c)["character_gem"],gems+40)
        self.assertEqual(self.send(self.c,82507)["character_buff"],[dict(type=308,remain_sec=-1)])
        self.assertEqual(self.db.get_player("guest-A")["collections"]["points"],496)
        data = self.send(self.c,80245)
        saved = {e["collect_index"]:e for tab in ("armor_data","weapon_data","accessory_data")
                 for e in data[tab] if e["collect_index"]<741000}
        self.assertEqual(saved,keep)

    def test_all_catalog_claims_award_the_new_tier_only_once(self):
        # Give the fixture one qualifying item per group. Every grade must
        # still be claimed by its own authenticated 80247 request.
        gear = {(r.get("CodexGroup") or r["Group"], int(r["Grade"])): int(r["Index"]) for r in rows("Item")}
        rarity = {int(r["Index"]):r["Rarity"] for r in rows("Item")}
        premiums = dict(Normal=0,OtherWorldly=10,Hero=20,Legendary=30,Mythical=40,Chaos=40)
        owned = {}
        for row in self.book:
            for group in row["CollectItemGroup"]:
                owned[group] = max(owned.get(group, 0), row["InfoGrade"])
        with self.db.packet():
            self.db.get_player("guest-A")["inven_index"] = 1050
            for group, grade in owned.items():
                self.db.add_item("guest-A", gear[group, grade])
        gems = self.profile(self.c)["character_gem"]
        tiers = {int(s["MinValue"]): dict(type=299 + int(s["Grade"]), remain_sec=int(s["KeepTime"]))
                 for s in self.skills}
        self.assertEqual(self.send(self.c, 82507)["character_buff"], [])
        active = []
        for n, row in enumerate(self.book, 1):
            result = self.send(self.c, 80247, **request(row))
            gems += row["GemAmount"] + min(premiums[rarity[gear[g,owned[g]]]] for g in row["CollectItemGroup"])
            self.assertEqual(result["remain_gem"], gems)
            self.assertEqual(result["get_character_buff"], tiers.get(n, NO_AWARD), n)
            if n in tiers:
                active = [tiers[n]]
                self.assert_rejected(self.c, 80247, 9999, **request(row))
                self.reload()
            if n % 50 in (0, 1, 49) or n == len(self.book):
                self.assertEqual(self.send(self.c, 82507)["character_buff"], active, n)
                self.assertEqual(self.send(self.c, 82501)["character_buff"], active, n)
                lists = self.send(self.c, 80245)
                self.assertEqual(sum(entry["collect_grade"] for key in
                                     ("armor_data", "weapon_data", "accessory_data")
                                     for entry in lists[key]), n)
        expanded = any(r["Index"] == 738000 for r in self.book)
        legacy = 493 if any(r["Index"] == 739000 for r in self.book) else 408 if expanded else 318
        if any(r["Index"] == 740000 for r in self.book):
            legacy += 2
        if any(r["Index"] == 741000 for r in self.book):
            self.assertEqual(len({r['Index'] for r in self.book}), 140)
            legacy += 160 + 44
        self.assertEqual(len(self.book), legacy)
        self.assertEqual(active, [dict(type=312 if expanded else 305, remain_sec=-1)])

    def test_legacy_book_survives_reload_and_timed_buffs_expire_independently(self):
        # The UI totals the highest grade per collection. Old saves can
        # contain duplicate entries and an unrelated cached point count.
        entries = [dict(collect_index=r["Index"], collect_type=r["Category"] + 1,
                        collect_grade=r["Grade"]) for r in self.book[:50]]
        with self.db.packet():
            p = self.db.get_player("guest-A")
            p["collections"] = {"entries": entries + entries, "points": 400}
            p["quests"]["cleared_map"]["20051:1"] = True
        self.reload()
        permanent = dict(type=300, remain_sec=-1)
        self.assertEqual(self.send(self.c, 82507)["character_buff"], [permanent])
        self.assertEqual(self.send(self.c, 82205, index=185000)["get_buff"],
                         dict(type=225, remain_sec=600))
        self.assertEqual(self.send(self.c, 82205, index=185040)["get_buff"],
                         dict(type=101, remain_sec=7200))
        self.assertEqual(self.send(self.c, 82501)["character_buff"],
                         [dict(type=101, remain_sec=7200), dict(type=225, remain_sec=600), permanent])
        self.clock.return_value += 600
        self.assertEqual(self.send(self.c, 82507)["character_buff"],
                         [dict(type=101, remain_sec=6600), permanent])
        self.clock.return_value += 6599
        dungeon = dict(dungeon_index=215001, dungeon_lev=1, buy_type="Gem")
        start = self.send(self.c, 82812, **dungeon)
        self.assertEqual(start["character_buff"], [dict(type=101, remain_sec=1), permanent])
        self.clock.return_value += 1
        self.reload()
        self.assertEqual(self.send(self.c, 82812, **dungeon)["character_buff"], [permanent])
        self.send(self.c, 82816)
        self.clock.return_value += 86400
        self.reload()
        self.assertEqual(self.send(self.c, 80407, quest_index=20000, quest_level=1)["character_buff"],
                         [permanent])

    def test_skill_table_boundaries_and_client_cap(self):
        from WorldUtilities.item_handler_part3 import _collection_buff
        self.assertIsNone(_collection_buff(49))
        self.assertEqual(len(self.skills), 13)
        for tier, skill in enumerate(self.skills, 1):
            self.assertEqual(skill["Type"], f"Collect{tier}")
            expected = dict(type=299 + tier, remain_sec=-1)
            self.assertEqual(int(skill["KeepTime"]), -1)
            for field in ("MinValue", "MaxValue"):
                self.assertEqual(_collection_buff(int(skill[field])), expected)
        self.assertEqual(_collection_buff(450), dict(type=308, remain_sec=-1))
