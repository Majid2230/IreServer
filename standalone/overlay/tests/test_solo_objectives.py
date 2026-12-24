"""Per-attempt SubQuest XP via the Android 2.5.1 result packets."""
import csv
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


def update(index, count=1, grade=1):
    return dict(index=index, grade=grade, count=count)


class SoloObjectives(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.c = self.create()

    def seed(self, level, stage):
        with (ROOT / "DB_Data/SystemData_Player.csv").open(encoding="utf-8-sig") as stream:
            exp = next(int(r["Start_Exp"]) for r in csv.DictReader(stream) if int(r["Level"]) == level)
        with self.db.packet():
            player = self.db.get_player("guest-A")
            player["quests"]["cleared_map"][f"{stage}:1"] = True
            player["character_exp"] = exp
        return exp

    def test_prowler_adds_carve_and_lethal_attack_to_level_63_preview_once(self):
        exp = self.seed(63, 20014)
        request = dict(boss_index=176000, boss_grade=1)
        self.send(self.c, 82704, **request)
        # Two successful objectives, each XP +20%. A duplicate and another
        # weapon's objective from a different grade cannot increase that.
        finish = dict(quest=[False] * 5, achieve_update_datas=[
            update(124006), update(124007, 2), update(124006), update(124004)])
        result = self.send(self.c, 82710, **finish)
        self.assertEqual((result["reward_exp"], result["get_exp"], result["remain_exp"]),
                         (60, 24, exp + 84))
        self.assertEqual((result["reward_gold"], result["get_gold"]), (240, 0))
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.profile(self.c)["character_exp"], exp + 84)
        self.assert_rejected(self.c, 82710, 9997, **finish)
        self.send(self.c, 82704, **request)
        # Neither last attempt's counters nor clear-rank flags pay XP.
        retry = self.send(self.c, 82710, quest=[True] * 5,
                          achieve_update_datas=[update(124007, 1), update(124006, 1, 2)])
        self.assertEqual((retry["reward_exp"], retry["get_exp"], retry["remain_exp"]),
                         (60, 0, exp + 144))
        self.send(self.c, 82704, **request)
        # WebController.SuccessWorldboss puts XP points in add_reward_item.
        another = self.send(self.c, 82710, add_reward_item=50, achieve_update_datas=[update(124006)])
        self.assertEqual((another["reward_exp"], another["get_exp"], another["remain_exp"]),
                         (60, 20, exp + 224))

    def test_campaign_uses_only_current_stage_before_level_up(self):
        objective = [update(124000), update(124001), update(124007, 2)]
        for index in range(20000, 20004):
            self.send(self.c, 80407, quest_index=index, quest_level=1)
            r = self.send(self.c, 80403, quest=[True] * 3)
            self.assertEqual(r["get_exp"], 0)
        before = self.profile(self.c)["character_exp"]
        stage = self.send(self.c, 80407, quest_index=20004, quest_level=1)
        self.assertEqual(stage["subquest_index"], [124000, 124001, 124007])
        # 7 XP, +30% manual play, +25% dual, +20% skills. Round the
        # combined rate down once. 150 skill points separately add 45%.
        r = self.send(self.c, 80403, achieve_update_datas=objective, add_reward_exp=150)
        self.assertEqual((r["reward_exp"], r["get_exp"], r["remain_exp"]), (14, 16, before + 30))
        self.assertEqual(self.profile(self.c)["character_exp"], before + 30)
        self.send(self.c, 80407, quest_index=20004, quest_level=1)
        self.send(self.c, 80405, achieve_update_datas=objective)
        self.assertEqual(self.profile(self.c)["character_exp"], before + 30)
        self.assert_rejected(self.c, 80403, 9997, achieve_update_datas=objective)

    def test_rift_percentages_use_reduced_preview_and_do_not_multiply_skill_xp(self):
        exp = self.seed(45, 20001)
        self.send(self.c, 82005, crack_index=175000, is_gem=True)
        self.send(self.c, 82009, crack_index=175000, crack_level=1)
        updates = [update(124006), update(124011), update(124012), update(124000)]
        r = self.send(self.c, 82015, achieve_update_datas=updates, add_reward_exp=4)
        # At -60% the base floors to 265 and objectives to 212 before doubling.
        self.assertEqual((r["reward_exp"], r["get_exp"], r["remain_exp"]), (530, 430, exp + 960))
        self.assertEqual(self.profile(self.c)["character_exp"], exp + 960)
        self.assert_rejected(self.c, 82015, 9997, achieve_update_datas=updates)

    def test_dungeon_has_no_objective_slots(self):
        self.seed(1, 20051)
        self.send(self.c, 82812, dungeon_index=215001, dungeon_lev=1, buy_type="Gem")
        result = self.send(self.c, 82814, dungeon_index=215001, dungeon_level=1,
                           achieve_update_datas=[update(124006)], add_reward_exp=2)
        self.assertEqual((result["reward_exp"], result["get_exp"], result["remain_exp"]), (500, 2, 502))

    def test_exact_android_count_grade_and_types_only(self):
        from QuestsHandlers.objectives import subquest_exp, subquest_ids
        from QuestsHandlers.quests_handler import quests
        self.assertEqual(subquest_ids(), tuple(range(124000, 124014)))
        row = quests.get_exact(20001, 1)
        invalid = [None, 124007, {}, update(124000, True), update(124000, -1),
                   update(124000, grade=0), update(124000, grade=True), update(124000, 2),
                   update(124000, "1"), update(124002, 1.0), update(124007, 1), update(124007, 1),
                   update(124007, 3), update(124013, 2), update(120000, 4), update("124000")]
        for updates in [invalid, None, update(124000), "124000", []]:
            self.assertEqual(subquest_exp(row, dict(achieve_update_datas=updates), 100), 0)
        complete = dict(achieve_update_datas=[update(124007, 2), update(124007, 2)])
        self.assertEqual(subquest_exp(row, complete, 100), 20)
        self.assertEqual(subquest_exp(quests.get_exact(20001, 2), complete, 100), 0)
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.assertEqual(subquest_exp(row, complete, 100), 0)
