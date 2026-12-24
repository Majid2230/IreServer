"""Edition 70 boss comparisons and offline compensation receipts."""
from copy import deepcopy
import csv
import json
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class OfflineAccount(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_EDITION_SOLO='1',IRE_SOLO='1',IRE_ALTERNATE_CYCLE='0'))
        self.client=self.create()
        from expansion.campaign_repair import receipt_path
        self.receipt=receipt_path(self.db,'guest-A')

    def legacy(self):
        # Build an actual pre-69 save with the new-player exemption removed.
        self.receipt.unlink(missing_ok=True)
        with self.db.packet():
            p=self.db.get_player('guest-A')
            del p['campaign_repair_69'], p['gem_gift_70']
            p['quests']['cleared_map']={'20063:5':True,'20035:6':True,'20063:6':True}
            self.db.add_item('guest-A',97202,2)
        return self.save.read_bytes()

    def reopen(self, account='guest-A'):
        self.db._load()
        self.login(account)
        return self.db.get_player('guest-A')

    @staticmethod
    def amber(p):
        return sum(i['item_count'] for i in p['inventory'] if i['item_index']==97202)

    def test_restore_legacy_save_over_installation(self):
        snapshot=self.legacy()
        now=self.reopen()
        self.assertEqual(self.amber(now),8)
        self.assertEqual(now['quests']['cleared_map'],{'20063:5':True})
        self.assertEqual(json.loads(self.receipt.read_bytes()), {'amber':6,'rift_access':3,'gem_gift_70':1000,'update_gift_82':True})
        # Same account after replacing the local Unity preferences.
        self.save.write_bytes(snapshot)
        again=self.reopen('replacement-android')
        self.assertEqual(self.amber(again),2)
        self.assertTrue(again['quests']['cleared_map']['20063:6'])
        self.assertEqual(again['campaign_repair_69'],{'amber':6,'rift_access':3})
        self.assertEqual(self.db.list_players(),['guest-A'])

    def test_save_marker_only_survives_upgrade(self):
        self.legacy()
        self.reopen()
        self.receipt.unlink()
        with self.db.packet():
            p=self.db.get_player('guest-A')
            p['quests']['cleared_map']['20001:6']=True
            self.db.consume_item('guest-A',97202,6)
        for _ in range(3):
            p=self.reopen()
            self.assertEqual(self.amber(p),2)
            self.assertTrue(p['quests']['cleared_map']['20001:6'])
            self.assertEqual(json.loads(self.receipt.read_bytes()),{'amber':6,'rift_access':3,'gem_gift_70':1000,'update_gift_82':True})

    def test_atomic_failure_and_retry(self):
        from player_db import _AtomicFile
        snapshot=self.legacy()
        with patch.object(_AtomicFile,'write',side_effect=OSError('failed save')):
            with self.assertRaises(OSError):
                with self.db.packet():
                    self.db.mark_login('guest-A')
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.save.read_bytes(),snapshot)
        self.assertEqual(self.amber(self.reopen()),8)
        self.assertEqual(self.amber(self.reopen()),8)

    def test_secondary_write_failure_keeps_primary_marker(self):
        from player_db import _AtomicFile
        self.legacy()
        write=_AtomicFile.write
        def partial(path,text):
            if str(path)==str(self.receipt):
                raise OSError('retry auxiliary write')
            write(path,text)
        with patch.object(_AtomicFile,'write',side_effect=partial):
            self.assertEqual(self.amber(self.reopen()),8)
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.amber(self.reopen()),8)
        self.assertTrue(self.receipt.exists())

    def test_distinct_owners_and_aliases(self):
        from expansion.campaign_repair import receipt_path
        self.legacy()
        with self.db.packet():
            clone=deepcopy(self.db.get_player('guest-A'))
            clone.update(udid='guest-B',character_sn=10001)
            self.db.data['players']['guest-B']=clone
            self.db.data['paired_devices']={'pair-A':'guest-A'}
        for owner in ('guest-A','guest-B','pair-A','guest-B','guest-A'):
            self.reopen(owner)
        self.assertEqual(self.amber(self.db.get_player('guest-A')),8)
        self.assertEqual(self.amber(self.db.get_player('guest-B')),8)
        self.assertTrue(receipt_path(self.db,'guest-B').exists())
        self.assertFalse(receipt_path(self.db,'pair-A').exists())

    def test_invalid_receipt_cannot_grant(self):
        self.legacy()
        self.receipt.write_text('{"damaged":')
        p=self.reopen()
        self.assertEqual(self.amber(p),2)
        self.assertTrue(p['quests']['cleared_map']['20063:6'])

    def test_boss_scaling_by_actual_spawn(self):
        from QuestsHandlers.quests_handler import _build_spawn_monsters_from_spawner_index as build,quests
        def table(name):
            with (ROOT/'DB_Data'/f'SystemData_{name}.csv').open(encoding='utf-8-sig') as f:
                return list(csv.DictReader(f))
        mob={int(m['Index']):m for m in table('Monster')}
        if mob.get(184072,{}).get('Name')!='WindProwler':
            if not (ROOT / '.solo-build').exists() or 184072 not in mob:
                self.skipTest('requires edition 70 campaign catalog')
            self.fail('Prowler binding missing')
        def power(row):
            return int(row['AttackPower'])+int(row['ElementPower'])
        def physical(row,lv):
            d=float(row['DefensePower'])
            resist=d*(1.15-.001*lv)/((125-.25*lv)*lv+400-lv+d)
            return int(row['MaxHP'])/(1-min(.95,max(.1,resist)))
        leaders=set()
        covered=set()
        for stage in range(20001,20064):
            def roster(lv):
                return {s['uid']:mob[s['index']] for s in build(quests.get_exact(stage,lv))}
            before,after=roster(5),roster(6)
            for uid,actor in after.items():
                if not actor['Resource'].startswith(('Boss/','LesserBoss/')):
                    continue
                old=before[uid]
                covered.add(stage)
                leaders.add(actor['Index'])
                self.assertGreaterEqual(int(actor['MaxHP']),1.119*int(old['MaxHP']),stage)
                self.assertGreaterEqual(power(actor),1.049*power(old),stage)
                for level in (75,100,120):
                    self.assertGreater(physical(actor,level),1.099*physical(old,level),stage)
        self.assertEqual((len(leaders),len(covered)),(55,45))
        self.assertEqual(mob[179114]['Name'],'Drako')
        self.assertNotEqual(mob[184502]['Tribe'],mob[184503]['Tribe'])
        self.assertEqual(mob[184502]['MaxHP'],mob[184503]['MaxHP'])

    def test_prowler_only_changes_wind_variants(self):
        def table(name):
            with (ROOT/'DB_Data'/f'SystemData_{name}.csv').open(encoding='utf-8-sig') as f:
                return list(csv.DictReader(f))
        actors=table('Monster')
        if not any(m['Index']=='184072' for m in actors):
            self.skipTest('requires expanded campaign tables')
        self.assertEqual({int(m['Index'])for m in actors if m['Name']=='WindProwler'},
                         {184072,184092,184123})
        affects={a['Name']:a for a in table('MonsterAffect')}
        bindings={}
        for a in table('MonsterAction'):
            if a['Key'] in ('Insidious','WindProwler'):
                bindings.setdefault(a['Key'],{})[a['Name']]=a
        self.assertEqual(bindings['Insidious'].keys(),bindings['WindProwler'].keys())
        def canonical(row):
            # A regenerated CSV may print a float as 0.0 instead of 0.
            return {k:float(v) if k in ('Speed','Stick','HoldTime','Distance','OptimalDistance') else v
                    for k,v in row.items()}
        checked=0
        for name,old in bindings['Insidious'].items():
            new=bindings['WindProwler'][name]
            self.assertEqual(canonical(dict(new,Key=old['Key'],AffectName=old['AffectName'])),canonical(old))
            effect=affects.get(old['AffectName'])
            if old['Target']=='2' and effect and effect['Type']=='0' and int(effect['AttackRate'])>0:
                self.assertEqual(int(effect['ElementRate']),0)
                self.assertEqual(canonical(affects[new['AffectName']]),canonical(dict(effect,Name=new['AffectName'],ElementRate=effect['AttackRate'])))
                checked+=1
            else:
                self.assertEqual(new['AffectName'],old['AffectName'])
        self.assertEqual(checked,25)
