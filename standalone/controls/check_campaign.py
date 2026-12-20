"""Audit the campaign start packets against the actual APK before simulating wins.

Run from the standalone directory with its host test dependencies:
    python3 -B controls/check_campaign.py android/<build>.apk

This checks data, prefab components, script prerequisites and damage arithmetic.
It cannot observe animation state changes, hit detection or AI during gameplay.
"""
from collections import Counter, defaultdict
from contextlib import ExitStack
from ctypes import c_float
import io
import json
import math
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

import UnityPy
from check_scenes import bundle, require, unity_file

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import campaign_socket


# PrologueMgr and EndingMgr delete Drako after a scripted action. His 99,999,999
# HP is intentional only for these two actors, never for a kill objective.
SCRIPTED = {
    20000: ('84552f42-04e5-47c9-b715-ab6eebb8df92', '7b067634-378b-4cb2-b07b-ba7c79ba474b'),
    20063: ('fa53c787-fa1c-43fd-be7b-3183e86ab388', '6c09ad09-7bd9-4108-b25b-1f97c0b6d714'),
}


def prefab_controllers(apk, resources):
    """Resolve the enabled scripts on each actual prefab, not just its filename."""
    scene = UnityPy.load(unity_file(apk, 'globalgamemanagers'))
    manager, = (o for o in scene.objects if o.type.name == 'ResourceManager')
    paths = {k.casefold(): v for k, v in manager.read_typetree()['m_Container']}
    scripts = UnityPy.load(unity_file(apk, 'globalgamemanagers.assets'))
    types = {o.path_id: o.read().m_ClassName for o in scripts.objects if o.type.name == 'MonoScript'}
    result = {}
    for resource in sorted(resources):
        ref = paths['monster/' + resource.casefold()]
        require(ref['m_FileID'] > 0, ('Expected external monster prefab', resource))
        path = manager.assets_file.externals[ref['m_FileID'] - 1].path
        prefab = UnityPy.load(unity_file(apk, path))
        objects = {o.path_id: o for o in prefab.objects}
        root = objects[ref['m_PathID']].read()
        require(root.m_IsActive, ('Disabled monster prefab', resource))
        enabled = set()
        for _, pointer in root.m_Component:
            component = objects[pointer.m_PathID]
            if component.type.name != 'MonoBehaviour':
                continue
            raw = component.get_raw_data()
            bank, sid = struct.unpack_from('<iq', raw, 16)
            if raw[12] and bank == 1:
                enabled.add(types[sid])
        require({'HP', 'Status'} <= enabled and {'MonsterBehaviorTree', 'BM_BehaviorTree'} & enabled,
                ('Missing combat component', resource, enabled))
        controller, = enabled & {'BossController', 'MonsterController'}
        result[resource] = controller
    return result


def physical_hit(level, defense, attack):
    # Affect_Damage.CalculateDamage, unguarded noncritical strike at optimal
    # range, no elements, status modifiers or other buffs. HP is a Unity float.
    require(0 < level < 400, ('Invalid campaign recommendation', level))
    reduction = defense * (1.15 - level * .001) / ((125 - level * .25) * level + defense + 400 - level)
    return math.floor(attack * (1 - min(.95, max(.1, reduction))))


class Audit:
    def __init__(self, read):
        patch = 'patch/Android/251/'
        version = read(patch + '0/bundle_version.txt').decode().strip()
        def load(name):
            return read(patch + version + '/' + name)
        client = bundle(load, 'defaultdata.10birds', 'Quest', 'Monster', 'Item')
        game = bundle(load, 'gamedata.10birds', 'MonsterAction', 'MonsterAffect', 'PlayerAffect')
        self.quests = {(q['Index'], q['QuestLevel']): q for q in client['Quest'] if q['QuestType'] in (0, 2, 8)}
        self.mobs = {m['Index']: m for m in client['Monster']}
        self.items = {item['Index']: item for item in client['Item']}
        self.shards = {item['Index']: item for item in client['Item'] if item['Type'] in (301, 302)}
        require(len(self.mobs) == len(client['Monster']), 'Duplicate Unity monster row')
        self.actions = defaultdict(dict)
        self.effects = {a['Name'] for a in game['MonsterAffect']}
        self.moves = {a['Name'] for a in game['MonsterAction']}
        for action in game['MonsterAction']:
            keyed = self.actions[action['Key']]
            require(action['Name'] not in keyed, ('Duplicate action', action['Key'], action['Name']))
            keyed[action['Name']] = action
        weapon, = (i for i in client['Item'] if i['Index'] == 35000)
        cut, = (a for a in game['PlayerAffect'] if a['Name'] == 'Sword_Vertical_Cut_01')
        self.attack = weapon['Ability']['Ability']['AttackPower'] * cut['AttackRate'] / 10000
        manifest = json.loads(read('DB_Data/Android251_Spawners.json'))['levels']
        self.points = {int(k): [s for s in slots if s[3]] for _, k, slots in manifest if k.isdecimal()}
        self.stages, self.seen = set(), set()
        self.bindings = Counter()
        self.seals = self.scripted = 0

    def inspect(self, index, cycle, packet):
        key = (index, cycle)
        require(key not in self.stages and self.quests[key]['LimitTime'] > 0, ('Invalid stage', key))
        self.stages.add(key)
        scene = self.points[index]
        entities = packet['monster_data']
        monsters = {m['uid']: self.mobs[m['index']] for m in entities}
        points = {s[2]: (s[4], s[5]) for s in scene if s[1] == 'MonsterSpawner'}
        require(monsters.keys() == points.keys() and len(monsters) == len(entities) and
                all(m['spawner_type'] == 1 for m in entities), ('Monster binding mismatch', key))
        seals = [s[2] for s in scene if s[1] == 'SealStoneSpawner']
        require(sorted(seals) == sorted(s['uid'] for s in packet['object_data']), ('Seal mismatch', key))
        if seals:
            require(not any(m['drop_items'] for m in entities),
                    ('Respawning seal guard carries a pickup', key))
        ordinary = [m for m in entities if not points[m['uid']][0].startswith('[Boss]')
                    and not points[m['uid']][1].startswith('KeyMother')]
        if not seals and index not in SCRIPTED and ordinary:
            picks = [d for m in ordinary for d in m['drop_items']]
            amber = [d for d in picks if d['item_index'] == 97200]
            shards = [d for d in picks if d['item_index'] in self.shards]
            weapons = [d for d in picks if d['item_type'] in range(7)]
            require(all(len(m['drop_items']) <= 2 for m in ordinary)
                    and 1 <= len(shards) <= 4 and len(amber) <= 1 and len(weapons) <= 1
                    and len(picks) == len(shards) + len(amber) + len(weapons)
                    and all(d['item_count'] == 1 and self.items[d['item_index']]['Type'] == d['item_type']
                            for d in picks), ('Incorrect campaign pickups', key, picks))
            for drop in weapons:
                item = self.items[drop['item_index']]
                ranks = ((1,), (6,11), (6,11), (6,11), (6,11), (6,11,16))[cycle - 1]
                require(item['Grade'] in ranks and item['Rarity'] == 'Normal'
                        and item['Index'] in self.quests[key]['DropItems'], ('Wrong weapon', key, drop))
            for drop in shards:
                item = self.shards.get(drop['item_index'])
                require(item and item['Type'] == drop['item_type'] and drop['item_count'] == 1
                        and item['UpgradeExp'] > 0 and item['MaxCount'] > 1, ('Invalid shard', key, drop))
        for obj in packet['object_data']:
            seal = self.mobs[obj['index']]
            require(obj['spawner_type'] == 5 and seal['Group'] == 'SealStone' and 0 < seal['MaxHP'] < 99999999,
                    ('Invalid seal', key, obj))
            self.seals += 1
        drako, kerr = SCRIPTED.get(index, (None, None))
        if drako:
            require(monsters[drako]['Resource'] == 'EliteBoss/Drako_EliteBoss_For_Prologue' and
                    monsters[kerr]['Resource'] == ('Boss/Kerr_For_Prologue' if index == 20000 else 'Boss/Kerr_Boss_001'),
                    ('Wrong story actor', key))
            require('Drako_EliteBoss_001_Skill_02_For_Prologue' in self.actions[monsters[drako]['Name']],
                    ('Missing warp action', key))
            if index == 20000:
                require('Drako_EliteBoss_001_Skill_01_For_Prologue' in self.actions[monsters[drako]['Name']] and
                        'Kerr_Boss_002_Attack_02' in self.actions[monsters[kerr]['Name']], 'Missing tutorial action')
        if index == 20050:
            protected = monsters['1e4643ea-a37c-4e95-9658-800912ec2f04']
            target = monsters['8f477aae-7dcb-46cd-bb48-f6f1baa54110']
            require(protected['Tribe'] != target['Tribe'] and
                    target['Index'] == self.quests[key]['Boss'], ('Rescue target at risk', key))
            if cycle == 6:
                require(protected['Index'] == 184502 and target['Index'] == 184503 and
                        protected['Resource']=='Boss/Aker_Boss_001' and
                        self.mobs[182592]['Tribe'] != protected['Tribe'] and
                        self.mobs[182592]['Ability'] == self.mobs[182594]['Ability'],
                        'Gauntlet and rescue variants must stay separate')
        leaders = 0
        for uid, mob in monsters.items():
            name, parent = points[uid]
            leader = name.startswith('[Boss]') or parent.startswith('KeyMother')
            leaders += int(leader)
            resource = mob['Resource']
            self.bindings[index, cycle, leader, resource] += 1
            ctx = (key, uid, name, mob['Index'], resource)
            require(resource and self.actions[mob['Name']], ('Missing combat data', ctx))
            if mob['Index'] not in self.seen:
                for field in ('GroggyAffect', 'StunAffect', 'WeakAffect', 'PoisonAffect', 'ExplosionAffect'):
                    require(mob[field] in self.effects, ('Missing status effect', field, ctx))
                for move in self.actions[mob['Name']].values():
                    require(not move['AffectName'] or move['AffectName'] in self.effects, ('Missing effect', move, ctx))
                    require(not move['NextAction'] or move['NextAction'] in self.moves, ('Missing follow-up', move, ctx))
                self.seen.add(mob['Index'])
            stats = mob['Ability']
            for field in ('DefensePower', 'AttackPower', 'ElementPower', 'FireResist', 'WindResist',
                          'ElectronicResist', 'DarknessResist', 'Stability'):
                require(math.isfinite(stats[field]) and stats[field] >= 0, ('Invalid stat', field, ctx))
            require(mob['Level'] > 0 and stats['AttackPower'] + stats['ElementPower'] > 0, ('Inert actor', ctx))
            if uid == drako:
                self.scripted += 1
                continue
            hp = c_float(mob['MaxHP']).value
            hit = physical_hit(self.quests[key]['RecommendLevel'], stats['DefensePower'], self.attack)
            require(0 < hp < 99999999 and 0 < hit and c_float(hp - hit).value < hp,
                    ('No HP loss on unguarded hit or scripted HP on kill target', ctx, hp, hit))
        require(leaders > 0, ('Missing key actor', key))

    def finish(self, apk):
        require(self.stages == self.quests.keys(), 'Campaign start packet coverage is incomplete')
        controllers = prefab_controllers(apk, {r for _, _, _, r in self.bindings})
        errors = Counter()
        for (index, cycle, leader, resource), count in self.bindings.items():
            if (controllers[resource] == 'BossController') != leader:
                errors[index, cycle, 'leader' if leader else 'ordinary', resource] += count
        for cycle in range(1, 7):
            wave = Counter()
            for (i, c, _, resource), n in self.bindings.items():
                if i == 20043 and c == cycle:
                    wave[resource] += n
            print('5-4 cycle', cycle, dict(wave))
            if cycle <= 5:
                require(sum(wave.values()) == 10, ('Incomplete 5-4 wave', cycle))
                if wave['Boss/Nir_Boss_001'] != 1 or sum(n for r, n in wave.items() if r.startswith('Normal/UndeadLion_')) != 9:
                    errors[20043, cycle, 'expected nine regular lions and one Nir'] += 1
        print(f'Inspected {len(self.stages)} stage starts, {sum(self.bindings.values())} actors, '
              f'{len(self.seen)} monster definitions, {len(controllers)} prefabs, {self.seals} seal bindings '
              f'and {self.scripted} scripted Drako appearances.', flush=True)
        for problem, count in errors.items():
            print('ERROR', problem, 'x', count, flush=True)
        require(not errors, ('Invalid campaign combat bindings', len(errors)))


def main(path):
    with ExitStack() as stack:
        host = stack.enter_context(ZipFile(path))
        game = host
        if 'assets/ire-game.apk' in host.NameToInfo:
            game = stack.enter_context(ZipFile(stack.enter_context(host.open('assets/ire-game.apk'))))
        data = stack.enter_context(ZipFile(io.BytesIO(host.read('assets/ire-data.zip'))))
        audit = Audit(data.read)
        campaign_socket.run(path, audit.inspect)
        audit.finish(game)


if __name__ == '__main__':
    main(sys.argv[1])
