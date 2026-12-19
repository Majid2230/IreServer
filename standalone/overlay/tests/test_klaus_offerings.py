"""Repeatable Klaus offerings in the standalone game's two boss victory packets."""
import csv
import os
import unittest
from collections import Counter
from unittest.mock import patch

from expansion import rifts
from replay import ROOT
from test_server import EncryptedBMNet


OFFERINGS = (97600, 97601, 97602)


def count_offerings(rows, field="item_count"):
    out = Counter()
    for row in rows:
        if row["item_index"] in OFFERINGS:
            out[row["item_index"]] += row[field]
    return out


class KlausOdds(unittest.TestCase):
    def test_all_hundred_outcomes_and_exclusive_depths(self):
        for count in range(4):
            with self.subTest(count=count):
                eligible = [card for card, item in rifts.KLAUS[:count]]
                with patch.object(rifts, "randrange", side_effect=range(100)) as draw, \
                        patch.object(rifts, "choice", side_effect=lambda pool: pool[-1]) as choose:
                    awards = [rifts.klaus_bonus(eligible.__contains__) for _ in range(100)]
                self.assertEqual(awards, [OFFERINGS[max(0, count-1)]] * 5 + [None] * 95)
                self.assertEqual([c.args for c in draw.call_args_list], [(100,)] * 100)
                if count:
                    self.assertEqual([tuple(c.args[0]) for c in choose.call_args_list], [OFFERINGS[:count]] * 5)
                else:
                    choose.assert_not_called()

    def test_client_hints_match_cards(self):
        with (ROOT / 'DB_Data/SystemData_Localize_EN.csv').open(encoding='utf-8-sig') as file:
            texts = {r['Keyword']:r for r in csv.DictReader(file)}
        for k, item in enumerate(OFFERINGS):
            lines = texts[str(item)]["Contents"].splitlines()
            self.assertEqual(len(lines), 4)
            self.assertLessEqual(max(map(len,lines)), 32)
            self.assertIn("5% for a random Klaus offering", lines[0])
            self.assertIn(("NG", "NG+2", "NG+4")[k] + " 7-6", lines[-1])
            for key in ("Contents", "Tooltip"):
                label = texts[str(item)][key]
                self.assertIn("World Boss and Rift wins", label)
                self.assertIn(str(rifts.KLAUS_PERCENT) + "%", label)
                self.assertIn(rifts.EARLY[k][0], label)
                self.assertNotIn("quest bosses",label)
        panel = (ROOT / "expansion/JourneyPanel.cs").read_text()
        self.assertIn(str(rifts.KLAUS_PERCENT) + "% Klaus offering", panel)


class KlausRewards(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gem=50000, bone=10000)
        self.set_gate(6)

    def player(self):
        return self.db.get_player("guest-A")

    def set_gate(self, level):
        with self.db.packet():
            gates = self.player()["quests"]["cleared_map"]
            gates.clear()
            gates.update({"20001:1": True, "20014:1": True, "20035:6": True})
            if level:
                gates["20063:" + str(level)] = True

    def start_rift(self, index):
        self.send(self.c, 82005, crack_index=index, is_gem=True)
        return self.send(self.c, 82009, crack_index=index, crack_level=1)

    def assert_paid_once(self, pid, expected, **args):
        before = count_offerings(self.inventory(self.c).values())
        win = self.send(self.c, pid, **args)
        self.assertEqual(count_offerings(win["get_quest_Items"]), expected)
        self.assertFalse(count_offerings(win["get_items_drop"]))
        self.assertEqual(count_offerings(win["total_remain_items"], "get_item_count"), expected)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(count_offerings(self.inventory(self.c).values()), before + expected)
        self.assert_rejected(self.c, pid, 9997, **args)
        return win

    def test_gates_follow_actual_summon_rules_including_legacy_highest_clear(self):
        for level, count in enumerate([1, 1, 1, 2, 2, 3, 3]):
            self.set_gate(level)
            with patch.object(rifts, "randrange", return_value=4), \
                    patch.object(rifts, "choice", side_effect=lambda pool: pool[-1]):
                self.start_rift(175000)
                self.assert_paid_once(82015, Counter([OFFERINGS[count-1]]))

    def test_prelude_first_and_replays_stack_and_spend_after_reloading(self):
        for k, (card, token) in enumerate(rifts.KLAUS):
            for chance, number in ((4,2), (5,0), (0,1)):
                self.start_rift(175600+k)
                with patch.object(rifts, "randrange", return_value=chance) as draw, \
                        patch.object(rifts, "choice", side_effect=lambda pool:pool[k]):
                    win = self.assert_paid_once(82015, Counter([token]*number))
                    draw.assert_called_once_with(100)
                    self.assertEqual([i["item_count"] for i in win["get_quest_Items"]
                                      if i["item_index"]==96200], [3])
            gems = self.player()["currency"]["gem"]
            opened = self.send(self.c, 82005, crack_index=card, is_gem=False)
            self.assertEqual(opened["remain_gem"], gems)
            self.assertEqual(opened["item_data"]["item_index"],token)
            self.assertEqual(opened["item_data"]["item_count"],2)

    def test_grouped_boss_and_discovery_roll_only_once_and_keep_gear(self):
        stage = self.start_rift(175412)
        self.assertEqual(len(stage["boss_data"]), 3)
        all_drops = [d for a in stage["boss_data"] for d in a["drop_items"]]
        with patch.object(rifts, "randrange", return_value=0) as draw, \
                patch.object(rifts, "choice", side_effect=lambda x: x[0]):
            win = self.assert_paid_once(82015, Counter([97600]), add_reward_item=100)
        self.assertCountEqual([c.args for c in draw.call_args_list], [(100,), (1000,)])
        self.assertEqual(sum(d["item_count"] for d in win['get_items_drop']),
                         sum(d["item_count"] for d in all_drops))
        bonus = win["get_quest_Items"]
        self.assertEqual(sum(d["item_count"] for d in bonus if d["item_index"]==96200),17)
        self.assertIn(rifts.gear.bonus_gear(5,12,"Mythical")[0], [d["item_index"] for d in bonus])

    def test_world_bosses_no_roll_for_loss_or_bad_request(self):
        with patch.object(rifts, "randrange", return_value=4) as draw, \
                patch.object(rifts, "choice", side_effect=lambda x: x[-1]):
            req = dict(boss_index=176000,boss_grade=1)
            self.send(self.c, 82704, **req)
            self.send(self.c, 82708)
            self.assert_rejected(self.c, 82710, 9997)
            self.send(self.c, 82704, **req)
            self.assert_rejected(self.c, 82710, 306, items_drop=[dict(item_index=97602,item_count=1)])
            draw.assert_not_called()
            self.assert_paid_once(82710, Counter([97602]))
            draw.assert_called_once_with(100)
            self.send(self.c, 82704, boss_index=176050, boss_grade=1)
            result = self.assert_paid_once(82710, Counter([97602]))
            self.assertTrue(any(i["item_index"] >= 3100000 for i in result["get_quest_Items"]))
            self.assertEqual(draw.call_count,2)

    def test_no_roll_for_failed_or_invalid_rift(self):
        with patch.object(rifts, "randrange") as draw:
            self.start_rift(175000)
            self.assert_rejected(self.c, 82015, 306, items_drop=[dict(item_index=97600,item_count=1)])
            self.send(self.c, 82013)
            self.assert_rejected(self.c, 82015, 9997)
            draw.assert_not_called()
