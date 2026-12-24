"""Android sends equipment skill points, including two swapped world boss fields."""
import csv
from functools import partial
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class SoloRewardSkills(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.client = self.create()

    def test_player_skill_rates_caps_and_world_boss_mapping(self):
        from QuestsHandlers.reward_skills import bonuses
        with (ROOT / "DB_Data/SystemData_PlayerSkill.csv").open(encoding="utf-8-sig") as f:
            data = {r["Type"]: r for r in csv.DictReader(f)}
        for name, cap, rate in (("AddRewardExp", 200, 30), ("AddRewardGold", 100, 30),
                                ("AddRewardItem", 100, 50), ("AddRewardTooth", 100, 100)):
            self.assertEqual((int(data[name]["MaxValue"]), int(data[name][name])), (cap, rate))
        # The grade-30 XP Bracelet's 34 points give 10.2%, not 34 XP.
        packet = dict(add_reward_exp=34, add_reward_gold=100, add_reward_item=100)
        self.assertEqual(bonuses(packet, 10000, 10000), (1020, 3000, 0, 5000))
        self.assertEqual(bonuses(packet, 10000, 10000, world_boss=True), (3000, 3000, 0, 1700))
        self.assertEqual(bonuses(dict(add_reward_exp=100), 100, 100, world_boss=True), (0, 0, 0, 5000))
        self.assertEqual(bonuses(dict(add_reward_bone=100), 100, 100).bone, 0)
        self.assertIsNone(bonuses(dict(add_reward_bone=101), 100, 100))

    def test_campaign_caps_reject_bad_counts_without_consuming_attempt(self):
        c = self.client
        self.send(c, 80407, quest_index=20001, quest_level=1)
        for bad in (dict(add_reward_exp=201), dict(add_reward_gold=101), dict(add_reward_item=101),
                    dict(add_reward_bone=101), dict(add_reward_exp=-1), dict(add_reward_gold=True),
                    dict(add_reward_exp="20"), dict(add_reward_bone=1.5)):
            self.assert_rejected(c, 80403, 9999, **bad)
        before = self.profile(c)
        result = self.send(c, 80403, add_reward_exp=200, add_reward_gold=100,
                           add_reward_bone=100, killedCorrupts=[123456])
        self.assertEqual((result["reward_exp"], result["reward_gold"]), (10, 164))
        self.assertEqual((result["get_exp"], result["get_gold"], result["get_bone"]), (6, 48, 0))
        self.db._load()
        c, _ = self.login("guest-A")
        player = self.profile(c)
        self.assertEqual(player["character_bone"], before["character_bone"])
        self.assertEqual(player["character_gold"], before["character_gold"] + 212)
        self.assertEqual(player["character_exp"], before["character_exp"] + 16)
        self.assert_rejected(c, 80403, 9997, add_reward_exp=200)

    def test_atone_rolls_once_per_unique_defeated_enemy_from_saved_scene(self):
        from QuestsHandlers import encounters
        # Normal solo campaign rolls suppress optional corrupts. Exercise a
        # saved start that has both of the scene's assigned NPC opponents.
        req = dict(quest_index=20001, quest_level=1)
        with patch.object(encounters, "corrupts", partial(encounters.corrupts, required=True)):
            start = self.send(self.client, 80407, **req)
        opponents = [r["comrade_data"]["character_sn"] for r in start["comrade_data"] if r["spawner_type"] == 3]
        self.assertEqual(len(set(opponents)), 2)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 80407, **req)["comrade_data"], start["comrade_data"])
        before = self.profile(c)["character_bone"]
        reported = opponents + [r["comrade_data"]["character_sn"] for r in start["comrade_data"]] + [0, 999999]
        with patch("QuestsHandlers.reward_skills.randrange", side_effect=[3399, 3400]) as roll:
            result = self.send(c, 80403, add_reward_bone=34, killedCorrupts=reported)
            self.assertEqual(roll.call_count, 2)
        self.assertEqual((result["get_bone"], result["remain_bone"]), (1, before + 1))
        self.db._load()
        self.assertEqual(self.profile(c)["character_bone"], before + 1)
        self.assert_rejected(c, 80403, 9997, add_reward_bone=100, killedCorrupts=opponents)
        self.send(c, 80407, **req)
        retry = self.send(c, 80403, add_reward_bone=100, killedCorrupts=opponents)
        self.assertEqual((retry["get_bone"], retry["remain_bone"]), (0, before + 1))

    def test_boss_validates_swapped_caps_before_clear_and_rift_uses_normal_fields(self):
        c = self.client
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"].update({"20001:1": True, "20014:1": True})
        self.send(c, 82704, boss_index=176000, boss_grade=1)
        self.assert_rejected(c, 82710, 9999, add_reward_exp=101)
        self.assert_rejected(c, 82710, 9999, add_reward_item=201)
        self.assert_rejected(c, 82710, 9999, add_reward_gold=101)
        win = self.send(c, 82710, add_reward_item=200, add_reward_gold=100)
        self.assertEqual((win["reward_exp"], win["reward_gold"]), (302, 1204))
        self.assertEqual((win["get_exp"], win["get_gold"]), (180, 360))
        self.send(c, 82005, crack_index=175000, is_gem=True)
        self.send(c, 82009, crack_index=175000, crack_level=1)
        self.assert_rejected(c, 82015, 9999, add_reward_item=101)
        self.assert_rejected(c, 82015, 9999, add_reward_exp=201)
        result = self.send(c, 82015, add_reward_exp=200, add_reward_gold=100)
        self.assertEqual((result["reward_exp"], result["reward_gold"]), (1330, 3120))
        self.assertEqual((result["get_exp"], result["get_gold"]), (798, 936))
        self.assert_rejected(c, 82015, 9997, add_reward_exp=200)

    def test_archive_keeps_flat_awards_and_original_field_names(self):
        c = self.client
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.send(c, 80407, quest_index=20001, quest_level=1)
            result = self.send(c, 80403, add_reward_exp=2, add_reward_gold=3, add_reward_bone=4)
            self.assertEqual((result["get_exp"], result["get_gold"], result["get_bone"]), (2, 3, 4))
            self.send(c, 82704, boss_index=176000, boss_grade=1)
            result = self.send(c, 82710, add_reward_exp=4, add_reward_item=50, add_reward_gold=11)
            self.assertEqual((result["get_exp"], result["get_gold"]), (4, 11))
