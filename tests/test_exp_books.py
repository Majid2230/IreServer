"""Solo Codex, achievement and weekly claim regressions, using disposable saves."""
from collections import Counter
import json
import os
import unittest
from unittest.mock import patch

from expansion import books, gear, rifts
from test_server import EncryptedBMNet
from test_solo_collection_buffs import DATA, request, rows


def report(index, grade=1):
    return dict(index=index, grade=grade, count=999)


class BookCatalog(unittest.TestCase):
    def test_page_counts_and_gem_budgets(self):
        entries = [entry for d in (4, 5, 6) for entry in books.pages(d)]
        self.assertEqual(len(entries), 27)
        self.assertEqual(Counter(k for k, _, _, steps in entries for _ in steps), {0: 48, 1: 36, 2: 6})
        self.assertEqual(sum(amount for *_, steps in entries for _, amount in steps), 4980)

    def test_preview_and_attainable_upgrade_paths(self):
        data = json.loads((DATA / "SystemData_Collection.json").read_text())
        if len(data) == 318:
            self.skipTest("Bake the expanded catalogs to check new previews")
        extra=[r for r in data if r["Index"] >= 739000]
        data=[r for r in data if r["Index"] < 739000]
        self.assertEqual(len(data), 408)
        self.assertEqual(len({r["Index"] for r in data}), 74)
        items = {int(r["Index"]): r for r in rows("Item")}
        recipes = {r["Index"]: r for r in json.loads((DATA / "SystemData_Recipe.json").read_text())}
        labels = {r["Keyword"]: r["Name"] for r in rows("Localize_EN")}
        previews = {}
        for row in items.values():
            previews.setdefault((row["Group"], int(row["Grade"])), row)
        seen = set()
        for row in data[318:]:
            self.assertEqual(row["Name"], labels[str(row["Index"])])
            rank = row["InfoGrade"]
            depth = (row["Index"] - books.FIRST_BOOK) // 9 + 4
            drops = [j for p in range(5) for j in gear.main_gear(depth, p)]
            for card, (d, profile) in rifts.CARDS.items():
                for tier in gear.BONUS_TIERS[d]:
                    drops.extend(gear.bonus_gear(d, profile, tier))
            for slot in range(3):
                for grade in range(11, 16):
                    drops.extend(gear.world_gear(slot, grade))
            for pool in gear.jewelry(depth):
                drops.extend(pool)
            for group in row["CollectItemGroup"]:
                preview = previews[group, rank]
                for route in preview["DropQuestIndex"].split(","):
                    card = int(route.split("_")[0])
                    if card == rifts.returns.SUN:
                        sources = list(gear.SUN_CHAOS) + gear.main_gear(6,4) + [j for r in gear.BONUS_TIERS[6] for j in gear.bonus_gear(6,4,r)]
                    elif card in rifts.CARDS:
                        d, boss = rifts.CARDS[card]
                        sources = gear.main_gear(d, boss)
                        for tier in gear.BONUS_TIERS[d]:
                            sources.extend(gear.bonus_gear(d, boss, tier))
                        sources.extend(j for pool in gear.jewelry(d) for j in pool)
                    else:
                        slot = (176050, 176060, 176070).index(card)
                        sources = [j for g in range(11, 16) for j in gear.world_gear(slot, g)]
                    self.assertIn(preview["Localize"], {items[j]["Localize"] for j in sources})
                self.assertNotIn((group, rank), seen)
                seen.add((group, rank))
                item = next(items[j] for j in drops if items[j]["Group"] == group
                            and int(items[j]["Grade"]) <= rank)
                while int(item["Grade"]) < rank:
                    prev = item
                    item = items[int(prev["UpgradeIndex"]) or recipes[int(prev["ComposeIndex"])]["ResultIndex"]]
                    self.assertEqual(item["Group"], group)
                    self.assertGreater(int(item["Grade"]), int(prev["Grade"]))
                self.assertEqual(int(item["Grade"]), rank)
        self.assertEqual((len(seen), len({g for g, _ in seen})), (291, 84))


class NewGoals(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        if not any(int(r["Index"]) == books.VETERAN for r in rows("Achievement")):
            raise unittest.SkipTest("Bake the expanded catalogs to test solo goals")
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.clock = self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.player = self.db.get_player("guest-A")
        self.db.set_currency("guest-A", bone=5000)
        with self.db.packet():
            self.player["quests"]["cleared_map"].update({"20063:5": True, "20014:1": True, "20032:1": True})

    def count(self, index):
        return next(e["current_complete_count"] for e in self.send(self.c, 80901)["achievement_list"]
                    if e["index"] == index)

    def reconnect(self):
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.player = self.db.get_player("guest-A")

    def test_claiming_the_veteran_chain_keeps_level_90_complete(self):
        from player_db import _level_starts
        completed = {"grade": 10, "count": 90, "finished": True}
        with self.db.packet():
            self.player["character_exp"] = _level_starts()[119]
            self.player["achievements"]["121100"] = completed.copy()
        self.reconnect()
        self.assertEqual(self.count(books.VETERAN), 120)
        gems = self.profile(self.c)["character_gem"]
        for grade, amount in enumerate((300, 330, 360), 1):
            claim = report(books.VETERAN, grade)
            gems += amount
            self.assertEqual(self.send(self.c, 80905, achieve_data=claim)["remain_gem"], gems)
            self.reconnect()
            self.assert_rejected(self.c, 80905, 801, achieve_data=claim)
            self.assertEqual(self.player["achievements"]["121100"], completed)

    def test_only_actual_distinct_wins_unlock_mastery(self):
        forged = list(map(report, books.GOALS))
        self.assertEqual(self.send(self.c, 80903, update_datas=forged)["achieves"], [])
        for claim in forged:
            self.assert_rejected(self.c, 80905, 801, achieve_data=claim)
        with self.db.packet():
            self.player = self.db.get_player("guest-A")
            self.player["exp_cards"] = {"175600": 1, "175300": 7, "175301": 2}
            self.player["world_bosses"] = {"176050": {"cleared": [1, 2]}, "176060": {"grade": 5}}
        self.reconnect()
        self.assertEqual(self.count(books.ENEMIES), 3)
        self.assertEqual(self.count(books.CONTRACT), 0)

    def test_contract_starts_failures_reconnect_and_key(self):
        for grade in (1, 2):
            self.send(self.c, 82704, boss_index=176080, boss_grade=grade)
            self.send(self.c, 82710)
        self.assertEqual(self.count(books.BOUNTIES), 2)
        self.assertEqual(self.count(books.CONTRACT), 1)
        self.db.add_item("guest-A", rifts.offering(4, 0))
        self.send(self.c, 82005, crack_index=175300, is_gem=False)
        self.send(self.c, 82009, crack_index=175300, crack_level=1)
        self.assertEqual(self.count(books.ENEMIES), 0)
        self.assertEqual(self.count(books.CONTRACT), 1)
        self.assert_rejected(self.c, 82015, 306, items_drop=[dict(item_index=1, item_count=1)])
        win = self.send(self.c, 82015)
        self.assertTrue({books.ENEMIES, books.CONTRACT}.issubset(
            {a["index"] for a in win["achieve_update_datas"]}))
        self.assert_rejected(self.c, 82015, 9997)
        self.reconnect()
        self.assertEqual(self.count(books.CONTRACT), 2)
        self.assertEqual(self.count(books.ENEMIES), 1)
        self.assertEqual(self.count(120000), 0)
        claim = report(books.CONTRACT)
        award = self.send(self.c, 80905, achieve_data=claim)["item"]
        self.assertEqual((award["item_index"], award["get_item_count"]), (97400, 1))
        self.clock.return_value += 86400
        self.reconnect()
        self.assert_rejected(self.c, 80905, 801, achieve_data=claim)
        self.clock.return_value += 7 * 86400
        self.reconnect()
        self.assertEqual(self.count(books.CONTRACT), 0)
        self.assertEqual(self.count(books.BOUNTIES), 2)
        self.assertEqual(self.count(books.ENEMIES), 1)
        self.assertNotIn(97400, [m["attach_item_index"] for m in self.send(self.c, 80701)["post_list"]])
        self.assert_rejected(self.c, 80905, 801, achieve_data=claim)

    def test_scout_substitution_does_not_stack_and_unclaimed_key_survives_rollover(self):
        with self.db.packet():
            self.player["crossroads"] = dict(scout_week=(self.clock.return_value // 86400 + 3) // 7)
        self.assertEqual(self.count(books.CONTRACT), 1)
        self.db.add_item("guest-A", rifts.offering(4, 0))
        self.send(self.c, 82005, crack_index=175300, is_gem=False)
        self.send(self.c, 82009, crack_index=175300, crack_level=1)
        self.send(self.c, 82015)
        self.assertEqual(self.count(books.CONTRACT), 1)
        for grade in (1, 2):
            self.send(self.c, 82704, boss_index=176080, boss_grade=grade)
            self.send(self.c, 82710)
        self.assertEqual(self.count(books.CONTRACT), 2)
        self.clock.return_value += 7 * 86400
        self.reconnect()
        self.assertEqual(self.count(books.CONTRACT), 0)
        self.assert_rejected(self.c, 80905, 801, achieve_data=report(books.CONTRACT))
        letters = self.send(self.c, 80701)["post_list"]
        key, = (m for m in letters if m["attach_item_index"] == 97400)
        received = self.send(self.c, 80703, sn_list=[key["post_sn"]])
        self.assertEqual(received["item_list"][0]["get_item_count"], 1)
        self.reconnect()
        self.assertEqual(self.send(self.c, 80703, sn_list=[key["post_sn"]])["item_list"], [])

    def test_bridge_progress_requires_fifth_floor_victory(self):
        for floor in range(1, 6):
            self.send(self.c, 83103, despair_index=270000+floor, despair_lev=1)
            self.send(self.c, 83105, despair_index=270000+floor, despair_level=1, clear_rank=3)
            self.assertEqual(self.count(books.CONTRACT), int(floor == 5))

    def test_higher_grade_and_equipped_items_count_until_removed(self):
        book = json.loads((DATA / "SystemData_Collection.json").read_text())[318]
        claim = request(book)
        self.assert_rejected(self.c, 80247, 839, **claim)
        one, two = [next(int(r["Index"]) for r in rows("Item") if r["Group"] == group
                         and int(r["Grade"]) == 25 and r["Rarity"]=="Hero") for group in book["CollectItemGroup"]]
        with self.db.packet():
            self.db.add_item("guest-A", one)["item_state"] = 1
            slot = self.db.add_item("guest-A", two)
        self.db.consume_inventory_slot("guest-A", slot["inven_sn"], 1)
        self.assert_rejected(self.c, 80247, 839, **claim)
        self.db.add_item("guest-A", two)
        gems = self.profile(self.c)["character_gem"]
        self.assertEqual(self.send(self.c, 80247, **claim)["remain_gem"], gems + 60)
        self.reconnect()
        self.assert_rejected(self.c, 80247, 9999, **claim)
