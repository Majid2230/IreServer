"""Validate animation events against the combat tables carried by a signed APK."""
from collections import defaultdict
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"android"))
from animation_events import clips, RIGHT, WRONG, BAD_SOUND
import struct

import UnityPy


def check(ok, *context):
    if not ok:
        raise ValueError(context)


def starts(raw):
    # Pair events by clip. A matching action name elsewhere in the table
    # does not mean the currently active collider actually closes.
    for state, row in clips(raw):
        opened = {}
        enclosing = set()
        windows = defaultdict(int)
        for t, event, name, enabled, *_ in sorted(row, key=lambda x: x[0]):
            if enabled and event == BAD_SOUND:
                raise ValueError("Invalid Witchdoll sound message")
            if event not in ("PlayAction", "StartBodyAction", "EndBodyAction"):
                continue
            if enabled:
                if event == "StartBodyAction":
                    check(name not in opened, state, "Overlap", name)
                    opened[name] = t
                elif event == "PlayAction":
                    enclosing.add(name)
                elif name in opened:
                    check(t > opened.pop(name), state, "Nonpositive window", name)
                    windows[name] += 1
                else:
                    # Dust closes the three Skill 5 Enclose actions together.
                    check(name in enclosing and name=="Dust_EliteBoss_001_Skill_05",
                          state, "No matching start", name)
            yield event, name, enabled
        check(not opened, state, "Unclosed attack", opened)
        if state == -797586429 and (RIGHT in windows or WRONG in windows):
            check((windows[RIGHT],windows[WRONG]) in ((5,0),(0,4)), "Falich tentacles", windows)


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
            for event, name, enabled in calls:
                check(name in table, resource, key, 'Missing event', event, name)
                if event.startswith('End'):
                    continue
                if event == 'StartBodyAction':
                    # MoveController also starts one-shot Enclose actions here.
                    check(table[name]['Type'] in (0, 12), resource, 'Wrong body type', name)
                if enabled:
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
