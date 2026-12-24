"""Cross-check the live spawner roster, rewards and campaign protocol."""
import csv
from collections import Counter
from pathlib import Path
import os
import unittest
from unittest.mock import patch
from replay import ROOT
from test_server import EncryptedBMNet

def records(name):
    with (ROOT/'DB_Data'/f'SystemData_{name}.csv').open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


class BridgeHints(unittest.TestCase):
    def test_all_floors_include_seals_and_every_active_attack(self):
        from QuestsHandlers.quests_handler import (quests, spawner_index,
            _build_spawn_monsters_from_spawner_index, _scene_objects)
        names = {r['Keyword']:r['Name'] for r in records('Localize_EN')}
        m = {int(r['Index']):r for r in records('Monster')}
        resists = dict(DefensePower='BRIDGEPHYSICAL', FireResist='FIREELEMENTAL',
                       WindResist='WINDELEMENTAL', ElectronicResist='ELECTRONICELEMENTAL',
                       DarknessResist='DARKNESSELEMENTAL')
        seen = Counter()
        for q in records('Quest'):
            if q['QuestType']!='Despair':
                continue
            key = int(q['Index']),int(q['QuestLevel'])
            row = quests.get_exact(*key)
            actors = {s['index'] for s in _build_spawn_monsters_from_spawner_index(row)}
            points = spawner_index.find_spawners_for_quest(key[0],None)
            seals = {s['index'] for s in _scene_objects(row,points)}
            atk,defense = (q[f].split(',') for f in ('RecommendAttack','RecommendDefense'))
            self.assertTrue(all(names.get(k) for k in atk+defense))
            if not actors:
                self.assertTrue(any(p['type']=='Corrupt' for p in points))
                self.assertEqual((names[atk[0]], names[defense[0]]),('Varies','Varies'))
                seen['npc'] += 1
                continue
            types,weak = set(),set()
            for a in actors|seals:
                enemy = m[a]
                weak.add(resists[min(resists,key=lambda k:int(enemy[k]))])
                if a in actors and int(enemy['AttackPower']):
                    types.add('BRIDGEPHYSICAL')
                if a in actors and int(enemy['ElementPower']):
                    types.add(enemy['ElementType'].upper()+'RESIST')
            self.assertEqual(set(atk),weak,key)
            displayed = {k.replace('ELEMENTAL','RESIST') for k in defense}
            self.assertEqual(displayed, types, key)
            if 'BRIDGEPHYSICAL' in types:
                self.assertEqual(names['BRIDGEPHYSICAL'], 'Physical')
            seen['regular']+=1
            if seals: seen['seal']+=1
            if len(types)>1:
                self.assertEqual([names[k] for k in defense], ['Lightning','Flame'])
                seen['mixed']+=1
                self.assertEqual(key,(270008,3))
        self.assertEqual(seen,Counter(npc=25,regular=225,seal=25,mixed=1))

    def test_tiers_apply_after_rounding_to_live_quest_and_all_rift_depths(self):
        from QuestsHandlers import reward_skills as rewards
        depths = {int(r['Index']):int(r['Difficulty']) for r in records('Crack')}
        seen=Counter()
        for q in records('Quest'):
            kind=q['QuestType']
            idx=int(q['Index'])
            level=int(q['QuestLevel'])
            if kind=='TimeSpaceCrack' and idx not in depths:
                continue
            if kind not in ('Normal','Storyquest','TimeSpaceCrack','Dungeon','WorldBoss','Despair'):
                continue
            d=depths.get(idx,0)
            expected=2
            if kind in ('Normal','Storyquest'):
                expected=(2,2,2,2,3,4)[level-1]
            if d:
                expected=(2,2,3,4,4,4)[d-1]
                seen[d]+=1
            row=dict(index=idx,level=level,quest_type=kind)
            old=2 if kind!='Despair' or idx%5==0 or idx==270038 else 1
            self.assertEqual(rewards.payout(row,31,9,43,5,True,depth=d),
                (31*expected,9*expected,43*expected*old,5*expected*old),(idx,level))
            self.assertEqual(rewards.payout(row,31,9,43,5,False,depth=d),(31,9,43,5))
        self.assertEqual(seen,Counter({1:9,2:7,3:6,4:9,5:10,6:9}))


class CampaignRewards(EncryptedBMNet):
    def test_64bit_campaign_selection_payments_and_no_second_claim(self):
        from expansion import festival
        from player_db import _level_starts
        from QuestsHandlers.quests_handler import worldboss
        from expansion import vanilla_world
        self.enterContext(patch.dict(os.environ,IRE_SOLO='1',IRE_EDITION_SOLO='1',IRE_FESTIVALS='1'))
        c=self.create()
        self.send(c,82507)
        profile=lambda: self.db.get_player('guest-A')
        for cycle,scale in ((4,2),(5,3),(6,4)):
            q=next(r for r in records('Quest') if r['Index']=='20054' and int(r['QuestLevel'])==cycle)
            for event in (3,7,4):
                with self.db.packet():
                    p=profile()
                    p['character_exp']=_level_starts()[int(q['RecommendLevel'])-1]
                    p[festival.KEY].update(bonus=event,view=event,theme=1,other=-1)
                    p['quests']['cleared_map'].update({f'{i}:{n}':True for i in range(20001,20064) for n in range(1,7)})
                wire=min(5,cycle) if vanilla_world.installed(worldboss) else cycle
                with patch.dict(os.environ,IRE_ALTERNATE_CYCLE='1' if cycle==6 else '0'):
                    self.send(c,80407,quest_index=20054,quest_level=wire)
                    old_xp,old_gold=profile()['character_exp'],profile()['currency']['gold']
                    win=self.send(c,80403,items_drop=[],add_reward_exp=13,add_reward_gold=7)
                    x=int(q['EventExp' if event==3 else 'EXP'])
                    g=int(q['EventGold' if event==7 else 'Gold'])
                    vals=(scale*x,scale*(x*390//10000),scale*g*2,scale*2*(g*210//10000))
                    self.assertEqual(tuple(win[k] for k in ('reward_exp','get_exp','reward_gold','get_gold')),vals,(cycle,event))
                    self.assertEqual(win['remain_exp'],old_xp+sum(vals[:2]))
                    self.assertEqual(win['remain_gold'],old_gold+sum(vals[2:]))
                    self.assert_rejected(c,80403,9997,items_drop=[])
                    self.db._load()
                    self.assertEqual(profile()['character_exp'],win['remain_exp'])
                    self.assertEqual(profile()['currency']['gold'],win['remain_gold'])
