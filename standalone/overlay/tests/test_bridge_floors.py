"""Original Bridge floor and enemy progression across all five leagues."""
import csv
import unittest
from replay import ROOT


def rows(table):
    with (ROOT / "DB_Data" / f"SystemData_{table}.csv").open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


class BridgeRooms(unittest.TestCase):
    def test_each_floor_uses_its_league_and_stronger_monsters(self):
        quests = {(int(q["QuestLevel"]), int(q["Index"])-270000): q
                  for q in rows("Quest") if q["QuestType"] == "Despair"}
        mobs = {int(x["Index"]): x for x in rows("Monster")}
        self.assertEqual(len(quests), 250)
        for floor in range(1, 51):
            previous = {}
            for league in range(1, 6):
                quest = quests[league, floor]
                ids = set(map(int, quest["Monsters"].split(","))) - {0}
                if floor % 10 == 9:
                    self.assertEqual(ids, {300000})  # CorruptSpawner
                    continue
                current = {}
                for key in ids:
                    self.assertEqual(key // 10000, 29 + league)
                    actor = mobs[key]
                    stats = tuple(int(actor[k]) for k in ("Level", "MaxHP", "DefensePower"))
                    stats += (int(actor["AttackPower"]) + int(actor["ElementPower"]),)
                    offset = key % 10000
                    current[offset] = stats
                    if previous:
                        for old, new in zip(previous[offset], stats):
                            self.assertGreater(new, old, key)
                if league > 1:
                    self.assertEqual(current.keys(), previous.keys())
                previous = current

    def test_floor_30_client_and_server_agree(self):
        from expansion.bridge_rewards import restore_roster
        for league in range(1, 6):
            native = dict(QuestLevel=league, Monsters=[300306, 0], Boss=300306)
            quest = dict(native, Index=270030)
            preview = dict(native, QuestIndex=270030)
            csv_row = dict(Index="270030", QuestLevel=str(league), Monsters="300306,0")
            restore_roster({"Quest": [quest], "Despair": [preview]}, {"Quest": [csv_row]})
            actual = 300306 + 10000 * (league - 1)
            self.assertEqual(csv_row["Monsters"], f"{actual},0")
            for row in (quest, preview):
                self.assertEqual((row["Monsters"], row["Boss"]), ([actual, 0], actual))
