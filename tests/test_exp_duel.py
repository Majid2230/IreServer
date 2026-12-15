"""Arena contracts, deterministic interruptions and both practice kits."""
from copy import deepcopy
import json
import unittest

from expansion import duel


class SoloDuel(unittest.TestCase):
    def check_view(self, state):
        before = deepcopy(state)
        title, status, hint, actions, hp, maximum, foe, top = duel.view(state)
        self.assertEqual(state, before)
        self.assertLess(len(title), 28)
        self.assertLess(len(status), 42)
        self.assertLess(len(hint), 69)
        self.assertEqual(len(set(actions)), 4)
        self.assertTrue(all(0 < len(s) <= 12 for s in actions))
        self.assertEqual((hp, foe), (state["hp"], state["foe"]))
        self.assertTrue(0 <= hp <= maximum and 0 <= foe <= top)
        return actions

    def test_all_rivals_both_kits_persist_mid_round_and_reward_correct_timing(self):
        openings = set()
        for rival in range(7):
            for lantern in (False,True):
                d = duel.start(rival,lantern)
                openings.add(d["move"])
                for turn in range(24):
                    self.check_view(d)
                    copy = json.loads(json.dumps(d))
                    kind = duel.MOVES[d["move"]].opening
                    move = {"strike":0,"guard":2,"dodge":3,"break":1,
                            "free":0 if d["follow"] else 1}[kind]
                    result = duel.step(d,move)
                    self.assertEqual(duel.step(copy,move),result)
                    self.assertEqual(d,copy)
                    if result:
                        break
                self.assertEqual((result,d["hp"],d["foe"]), ("win",100,0), (rival,lantern))
                self.check_view(d)
                self.assertEqual(duel.step(d,0),"win")
                self.assertEqual(d,copy)
        self.assertEqual(len(openings),7)

    def test_one_button_spam_loses_and_ends_even_if_replayed(self):
        for rival in range(7):
            for lantern in (False,True):
                for action in range(4):
                    d = duel.start(rival,lantern)
                    for turn in range(24):
                        self.check_view(d)
                        if duel.step(d,action):
                            break
                    self.assertEqual(d["result"],"loss",(rival,lantern,action))
                    before = deepcopy(d)
                    self.assertEqual(duel.step(d,0),"loss")
                    self.assertEqual(d,before)

    def test_guard_dodge_and_reactive_shield(self):
        d = duel.start(6,False)
        bad = deepcopy(d)
        duel.step(bad,0)
        self.assertEqual(bad["move"],"return")
        self.assertEqual(bad["foe"], d["foe"])
        self.assertEqual(bad["charge"],0)
        self.assertLess(bad["hp"],100)
        duel.step(d,1)
        self.assertEqual(d["move"],"thrust")
        duel.step(d,2)
        self.assertTrue(self.check_view(d)[0].startswith("Riposte"))
        duel.step(d,3)
        self.assertTrue(self.check_view(d)[0].startswith("Pursuit"))
        self.assertEqual(d["hp"],100)
        before = d["foe"]
        duel.step(d,0)
        self.assertEqual((before-d["foe"], d["charge"]), (25,1))

    def test_light_absorbs_curse_only_if_kept_active(self):
        d = duel.start(5,True)
        duel.step(d,1)
        self.assertEqual((d["pool"], d["move"]), (1,"mark"))
        recall = deepcopy(d)
        duel.step(recall,1)
        self.assertEqual((recall["curse"], recall["pool"]), (2,0))
        duel.step(d,0)
        self.assertEqual((d["curse"],d["pool"]), (0,2))
        self.assertEqual(self.check_view(d)[1],"Recall x2")
        before = d["foe"]
        duel.step(d,1)
        self.assertEqual((d["pool"],before-d["foe"]), (0,39))

    def test_poison_is_cleared_by_a_timed_dodge(self):
        d = duel.start(3,False)
        duel.step(d,0)
        self.assertEqual(d["poison"],2)
        hp = d["hp"]
        duel.step(d,3)
        self.assertEqual((d["hp"], d["poison"]),(hp,0))

    def test_bad_input_does_not_advance_the_bout(self):
        for i in (-1,7,True,1.2,None):
            with self.assertRaises(ValueError):
                duel.start(i,False)
        d = duel.start(0,False)
        for a in (-1,4,True,1.2,None):
            with self.assertRaises(ValueError):
                duel.step(d,a)
        self.assertEqual(d,duel.start(0,False))
