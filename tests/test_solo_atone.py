"""Atone replays use the actual Android 251 item lookup and scene spawners.

Recreate the compact server lookup with the build-only UnityPy dependency:
PYTHONPATH=tests python -B -c 'from test_solo_atone import export; print(export())'
"""
import csv
from importlib.util import find_spec
import json
import os
import unittest
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


TABLE = ROOT / "DB_Data/Android251_Atone.json"


def export():
    """Mirror AbilityCalculator.GetSkillPoint for both equipment and sockets."""
    import UnityPy
    data = UnityPy.load(str(ROOT / "Bundles/Android/251/251/defaultdata.10birds"))
    items, = (obj.read_typetree()["data"] for obj in data.objects
              if obj.type.name == "MonoBehaviour" and obj.peek_name() == "SystemData_Item")
    catalog = {"gear": {}, "shards": {}}
    for row in sorted(items, key=lambda r: r["Index"]):
        shard = row["Category"] == 4
        skills = row["Lookup"]["SkillPoints"][:1 if shard else 3]
        points = sum(s["Value"] for s in skills if s["Type"] == 29 and s["Value"] > 0)
        if points:
            catalog["shards" if shard else "gear"][str(row["Index"])] = points
    return json.dumps(catalog, indent=2)


class AtoneCatalog(unittest.TestCase):
    def test_only_valid_equipment_and_shards(self):
        lookup = json.loads(TABLE.read_text())
        with (ROOT / "DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
            types = {r["Index"]: r["Category"] for r in csv.DictReader(f)}
        self.assertEqual(len(lookup["gear"]), 391)
        self.assertEqual(len(lookup["shards"]), 12)
        for group, categories in (("gear", {"Accessory", "Armor"}), ("shards", {"Shard"})):
            for index, points in lookup[group].items():
                self.assertGreater(points, 0)
                self.assertIn(types[index], categories)
        # Consecutive variants with the same name and group differ in slot 3.
        self.assertNotIn("60069", lookup["gear"])
        self.assertEqual(lookup["gear"]["60070"], 2)
        self.assertEqual(lookup["gear"]["90371"], 34)
        self.assertEqual(lookup["shards"]["99740"], 1)

    @unittest.skipUnless(find_spec("UnityPy"), "UnityPy is a build-only dependency")
    def test_every_atone_point_matches_the_supplied_bundle(self):
        self.assertEqual(json.loads(TABLE.read_text()), json.loads(export()))


class SoloAtone(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.c = self.create()

    def equip(self, index):
        slot = self.db.add_item("guest-A", index)
        return self.send(self.c, 80205, inven_sn=slot["inven_sn"], item_index=index)["item_result"]

    def enter(self, index=20001, level=1):
        return self.send(self.c, 80407, quest_index=index, quest_level=level)

    @staticmethod
    def opponents(start):
        return [a for a in start["comrade_data"] if a["spawner_type"] == 3]

    def test_first_clear_stays_safe_then_one_catalog_npc_and_one_reward(self):
        from QuestsHandlers import encounters
        self.create("guest-B", "Other")
        self.assertEqual(self.equip(90350)["item_state"], 1)
        self.assertFalse(self.opponents(self.enter()))
        self.send(self.c, 80405)
        self.assertFalse(self.opponents(self.enter()))
        self.assertTrue(self.send(self.c, 80403)["is_new_clear"])
        helpers = {r["character_sn"] for r in self.send(self.c, 80605)["friends_data"]}
        replay = self.enter()
        foe, = self.opponents(replay)
        self.assertEqual(foe["uid"], "94da57b4-af5c-4c8f-aaea-e8ee6dfcc270")
        card = foe["comrade_data"]
        sn = card["character_sn"]
        self.assertNotIn(sn, helpers)
        self.assertTrue(0 < sn < 10000 and encounters.equipped(card))
        self.assertTrue(card["character_name"].startswith("NPC "))
        self.assertFalse(card["is_login"])
        before = self.profile(self.c)["character_bone"]
        # Equipment changes and a restart cannot reroll the saved fight.
        self.equip(90200)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.enter(), replay)
        packet = dict(killedCorrupts=[sn, sn, *helpers], add_reward_bone=3)
        with patch("QuestsHandlers.reward_skills.randrange", return_value=299) as roll:
            result = self.send(self.c, 80403, **packet)
        roll.assert_called_once_with(10000)
        self.assertFalse(result["is_new_clear"])
        self.assertEqual((result["get_bone"], result["remain_bone"]), (1, before + 1))
        self.assert_rejected(self.c, 80403, 9997, **packet)
        self.db._load()
        self.assertEqual(self.profile(self.c)["character_bone"], before + 1)
        self.assertFalse(self.opponents(self.enter()))

    def test_wearing_atone_after_entry_does_not_add_an_opponent_until_next_start(self):
        self.enter()
        self.send(self.c, 80403)
        replay = self.enter()
        self.assertFalse(self.opponents(replay))
        self.equip(90350)
        self.assertEqual(self.enter(), replay)
        self.send(self.c, 80405)
        foe, = self.opponents(self.enter())
        with patch("QuestsHandlers.reward_skills.randrange", return_value=300):
            result = self.send(self.c, 80403, killedCorrupts=[foe["comrade_data"]["character_sn"]],
                               add_reward_bone=100)
        self.assertEqual(result["get_bone"], 0)  # saved bracelet gives just 3%

    def test_exact_difficulty_scene_and_mode(self):
        self.equip(90350)
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"].update({
                "20000:1": True, "20001:1": True, "20021:1": True,
                "20022:1": True, "20062:1": True, "20063:1": True})
        for index, level in ((20000, 1), (20063, 1), (20022, 1), (20001, 2)):
            # Prologue, story, no Corrupt spawner, uncleared difficulty.
            self.assertFalse(self.opponents(self.enter(index, level)), (index, level))
        self.send(self.c, 80403)
        self.assertEqual(len(self.opponents(self.enter(20001, 2))), 1)
        self.send(self.c, 80405)
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.assertFalse(self.opponents(self.enter()))

    def test_owned_shard_only_counts_when_installed_on_equipped_gear(self):
        self.enter()
        self.send(self.c, 80403)
        self.db.set_currency("guest-A", gold=1000)
        shard = self.db.add_item("guest-A", 99740)
        self.assertFalse(self.opponents(self.enter()))
        self.send(self.c, 80405)
        self.send(self.c, 80235, inven_sn=1)
        socket = dict(inven_sn=1, item_index=45000, shard_slot_num=1, shard_item_index=99740)
        self.send(self.c, 80223, shard_inven_sn=shard["inven_sn"], **socket)
        self.assertEqual(len(self.opponents(self.enter())), 1)
        self.send(self.c, 80405)
        self.send(self.c, 80225, **socket)
        self.assertFalse(self.opponents(self.enter()))

    def test_rolled_and_builtin_atone_and_equipment_cap(self):
        from QuestsHandlers import encounters
        self.enter()
        self.send(self.c, 80403)
        player = self.db.get_player("guest-A")
        weapon = player["inventory"][0]
        for point, expected in ((0, 0), (2, 1)):
            with self.db.packet():
                weapon["items_skill"] = [dict(skill_index=29, skill_point=point)]
            self.assertEqual(len(self.opponents(self.enter())), expected)
            self.send(self.c, 80405)
        self.equip(35000)
        self.assertEqual(encounters.atone_points(player), 0)
        self.equip(55900)
        self.assertEqual(encounters.atone_points(player), 6)
        self.assertEqual(len(self.opponents(self.enter())), 1)
        # Four socketed +17 shards and a +34 bracelet exceed the 100 cap.
        self.assertEqual(encounters.atone_points({"inventory": [
            dict(item_state=1, item_index=90371, inven_sn=10, items_socket=[
                dict(socket_index=99751) for _ in range(4)])]}), 100)
