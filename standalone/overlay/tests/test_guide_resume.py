"""Encrypted first-clear interruptions with disposable solo saves."""
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class GuideResume(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        profile = patch.dict(os.environ, IRE_SOLO="1")
        profile.start()
        self.addCleanup(profile.stop)
        self.client = self.create()
        # Test the starter kit with no random spare unless a case asks for one.
        self.enterContext(patch("QuestsHandlers.scavenging.randrange", return_value=99))

    def clear(self, *stages):
        for stage in stages:
            self.send(self.client, 80407, quest_index=stage, quest_level=1)
            self.send(self.client, 80403)

    def reconnect(self, event):
        self.db._load()
        self.client, _ = self.login("guest-A")
        self.assertEqual(self.send(self.client, 82507)["tutorial_index"], event)
        self.assertEqual(self.send(self.client, 82501)["tutorial_index"], event)

    def kit(self):
        return {slot["item_index"]: slot for slot in self.send(self.client, 80411)["item_list"]}

    def slot(self, index):
        return next(i for i in self.inventory(self.client).values() if i["item_index"] == index)

    def upgrade(self, item, stone, count):
        return self.send(self.client, 80211, inven_sn=item["inven_sn"], item_index=item["item_index"],
                         level_point=item["item_exp"], ugr_stone=[dict(stone, item_count=count)])["upgrade_item"]

    def finish_normal(self):
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20062:1"] = True
        self.send(self.client, 80407, quest_index=20063, quest_level=1)
        result = self.send(self.client, 80403)
        self.assertTrue(result["is_new_clear"])
        self.assertEqual(result["tutorial_index"], 187440)
        self.assertEqual(self.slot(163015)["item_count"], 1)
        return dict(item_index=163015, inven_sn=self.slot(163015)["inven_sn"])

    def test_normal_finish_guide_shows_once_and_skip_keeps_the_box(self):
        box = self.finish_normal()
        before = self.inventory(self.client)
        # Camp can request the quest list before requesting its first guide.
        self.send(self.client, 80409)
        self.reconnect(187440)
        self.send(self.client, 80409)
        self.reconnect(187440)
        self.assertEqual(self.kit(), {})
        # CampMgr.SkipTutorial is local. Reload immediately after 80411.
        self.reconnect(0)
        self.assertEqual(self.kit(), {})
        self.reconnect(0)
        self.assertEqual(self.inventory(self.client), before)
        opened = self.send(self.client, 80239, **box)
        self.assertEqual(opened["remain_item"]["item_count"], 0)
        self.assert_rejected(self.client, 80239, 306, **box)
        self.reconnect(0)
        self.send(self.client, 80407, quest_index=20063, quest_level=1)
        replay = self.send(self.client, 80403)
        self.assertFalse(replay["is_new_clear"])
        self.assertEqual(replay["get_first_clear_item"], [])
        self.assertEqual(replay["tutorial_index"], 0)
        self.reconnect(0)

    def test_old_normal_finish_after_appraisal_keeps_reward_and_new_game_plus(self):
        box = self.finish_normal()
        # Old saves retained 187440 after both 80411 and a successful appraisal.
        opened = self.send(self.client, 80239, **box)
        paid = self.inventory(self.client)
        self.assertIn(opened["get_item"]["inven_sn"], paid)
        self.assertEqual(self.db.get_player("guest-A")["tutorial"]["index"], 187440)
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.reconnect(187440)
            self.assertEqual(self.kit(), {})
            self.reconnect(187440)
        self.reconnect(0)
        self.assertEqual(self.kit(), {})
        self.reconnect(0)
        self.assertEqual(self.inventory(self.client), paid)
        self.assert_rejected(self.client, 80239, 306, **box)
        self.send(self.client, 80407, quest_index=20001, quest_level=2)

    def test_claim_is_durable_and_invalid_or_daily_claims_do_not_advance(self):
        self.clear(20001, 20002)
        self.reconnect(187030)
        claim = dict(index=123349, grade=1, count=1)
        self.assert_rejected(self.client, 80905, 801, achieve_data=dict(claim, grade=2))
        daily = dict(index=120001, grade=1, count=5)
        self.send(self.client, 80903, update_datas=[daily])
        self.send(self.client, 80905, achieve_data=daily)
        self.reconnect(187030)
        gold = self.profile(self.client)["character_gold"]
        self.send(self.client, 80905, achieve_data=claim)
        self.assertEqual(self.send(self.client, 82507)["tutorial_index"], 187050)
        self.reconnect(187050)
        self.assertEqual(self.profile(self.client)["character_gold"], gold + 1000)
        self.assert_rejected(self.client, 80905, 801, achieve_data=claim)
        self.assertEqual(self.kit(), {})

    def test_first_available_permanent_reward_and_legacy_claim(self):
        self.clear(20001, 20002)
        # The first enabled permanent reward in the list can be Back Attack.
        other = dict(index=123000, grade=1, count=5)
        self.send(self.client, 80903, update_datas=[other])
        self.send(self.client, 80905, achieve_data=other)
        self.reconnect(187050)
        self.send(self.client, 80905, achieve_data=dict(index=123349, grade=1, count=1))
        # Reproduce the old save with the reward already paid and stale cursor.
        self.db.get_player("guest-A")["tutorial"]["index"] = 187030
        self.db._save()
        gold = self.profile(self.client)["character_gold"]
        self.reconnect(187050)
        self.assertEqual(self.profile(self.client)["character_gold"], gold)

    def test_partial_reinforcement_keeps_remaining_materials_without_duplicate_gift(self):
        self.clear(20001)
        stone = self.kit()[97002]
        partial = self.upgrade(self.slot(45000), stone, 1)
        self.assertEqual(partial["item_index"], 45002)
        self.reconnect(187005)
        self.assertEqual(self.kit(), {})
        self.assertEqual(self.slot(97002)["item_count"], 2)
        done = self.upgrade(partial, self.slot(97002), 2)
        self.assertEqual(done["item_index"], 45004)
        self.reconnect(187020)
        self.assertEqual(self.kit(), {})

    def test_disassemble_compose_and_armour_before_and_after_each_action(self):
        self.clear(20001)
        weapon = self.upgrade(self.slot(45000), self.kit()[97002], 3)
        self.clear(20002, 20003)
        spare = self.kit()[45000]
        self.reconnect(187060)
        self.assertEqual(self.kit(), {})
        self.send(self.client, 82321, items=[spare])
        self.reconnect(187080)
        self.assertEqual(self.kit(), {})
        self.clear(20004)
        materials = self.kit()
        self.reconnect(187090)
        self.assertEqual(self.kit(), {})
        self.send(self.client, 82325, compose_main=weapon, compose_sub=[materials[45004]],
                  compose_material=[])
        self.reconnect(187120)
        self.assertEqual(self.kit(), {})
        self.clear(20005, 20006, 20007)
        stone = self.kit()[97102]
        self.reconnect(187173)
        self.assertEqual(self.kit(), {})
        result = self.upgrade(self.slot(55000), stone, 1)
        self.assertEqual(result["item_index"], 55003)
        self.reconnect(187174)
        self.assertEqual(self.kit(), {})

    def test_first_camp_skips_unavailable_actions_and_does_not_issue_materials(self):
        # A player can skip the earlier reinforce and have no grade 5 target.
        self.clear(20001, 20002, 20003, 20004)
        self.assertEqual(self.send(self.client, 82507)["tutorial_index"], 187120)
        self.assertEqual(self.kit(), {})
        self.clear(20005, 20006)
        self.db.add_item("guest-A", 97102, 2)
        self.upgrade(self.slot(60000), self.slot(97102), 2)
        self.clear(20007)
        self.assertEqual(self.send(self.client, 82507)["tutorial_index"], 187174)
        self.assertEqual(self.kit(), {})

    def test_first_reinforce_when_already_grade_five(self):
        self.db.add_item("guest-A", 97002, 3)
        self.upgrade(self.slot(45000), self.slot(97002), 3)
        self.clear(20001)
        self.assertEqual(self.send(self.client, 82507)["tutorial_index"], 187020)
        self.assertEqual(self.kit(), {})

    def test_all_starter_types_have_an_affordable_guided_path(self):
        for kind, base in enumerate((30000, 35000, 40000, 45000, 50000, 51000, 755000)):
            with self.subTest(kind=kind):
                self.client, _ = self.login(f"starter-{kind}")
                self.send(self.client, 80101, character_name=f"Guide{kind}", weapon_item_type=kind, device_type=2)
                self.clear(20001)
                stone, = self.kit().values()
                weapon = self.upgrade(self.slot(base), stone, stone["item_count"])
                self.assertEqual(weapon["item_index"], base + 4)
                self.clear(20002)
                self.send(self.client, 80905, achieve_data=dict(index=123349, grade=1, count=1))
                self.clear(20003)
                spare = self.kit()[base]
                self.send(self.client, 82321, items=[spare])
                self.clear(20004)
                materials = self.kit()
                made = self.send(self.client, 82325, compose_main=weapon, compose_sub=[materials[base + 4]],
                                 compose_material=[])
                self.assertEqual(made["compose_result"]["item_index"], base + 5)
                self.assertEqual(self.send(self.client, 82507)["tutorial_index"], 187120)

    def test_disassembly_of_either_identical_spare_advances_once(self):
        # The first spare came from the boss. The guide must not issue a third.
        with patch("QuestsHandlers.scavenging.randrange", return_value=0), \
                patch("QuestsHandlers.scavenging.choice", return_value=45000):
            self.clear(20001)
        self.clear(20002, 20003)
        self.db.add_item("guest-A", 45000, 1)
        spares = [i for i in self.inventory(self.client).values() if i["item_index"] == 45000 and not i["item_state"]]
        self.assertEqual(len(spares), 2)
        self.assertEqual(self.kit(), {})
        self.send(self.client, 82321, items=[spares[-1]])
        self.reconnect(187080)
        self.assertEqual(self.kit(), {})
