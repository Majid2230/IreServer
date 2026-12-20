"""Check the generated combat tables in addition to the original rig inputs."""
import csv
import struct
from pathlib import Path
import unittest
from expansion.combat_bindings import BRIDGE_DUST, MORGAN_KEYS, MUNIN_SHADOW


ROOT = Path(__file__).resolve().parents[1]


def read(name):
    with (ROOT / 'DB_Data' / ('SystemData_' + name + '.csv')).open(encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)


class CombatBindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monsters = {int(m['Index']): m for m in read('Monster')}
        cls.effects = {a['Name']: a for a in read('MonsterAffect')}
        cls.actions = {}
        for a in read('MonsterAction'):
            group = cls.actions.setdefault(a['Key'], {})
            if a['Name'] in group:
                raise ValueError(a['Name'])
            group[a['Name']] = a

    def test_rector_attacks_and_follow_ups(self):
        self.assertEqual({k for k, m in self.monsters.items() if m['Name'] == 'RectorElite'},
                         {179130, 179133, 179136, 184612})
        group = self.actions['RectorElite']
        self.assertEqual(len(group), 40)
        for name, a in self.actions['Rector'].items():
            if name.endswith('_LightShot'):
                continue
            new = group[name.replace('_Boss_', '_EliteBoss_')]
            for field in ('AffectName', 'ProjectileName', 'Type', 'Target', 'NumDot'):
                self.assertEqual(new[field], a[field], (name, field))
            # CSV precision varies. Compare the exact Unity single-precision values.
            self.assertEqual(struct.pack('<f', float(new['HoldTime'])),
                             struct.pack('<f', float(a['HoldTime'])))
            if a['NextAction']:
                self.assertIn(new['NextAction'], group)
        for part in ('Staff', 'Bead'):
            intro = group['Rector_EliteBoss_001_Encounter_01_' + part]
            hit = self.effects[intro['AffectName']]
            self.assertEqual((hit['AttackRate'], hit['ElementRate']), ('0', '0'))

    def test_munin_and_phase_cues(self):
        self.assertEqual({k for k, m in self.monsters.items() if m['Name'] == 'MuninElite'}, set(MUNIN_SHADOW)|{184592,184593})
        for cast in ('Attack_02_4', 'Skill_03_1', 'Skill_03_2'):
            a = self.actions['MuninElite']['Munin_EliteBoss_001_' + cast]
            self.assertIn(a['NextAction'], self.actions['MuninElite'])
            self.assertGreater(int(self.effects[a['AffectName']]['ElementRate']), 0)
        for key in ('MuninElite', 'DestroyerOverwatch', 'RectorElite'):
            phase, = (a for n, a in self.actions[key].items() if n.endswith('_Phase'))
            f = self.effects[phase['AffectName']]
            self.assertEqual((phase['Target'], f['Type']), ('1', '1'))
            self.assertTrue(0 < float(f['HoldTime']) <= 4.1)

    def test_bridge_dust_only_converts_physical_to_lightning(self):
        self.assertEqual({k for k, m in self.monsters.items() if m['Name'] == 'BridgeDust'}, BRIDGE_DUST)
        for index in BRIDGE_DUST:
            actor = self.monsters[index]
            self.assertEqual((actor['AttackPower'], actor['Group']), ('0', 'Dust'))
            self.assertGreater(float(actor['ElementPower']), 0)
        self.assertEqual(self.actions['Dust'].keys(), self.actions['BridgeDust'].keys())
        count = 0
        for name, a in self.actions['Dust'].items():
            old = self.effects[a['AffectName']]
            new = self.effects[self.actions['BridgeDust'][name]['AffectName']]
            if a['Target'] == '2' and old['Type'] == '0' and int(old['AttackRate']):
                count += 1
                self.assertEqual((new['AttackRate'], new['ElementRate']), ('0', old['AttackRate']))
                self.assertEqual(old['ElementRate'], '0')
                self.assertEqual(old['AbnormalRate'], new['AbnormalRate'])
            else:
                self.assertEqual(old, new)
        self.assertEqual(count, 9)

    def test_morgan_secondary_flashes_cannot_hit_twice(self):
        for key in MORGAN_KEYS:
            group = self.actions[key]
            for swing in ('01_1', '01_2', '02_2'):
                prefix = 'Morgan_Boss_001_Attack_' + swing
                flash = group[prefix + '_02']
                self.assertEqual((flash['Target'], flash['AffectName'], flash['NextAction']), ('0', '', ''))
                self.assertTrue(flash['EffectName'])
                self.assertEqual(group[prefix + '_01']['Target'], '2')
            hit = group['Morgan_Boss_001_Skill_03_1_01']
            self.assertEqual((hit['Target'], hit['NumDot'], hit['ProjectileName']),
                             ('2', '1', 'WeaponCol_Skill_03_1'))

    def test_minor_encounters_and_all_links(self):
        for kind in ('Normal', 'LesserBoss'):
            for side, arm in (('L', 'Left'), ('R', 'Right')):
                claw = self.actions['Hellhound'][f'Hellhound_{kind}_001_Skill_06_{side}']
                self.assertEqual(claw['ProjectileName'], 'WeaponCol_' + arm + 'Arm')
            name = f'Goupha_{kind}_001_Attack_02_4'
            self.assertEqual(self.actions['Goupha'][name]['NextAction'], name + '_Hit')
        self.assertEqual(self.actions['Dainn']['Evade_Sword']['Target'], '1')
        self.assertEqual(self.actions['Lyrius']['Lyrius_Boss_001_Skill_06_2']['Type'], '0')
        for key, group in self.actions.items():
            for a in group.values():
                if a['NextAction']:
                    self.assertIn(a['NextAction'], group, key)
                if a['AffectName']:
                    self.assertIn(a['AffectName'], self.effects, key)
