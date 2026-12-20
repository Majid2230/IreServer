"""Check the published rates exhaustively, independent of the random seed."""
from collections import Counter
import json,os
from unittest.mock import patch
from test_server import EncryptedBMNet
from replay import ROOT


class LastCycle(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_SOLO="1",IRE_ALTERNATE_CYCLE="0"))
        self.c=self.create()

    def test_exact_pair_rates_and_victory_recovery(self):
        from QuestsHandlers import scavenging as loot
        from QuestsHandlers.quests_handler import _items_index as items, quests
        from expansion import world_rules
        with self.db.packet():
            q=self.db.get_player('guest-A')['quests']
            q['cleared_map']['20063:5']=True
            q['cleared_map'].update({str(i)+':6':True for i in range(20001,20063)})
        for i in range(20001,20063):
            row=quests.get_exact(i,6); offers=row['drop_items']
            tally=Counter()
            with patch.object(loot,'randrange',side_effect=range(100)):
                for n in range(100):
                    pair=loot.campaign_prize(6,offers,items)
                    self.assertEqual(len(set(pair)),2)
                    for code in pair:
                        self.assertIn(code,offers)
                        item=items.info(code)
                        tally[int(item['grade']) if item['category'] in ('Armor','Weapon') else 0]+=1
            self.assertEqual(tally,Counter({6:70,11:60,16:30,0:40}))
            req=dict(quest_index=i,quest_level=6)
            start=self.send(self.c,80407,**req)
            actors=start['monster_data']
            self.assertTrue(all(184000+(i-20000)*10<=m['index']<=184004+(i-20000)*10 for m in actors))
            if i in world_rules.SEALS:self.assertFalse(any(m['drop_items'] for m in actors))
            if i in (20058,20060):
                anchor,extra={20058:('bf21e7e3-bda5-442f-93e6-e309d2814575',184583),
                              20060:('20d8c64b-2f1f-44ba-8031-e46ea84890a7',184603)}[i]
                self.assertEqual([m['index'] for m in actors if m['uid']==anchor],[extra-1])
                self.assertFalse(any(m['index']==extra for m in actors))
            drawn=self.db.get_player('guest-A')['quests']['active']['boss_drop']
            self.db._load()
            self.assertEqual(self.send(self.c,80407,**req),start)
            paid=self.send(self.c,80403,items_drop=[])['get_items_drop']
            self.assertCountEqual([r['item_index'] for r in paid],drawn)
            self.assert_rejected(self.c,80403,9997)

    def test_every_available_knight_reward_band(self):
        from QuestsHandlers import scavenging as loot
        from QuestsHandlers.quests_bosscrack_handler import _itemdata_entry
        from QuestsHandlers.quests_handler import quests,_items_index
        from QuestsHandlers.otherquests_handler import _build_dungeon_info
        levels=json.loads((ROOT/'DB_Data/Android251_Spawners.json').read_text())['levels']
        labels={s[2]:s[4] for _,name,points in levels if name.isdecimal() and 215001<=int(name)<=215023 for s in points}
        seen=set()
        for group in (215000,215010,215020):
            for level in range(1,21):
                rooms=_build_dungeon_info(dict(index=group,quest_indices=[group+n for n in (1,2,3)]),level)
                arm=forge=0
                for room in rooms:
                    i=room['dungeon_index']
                    row=quests.get_exact(i,level)
                    for actor in room['monster_data']:
                        name=labels[actor['uid']]
                        if not name.startswith('[Boss]'):
                            for item in actor['drop_items']:
                                if item['item_index'] in (97200,97201,97202):arm+=item['item_count']
                                elif item['item_type'] in (301,302):forge+=item['item_count']
                                else:self.fail(item)
                            continue
                        if 'LostKnight' not in name:continue
                        if (i,level) in seen:continue
                        seen.add((i,level))
                        count=Counter()
                        for n in range(100):
                            with patch.object(loot._dungeon,'randrange',side_effect=[n,0]):
                                loot.personal_drops([actor],[dict(guid=actor['uid'],name=name)],row,_items_index,_itemdata_entry)
                            d,=actor['drop_items']
                            key=d['item_index']
                            if key<97000:
                                self.assertIn(key,row['drop_items'])
                                self.assertEqual(_items_index.info(key)['category'],'Armor')
                                self.assertEqual(d['item_count'],1)
                                count['armour']+=1
                            else:
                                self.assertEqual(d['item_count'],2)
                                count[key]+=1
                        self.assertEqual(count,Counter({'armour':40,97351:50,97200+int(level>=6)+int(level>=12):10}))
                self.assertEqual(arm,25)
                self.assertIn(forge,range(8,13))
        self.assertGreaterEqual(len(seen),20)
