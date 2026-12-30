"""Cross-check Unity scene references against a built direct or ARM64 APK.

Run with Python 3.11+, UnityPy 1.25.2 and the Map.cs used in the build:
    python3 -B controls/check_scenes.py android/<file>.apk baked101/expansion/Map.cs

For a pre-build data check only, add --catalog baked101 to use new bundles
with an existing APK's unchanged Unity scenes. Does not execute the game.
"""
import argparse
import hashlib
from collections import Counter
from contextlib import ExitStack
import csv
import io
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile

import UnityPy


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def unity_file(apk, name):
    key = 'assets/bin/Data/' + name
    if key in apk.NameToInfo:
        return apk.read(key)
    parts = []
    while key + '.split' + str(len(parts)) in apk.NameToInfo:
        parts.append(apk.read(key + '.split' + str(len(parts))))
    require(parts, 'Missing Unity file ' + name)
    return b''.join(parts)


def bundle(read, name, *tables):
    env = UnityPy.load(read(name))
    objects = {o.peek_name(): o for o in env.objects if o.type.name == 'MonoBehaviour'}
    return {t: objects['SystemData_' + t].read_typetree()['data'] for t in tables}


def check_boss_hints(rows, server, mobs, names, cards, world):
    # Match the actual primary target, including the higher-level versions
    # that reuse the first Rift's species in the quest table.
    keys = world | {(i, 1) for i in cards}
    keys.update(k for k, q in rows.items() if q['Boss'] and server[k]['QuestType'] in ('Normal', 'Dungeon'))
    shown = 0
    for key in keys:
        q = rows[key]
        hints = q['RecommendAttack']
        require(hints == server[key]['RecommendAttack'].split(','), ('ATK data mismatch', key))
        require(1 <= len(hints) <= 2 and all(names.get(h) and h != 'NOBODYKNOWS' for h in hints),
                ('ATK label', key, hints))
        actor = mobs[q['Boss']]
        if key[0] in cards and key[0] < 175300:
            actor, = (m for i, m in mobs.items() if m['Resource'] == actor['Resource']
                      and m['Level'] == q['RecommendLevel'] and not 181000 <= i < 183000)
        values = {s.upper()+'ABNORMAL': actor[s+'Resist'] for s in ('Poison', 'Stun', 'Weak', 'Explosion')}
        best = [s for s in values if values[s] == min(values.values())]
        status = [h for h in hints if h.endswith('ABNORMAL')]
        if key == (175502, 1):
            require(hints == ['DARKNESSELEMENTAL', 'ELECTRONICELEMENTAL'], 'The Empty Throne needs both elements')
        else:
            require(status == (best if len(best) == 1 else []), ('Boss status', key, hints, values))
        shown += bool(status)
    print('Checked', len(keys), 'pre-fight ATK labels, including', shown, 'status recommendations.')


def scan(apk, read, scene_map):
    root = 'patch/Android/251/'
    revision = read(root + '0/bundle_version.txt').decode().strip()
    require(revision.isdecimal(), 'Invalid revision')
    def resource(name):
        return read(root + revision + '/' + name)
    data = bundle(resource, 'defaultdata.10birds', 'Quest', 'Monster', 'Item', 'EventFlow', 'PlayerSkill', 'Player')
    combat = bundle(resource, 'gamedata.10birds', 'NPC', 'PlayerAction', 'PlayerAffect', 'MonsterAction', 'MonsterAffect')
    npcs = combat['NPC']
    if int(revision) >= 54:
        # This is the pinned build-132 asset with just the broken event name corrected.
        dual = unity_file(apk, '4e0599212c5ae8f4186de2efd152d341')
        require(hashlib.sha256(dual).hexdigest() ==
                '5df7440d5f93fc73c4b2a5992b2dacb40b222fb6cc7e73251ff29f121d36b507',
                'Review Dual finisher event and timing')
        action, = (a for a in combat['PlayerAction'] if a['Key'] == 'Dual' and a['Name'] == 'Dual_1-3_Finish')
        require(any(a['Name'] == action['AffectName'] and a['AttackRate'] > 0
                    for a in combat['PlayerAffect']), 'Finisher has no matching attack')
        print('Verified Dual finisher start, end and attack binding.')
    names = {r['Keyword']: r['Name'] for r in bundle(resource, 'localize.en', 'Localize_EN')['Localize_EN']}
    npc = {r['Index']: r for r in npcs}
    require(len(npc) == len(npcs), 'Duplicate NPC key')
    items = {r['Index']: r for r in data['Item']}
    mobs = {r['Index']: r for r in data['Monster']}
    players = {r['Level'] for r in data['Player']}
    skills = {r['Type'] for r in data['PlayerSkill']}
    flows = {r['Index']: r['NextFlowIndex'] for r in data['EventFlow']}
    rows = {(r['Index'], r['QuestLevel']): r for r in data['Quest']}
    csv_rows = csv.DictReader(io.StringIO(read('DB_Data/SystemData_Quest.csv').decode('utf-8-sig')))
    server = {(int(r['Index']), int(r['QuestLevel'])): r for r in csv_rows}
    require(len(rows) == len(data['Quest']) and rows.keys() == server.keys(), 'Client/server quest keys differ')
    aliases = {int(k): v for k, v in re.findall(r'case "(\d+)": return "(\d+)";', scene_map.read_text())}

    manager = UnityPy.load(unity_file(apk, 'globalgamemanagers'))
    settings, = (o for o in manager.objects if o.type.name == 'BuildSettings')
    scenes = [Path(s).stem for s in settings.read_typetree()['scenes']]
    resources, = (o for o in manager.objects if o.type.name == 'ResourceManager')
    paths = {k.casefold(): v for k, v in resources.read_typetree()['m_Container']}
    if int(revision) >= 61:
        import check_monster_actions
        check_monster_actions.scan(lambda filename: unity_file(apk, filename), resources,
                                   paths, data['Monster'], combat)
    def check_asset(path):
        entry = paths[path.casefold()]
        require(entry['m_PathID'] != 0, ('Null resource', path))
        if entry['m_FileID']:
            file = 'assets/bin/Data/' + resources.assets_file.externals[entry['m_FileID'] - 1].path
            require(file in apk.NameToInfo or file + '.split0' in apk.NameToInfo, ('Missing resource', path, file))

    # Resolve every active card against the build list, including reused arenas.
    cards = {c['Index'] for c in bundle(resource, 'crack.10birds', 'Crack')['Crack']}
    world = {(r['Index'], r['BossGrade']) for r in bundle(resource, 'worldboss.10birds', 'WorldBoss')['WorldBoss']}
    floors = bundle(resource, 'despair.10birds', 'Despair')['Despair']
    bridge = {(r['QuestIndex'], r['QuestLevel']) for r in floors}
    if int(revision) >= 81:
        mines = bundle(resource, 'expedition.10birds', 'Expedition')['Expedition']
        fields=('RequireLevel','RewardAmount','PlayTime','UpgradeGold','UpgradeGem')
        exp_csv = list(csv.DictReader(io.StringIO(read('DB_Data/SystemData_Expedition.csv').decode('utf-8-sig'))))
        for idx,old in [(185010,20),(185020,19),(185030,17)]:
            cap=old+6 if int(revision)>=92 else old
            amounts={r['Grade']:tuple(int(r[k]) for k in fields) for r in mines if r['Index']==idx}
            paid={int(r['Grade']):tuple(int(r[k]) for k in fields) for r in exp_csv if int(r['Index'])==idx}
            require(amounts==paid and set(paid)==set(range(1,cap+1)), ('Facility preview and payout differ',idx))
            print('Checked',cap,'facility grades against the service for',idx)
        if int(revision)>=92:
            require(players==set(range(1,151)), 'Player levels')
            levels=list(csv.DictReader(io.StringIO(read('DB_Data/SystemData_Player.csv').decode('utf-8-sig'))))
            for hero,line in zip(data['Player'],levels,strict=True):
                for k in ('Level','Max_HP','Max_ST','Max_ST_Recover','Start_Exp','End_Exp'):
                    require(hero[k]==int(line[k]),('Player preview mismatch',k,line['Level']))
            for g in (21,22,23):
                for group in (215000,215010,215020):
                    for n in (1,2,3):
                        key=(group+n,g)
                        q=rows[key]
                        require(q['DropItems']==list(map(int,server[key]['DropItems'].split(','))),('Dungeon preview',key))
                        require(q['Monsters']==list(map(int,server[key]['Monsters'].split(','))),('Dungeon roster',key))
                        for m in q['Monsters']:
                            if m: require(names[str(m)]==names[str(mobs[m]['Localize'])],('Dungeon name',m))
            print('Checked 150 player rows and 27 dungeon rosters, names and rewards.')
        require(len(floors)==len(bridge)==250, 'Missing Bridge floor')
        for card in floors:
            key = card['QuestIndex'],card['QuestLevel']
            q = rows[key]
            for field in ('RecommendAttack','RecommendDefense'):
                tips = card[field]
                require(tips==q[field]==server[key][field].split(','),('Bridge guide mismatch',key,field))
                require(1<=len(tips)<=2 and all(names.get(s) for s in tips),('Bridge labels',key,field))
            require(q['Monsters']==card['Monsters'] and q['EXP']==card['RewardEXP'] and
                    q['Gold']==card['RewardGold'],('Bridge preview mismatch',key))
        print('Checked all 250 Bridge guide cards against the Quest bundle and service.')
    dungeon = bundle(resource, 'dungeon.10birds', 'Dungeon')['Dungeon']
    headers = {d['Index'] for d in dungeon}
    require(world == {k for k, r in rows.items() if r['QuestType'] == 5}, 'World boss keys differ')
    require(bridge == {k for k, r in rows.items() if r['QuestType'] == 11}, 'Bridge keys differ')
    require(all((i, 1) in rows for i in cards), 'Rift card missing quest')
    if int(revision) >= 99:
        check_boss_hints(rows, server, mobs, names, cards, world)
    require(all((i, 1) in rows for d in dungeon for i in d['QuestIndex']), 'Dungeon room missing quest')
    campaign = {k for k, r in rows.items() if r['QuestType'] in (0, 2, 8)}
    require(campaign == {(20000, 1)} | {(i, n) for i in range(20001, 20064) for n in range(1, 7)},
            'Missing campaign stage or cycle')
    for key, row in rows.items():
        index, level = key
        # Episodes are local conversations. Dungeon headers route to rooms.
        # Some old rift quest rows are unused and have no live card.
        if row['QuestType'] != 1 and index not in headers and (row['QuestType'] != 3 or index in cards):
            require(aliases.get(index, str(index)) in scenes, ('Missing scene', key))
        if key in campaign and row['PrevIndex']:
            require((row['PrevIndex'], row['PrevLevel']) in campaign, ('Missing prerequisite', key))
        actors = set(row['Monsters'] + [row['Boss']])
        actors.update(int(x) for x in server[key]['Monsters'].split(',') if x)
        for i in actors - {0}:
            check_asset('monster/' + mobs[i]['Resource'])
        require(all(i in items for i in row['DropItems'] if i), ('Missing drop', key))
        require(all(row[b] == -1 or row[b] in skills for b in ('CompanionBuff', 'CorruptBuff')),
                ('Missing companion skill', key))
        event = row['EventFlow']
        visited = set()
        while event:
            require(event in flows and event not in visited, ('Invalid event chain', key, event))
            visited.add(event)
            event = flows[event]

    manifest = json.loads(read('DB_Data/Android251_Spawners.json'))['levels']
    require(len(manifest) == len(scenes) == 246, 'Incomplete Android 251 scene list')
    scripts = UnityPy.load(unity_file(apk, 'globalgamemanagers.assets'))
    types = {o.path_id: o.read().m_ClassName for o in scripts.objects if o.type.name == 'MonoScript'}
    count = Counter()
    missing = []
    for n, (build, key, spawners) in enumerate(manifest):
        require((build, key) == (n, scenes[n]), ('Scene order changed', n))
        scene = UnityPy.load(unity_file(apk, 'level' + str(n)))
        objects = {o.path_id: o for o in scene.objects}
        for oid, script, uid, active, *_ in spawners:
            raw = objects[oid].get_raw_data()
            bank, sid, length = struct.unpack_from('<iqI', raw, 16)
            pos = (32 + length + 3) & ~3
            require(bank == 1 and types[sid] == script and raw[pos+4:pos+40] == uid.encode(),
                    ('Scene spawner mismatch', key, oid, script))
            count[script] += 1
            if not active or script not in ('ActorSpawner', 'NPCSpawner'):
                continue
            # These two components read a local array, independently of the
            # quest packet. NG+5 uses slot five, like RiftDeck.SceneStep.
            size, *slots = struct.unpack_from('<6i', raw, len(raw) - 24)
            require(size == 5, ('Unexpected scene array', key, oid))
            for cycle in range(1, 7):
                target = slots[min(cycle, 5) - 1]
                if not target:
                    continue
                if script == 'ActorSpawner':
                    check_asset('monster/' + mobs[target]['Resource'])
                    continue
                print(f'Scene {key}, cycle {cycle}, NPC {target}')
                if target not in npc:
                    missing.append((key, cycle, target))
                    continue
                ally = npc[target]
                require(names.get(str(target)) and ally['Level'] in players and ally['Buff'] in skills,
                        ('NPC name, level or buff missing', key, target))
                # NPCSpawner.Init reads every entry returned by GetNPCItems.
                slots_and_types = (('Weapon', 0), ('Head', 100), ('Upper', 101), ('Lower', 102),
                                   ('Gloves', 103), ('Boots', 104), ('Ring', 201),
                                   ('Necklace', 200), ('Bracelet', 202))
                for slot, expected in slots_and_types:
                    item = items.get(ally[slot])
                    require(item and item['Type'] == expected, ('Invalid Morgan slot', key, slot))
                    if expected < 200:
                        part = 'Gauntlet' if slot == 'Weapon' else slot
                        check_asset('player/parts/' + part + '/' + item['Prefab'])
                        for material in ('Texture', 'Normal'):
                            check_asset('player/parts/textures/' + item[material])
                check_asset('player/gauntlet/comrade')

    require(count['NPCSpawner'] == 3 and count['ActorSpawner'] == 1, 'Missing scripted ally')
    print(f'Revision {revision}. Checked {len(scenes)} serialized scenes, {sum(count.values())} spawner bindings, '
          f'{len(rows)} quest entries, {len(campaign)} campaign stages across cycles, {len(cards)} Rift cards, '
          f'{len(world)} world boss grades and {len(bridge)} Bridge floors across leagues.')
    require(not missing, ('Missing scene NPCs in gamedata.10birds', missing))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('scene_map', type=Path)
    parser.add_argument('--catalog', type=Path, help='Use a candidate baked tree in place of the embedded data')
    args = parser.parse_args()
    with ExitStack() as stack:
        host = stack.enter_context(ZipFile(args.apk))
        game = host
        if 'assets/ire-game.apk' in host.NameToInfo:
            guest = stack.enter_context(host.open('assets/ire-game.apk'))
            game = stack.enter_context(ZipFile(guest))
        if args.catalog:
            print('Testing external catalog', args.catalog)
            read = lambda name: (args.catalog / name).read_bytes()
        else:
            data = stack.enter_context(ZipFile(io.BytesIO(host.read('assets/ire-data.zip'))))
            read = data.read
        scan(game, read, args.scene_map)


if __name__ == '__main__':
    main()
