"""Regression tests for NG+5 campaign combat and one-time save repair."""
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import os
from statistics import mean
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class CampaignRepair(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                    IRE_ALTERNATE_CYCLE="0"))
        self.client = self.create()

    def player(self):
        return self.db.get_player('guest-A')

    def reopen(self):
        self.db._load()
        self.send(self.client, 80001, android_uid='guest-A', device_type=2)
        return self.player()

    @staticmethod
    def stock(player):
        amounts = Counter()
        for slot in player['inventory']:
            amounts[slot['item_index']] += slot['item_count']
        return amounts

    def test_new_character_never_resets_or_claims(self):
        with self.db.packet():
            self.player()['quests']['cleared_map']['20001:6'] = True
        items = self.stock(self.player())
        p = self.reopen()
        self.assertEqual(items, self.stock(p))
        self.assertTrue(p['quests']['cleared_map']['20001:6'])

    def test_early_character_stack_and_transaction(self):
        from player_db import _item_stack_limit
        with self.db.packet():
            p = self.player()
            p.pop('campaign_repair_69')
            from expansion.campaign_repair import receipt_path
            receipt_path(self.db, 'guest-A').unlink(missing_ok=True)
            p['quests']['cleared_map']['20001:1'] = True
            self.db.add_item('guest-A', 97202, min(998, _item_stack_limit(97202)-1))
        original = deepcopy(self.player())
        with self.assertRaisesRegex(RuntimeError, 'abort'):
            with patch.object(self.db, 'add_item', side_effect=RuntimeError('abort')):
                with self.db.packet():
                    self.db.mark_login('guest-A')
        self.assertEqual(original, self.player())
        self.db._load()
        self.assertEqual(original, self.player())
        for _ in range(2):
            p = self.reopen()
            self.assertEqual(p['quests'], original['quests'])
            self.assertEqual(self.stock(p), self.stock(original) + Counter({97202:6}))
            for slot in p['inventory']:
                if slot['item_index'] == 97202:
                    self.assertLessEqual(slot['item_count'], _item_stack_limit(97202))

    def test_partial_full_replay_and_unlocks(self):
        from QuestsHandlers.quests_bosscrack_handler import _can_enter
        from expansion.journey import request_board
        for stage, mask in [(1, 0), (35, 1), (63, 3)]:
            with self.subTest(stage=stage):
                # These three fixtures represent independent installations.
                from expansion.campaign_repair import receipt_path
                receipt_path(self.db, 'guest-A').unlink(missing_ok=True)
                with self.db.packet():
                    p = self.player()
                    p.pop('campaign_repair_69')
                    q = p['quests']
                    q['cleared_map'] = {'20063:5':True, '20001:5':True}
                    q['cleared_map'].update({f'{i}:6':True for i in range(20001, 20001+stage)})
                    q['best_rank'] = {'20001':{'5':2,'6':1}}
                    q['best_star'] = {'20001:6':3, '20001:5':2}
                    q['cleared'] = [{'20001:6':1, '20001:5':1}]
                    for k in ('try_count', 'clear_count', 'fail_count'):
                        q[k] = {'20001:6':4,'20001:5':2}
                before = deepcopy(self.player())
                p = self.reopen()
                q = p['quests']
                self.assertEqual(self.stock(p), self.stock(before) + Counter({97202:6}))
                self.assertEqual(q['cleared_map'], {'20063:5':True,'20001:5':True})
                self.assertEqual(q['best_rank'], {'20001':{'5':2}})
                for k in ('try_count','clear_count','fail_count'):
                    self.assertEqual(q[k], {'20001:5':2})
                self.assertEqual(int(request_board(p, {}, 0).split('|')[4]), mask)
                for index,bit in ((20035,1),(20063,2)):
                    self.assertEqual(_can_enter(p,dict(quest_index=index, quest_level=6)), bool(mask & bit))
                response = self.send(self.client,80409)['quest_info']
                self.assertFalse(any(rank['quest_level']==6 for r in response for rank in r['clear_rank_info']))
                self.send(self.client,80407,error=403,quest_index=20002,quest_level=6)
                first = self.send(self.client,80407,quest_index=20001,quest_level=6)
                self.assertTrue(first['is_first_try'])
                won = self.send(self.client,80403,items_drop=[])
                self.assertTrue(won['is_new_clear'])
                saved = deepcopy(self.player())
                again = self.reopen()
                self.assertEqual(self.stock(again), self.stock(saved))
                self.assertTrue(again['quests']['cleared_map']['20001:6'])

    def test_ordinary_spawners_against_ng4(self):
        from QuestsHandlers import scene_index
        from QuestsHandlers.quests_handler import _build_spawn_monsters_from_spawner_index as build, quests
        def rows(name):
            with (ROOT / 'DB_Data' / f'SystemData_{name}.csv').open(encoding='utf-8-sig') as f:
                return list(csv.DictReader(f))
        monsters = {int(m['Index']):m for m in rows('Monster')}
        if 184010 not in monsters:
            self.skipTest('requires expanded campaign tables')
        affects = {a['Name']:a for a in rows('MonsterAffect')}
        standard = defaultdict(list)
        for action in rows('MonsterAction'):
            a = affects.get(action['AffectName'])
            if a and action['Target']=='2' and a['Type']=='0' and '_Normal_' in action['Name']:
                rates = int(a['AttackRate']), int(a['ElementRate'])
                if sum(rates)>0:
                    standard[action['Key']].append(rates)
        def hit(m, defence):
            level = int(m['Level'])
            d = defence*(1.15-level*.001)/((125-.25*level)*level+defence+400-level)
            factor = 1-min(.95,max(.10,d))
            return factor*mean((int(m['AttackPower'])*a+int(m['ElementPower'])*e)/10000
                               for a,e in standard[m['Name']])
        total = stages = 0
        for i in range(20001,20064):
            points = {s['guid']:s for s in scene_index.levels()[str(i)] if s['type']=='Monster'}
            def guards(level):
                ret = {}
                for actor in build(quests.get_exact(i,level)):
                    point = points[actor['uid']]
                    if point['name'].startswith('[Boss]') or point['parent'].startswith('KeyMother'):
                        continue
                    ret[actor['uid']] = monsters[actor['index']]
                return ret
            prev, now = guards(5), guards(6)
            self.assertEqual(prev.keys(), now.keys(), i)
            if not now:
                continue
            stages += 1
            total += len(now)
            for uid in now:
                self.assertGreater(int(now[uid]['MaxHP']), int(prev[uid]['MaxHP']), (i,uid))
            for defence in (0, 18000, 40000):
                old, new = [mean(hit(r, defence) for r in level.values()) for level in (prev,now)]
                self.assertGreater(new, old, (i,defence,old,new))
        self.assertEqual((stages,total),(60,659))
