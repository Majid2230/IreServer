"""Validate animation events against the combat tables carried by a signed APK."""
from collections import defaultdict
import re
import struct

import UnityPy


def check(ok, *context):
    if not ok:
        raise ValueError(context)


def starts(raw):
    # Build 132 serializes MecanimEventData with aligned Unity strings.
    for token in (b'PlayAction', b'StartBodyAction', b'EndBodyAction'):
        pattern = struct.pack('<I', len(token)) + token
        for match in re.finditer(re.escape(pattern), raw):
            offset = (match.end() + 3) & ~3
            _, kind, _, _, size = struct.unpack_from('<fiiii', raw, offset)
            check(kind == 3 and 0 < size < 160, 'Event layout', token, offset)
            name = raw[offset + 20:offset + 20 + size].decode('utf8')
            yield token.decode('ascii'), name


def scan(load, resources, paths, monsters, combat):
    def objects(path):
        return {o.path_id: o for o in UnityPy.load(load(path)).objects}

    scripts = objects('globalgamemanagers.assets')
    classes = {k: o.read().m_ClassName for k, o in scripts.items() if o.type.name == 'MonoScript'}
    actions = defaultdict(dict)
    effects = {a['Name']: a for a in combat['MonsterAffect']}
    check(len(effects) == len(combat['MonsterAffect']), 'Duplicate effects')
    for a in combat['MonsterAction']:
        key, name = a['Key'], a['Name']
        check(name not in actions[key], 'Duplicate action', key, name)
        actions[key][name] = a
    for key, rows in actions.items():
        for a in rows.values():
            check(not a['NextAction'] or a['NextAction'] in rows, key, 'Follow-up', a['Name'])
            check(not a['AffectName'] or a['AffectName'] in effects, key, 'Affect', a['Name'])

    groups = defaultdict(lambda: defaultdict(list))
    for m in monsters:
        if m['Resource']:
            groups[m['Resource']][m['Name']].append(m)
    profiles = events = checked = 0
    for resource, actors in sorted(groups.items()):
        ref = paths['monster/' + resource.casefold()]
        file = resources.assets_file.externals[ref['m_FileID'] - 1].path
        prefab = objects(file)
        root = prefab[ref['m_PathID']]

        def components(obj):
            for _, pointer in obj.read_typetree()['m_Component']:
                c = prefab[pointer['m_PathID']]
                if c.type.name == 'MonoBehaviour':
                    raw = c.get_raw_data()
                    bank, script = struct.unpack_from('<iq', raw, 16)
                    if raw[12] and bank == 1:
                        yield classes[script], raw
                else:
                    yield c.type.name, None

        (controller, raw), = [(n, b) for n, b in components(root) if b is not None and n.endswith('Controller')]
        if controller in ('PlunderController', 'ActorController', 'FairyController'):
            continue
        check(controller in ('BossController', 'MonsterController'), resource, controller)
        size, = struct.unpack_from('<i', raw, 32)
        bank, pid = struct.unpack_from('<iq', raw, 36 + ((size + 3) & ~3))
        check(0 < bank <= len(root.assets_file.externals) and pid, resource, 'Event reference')
        stream = objects(root.assets_file.externals[bank - 1].path)[pid].get_raw_data()
        check(classes[struct.unpack_from('<q', stream, 20)[0]] == 'MecanimEventData', resource)
        calls = list(starts(stream))
        anchors = set()
        for obj in prefab.values():
            if obj.type.name == 'GameObject':
                kinds = {name for name, _ in components(obj)}
                if 'Projectile' in kinds and any(t.endswith('Collider') for t in kinds):
                    anchors.add(obj.peek_name())
        for key, variants in actors.items():
            # Bridge player doubles resolve their weapon in PlayerActionMgr.
            if key == 'Corrupt':
                continue
            table = actions[key]
            profiles += 1
            pending = []
            for event, name in calls:
                check(name in table, resource, key, 'Missing event', event, name)
                if event.startswith('End'):
                    continue
                if event == 'StartBodyAction':
                    # MoveController also starts one-shot Enclose actions here.
                    check(table[name]['Type'] in (0, 12), resource, 'Wrong body type', name)
                pending.append(name)
                events += 1
            seen, hits = set(), []
            while pending:
                name = pending.pop()
                if name in seen:
                    continue
                seen.add(name)
                a = table[name]
                if a['NextAction']:
                    pending.append(a['NextAction'])
                # Aker's two simultaneous buff cues are attached to a particle
                # dummy. Do not treat them as strikes with a contact volume.
                if key == 'Aker' and a['ProjectileName'] == 'Center' and name in (
                        'Aker_Boss_001_Skill_04_1', 'Aker_Boss_001_Skill_04_2'):
                    continue
                check(a['ProjectileName'] in anchors, resource, key, name, a['ProjectileName'])
                f = effects.get(a['AffectName'])
                if a['Target'] == 2 and f and f['Type'] == 0:
                    hits.append(f)
            for m in variants:
                power = m['Ability']
                physical = power['AttackPower']
                elemental = power['ElementPower'] if m['ElementType'] >= 0 else 0
                check(any(physical * f['AttackRate'] + elemental * f['ElementRate'] > 0 for f in hits),
                      'No direct damage before mitigation', resource, key, m['Index'])
                checked += 1
    check(profiles >= 118 and events >= 2752, 'Missing native combat profiles', profiles, events)
    print(f'Checked {profiles} native combat profiles, {events} animation starts and {checked} monster records.')
