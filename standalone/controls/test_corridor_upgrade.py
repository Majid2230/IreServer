"""Run both packaged services on throwaway profiles at every shared dungeon grade."""
from collections import Counter
import argparse
import csv
import json
from multiprocessing import get_context
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_campaign_upgrade import PROFILE, LOGIN, unpack, profile


def check(root, edition):
    os.chdir(root)
    source = root / str(edition)
    sys.path.insert(0, str(source))
    sys.dont_write_bytecode = True
    save = root / 'save.json'
    save.unlink(missing_ok=True)
    for name in list(os.environ):
        if name.startswith('IRE_'):
            del os.environ[name]
    os.environ.update(IRE_DB_PATH=str(save), IRE_DB_DATA_DIR=str(source/'DB_Data'),
                      IRE_SOLO='1', IRE_EDITION_SOLO='1', IRE_GUILD_RELOAD='1',
                      IRE_CAMPAIGN_GRACE_SECONDS='3600', IRE_LOCAL_SHOP='0')
    from bmnet_handler import db, handle

    def call(pid, expected=0, **fields):
        with db.packet():
            reply = handle(pid, fields, {'udid': PROFILE})
            assert reply['error_code'] == expected, (pid, expected, reply['error_code'])
        return json.loads(json.dumps(reply))

    with (source/'DB_Data/SystemData_Player.csv').open(encoding='utf-8-sig') as file:
        xp = {int(r['Level']): int(r['Start_Exp']) for r in csv.DictReader(file)}
    with patch('time.time', return_value=1797343200):
        if edition < 106:
            call(80101, character_name='CorridorQA', weapon_item_type=1, device_type=2)
            call(80001, **LOGIN)
            initial = save.read_bytes()
        grades = range(1,24 if len(xp)>=150 else 21)
        if edition<106:
            (root/'grades.txt').write_text(str(grades.stop))
        else:
            grades = range(1,int((root/'grades.txt').read_text()))
        cases = 0
        for route in (215000, 215010, 215020):
            for grade in grades:
                record = root / f'{route}-{grade}.json'
                start = dict(dungeon_index=route, dungeon_lev=grade, buy_type='Gem')
                if edition < 106:
                    save.write_bytes(initial)
                    db._load()
                    with db.packet():
                        player = db.get_player(PROFILE)
                        player['quests']['cleared_map']['20051:1'] = True
                        player['character_exp'] = xp[grade*6 if grade<=20 else 120+(grade-20)*10]
                        db.set_currency(PROFILE, gold=0, gem=100)
                    call(82812, **start)
                    record.write_bytes(save.read_bytes())
                else:
                    save.write_bytes(record.read_bytes())
                    db._load()
                    old = profile(json.loads(save.read_bytes()))
                    before = old['dungeon_state']['session']['start']['dungeonData']
                    assert old['currency']['gem'] == 50
                    from expansion.campaign_repair import receipt_path
                    receipt_path(db,PROFILE).unlink(missing_ok=True)
                    call(80001, **LOGIN)
                    options = call(82810)['dungeon_list']
                    assert next(o for o in options if o['dungeon_index']==route)['dungeon_try_count'] == 0
                    retry = call(82812, **start)
                    assert before == retry['dungeonData']
                    assert db.get_player(PROFILE)['currency']['gem'] == 50
                    assert db.get_player(PROFILE)['gem_gift_70'] == old['gem_gift_70'] == 0
                    boss, = before[-1]['boss_data']
                    expected = Counter()
                    for drop in boss["drop_items"]:
                        expected[drop["item_index"]] += drop["item_count"]
                    if grade >= 21:
                        # The three late grades also recover the paid ordinary Amber and shard rolls.
                        materials = {97012,97017,97022,97027,97112,97117,97122,97127,97200,97201,97202}
                        for room in before:
                            for enemy in room["monster_data"]:
                                for drop in enemy["drop_items"]:
                                    if drop["item_index"] in materials:
                                        expected[drop["item_index"]] += drop["item_count"]
                        if old["dungeon_state"]["session"].get("refined_amber"):
                            expected[97203] += 1
                    packet = dict(dungeon_index=route, dungeon_level=grade, quest=[True]*3)
                    result = call(82814, **packet)
                    won = Counter()
                    for slot in result["get_items_drop"]:
                        won[slot["item_index"]] += slot["get_item_count"]
                    assert won == expected, (route, grade, won, expected)
                    call(82814, 9997, **packet)
                cases += 1
        print(f'Edition {edition} verified {cases} paid Lost Corridor sessions.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run without -O so assertions are enabled')
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        from io import BytesIO
        from zipfile import ZipFile
        with ZipFile(args.previous) as apk, ZipFile(BytesIO(apk.read("assets/ire-data.zip"))) as data:
            previous = int(data.read("patch/Android/251/0/bundle_version.txt"))
        if previous not in (90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105):
            parser.error("Supply an Edition 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104 or 105 APK as the previous release")
        for edition, apk in ((previous, args.previous), (106, args.candidate)):
            unpack(apk, root / str(edition), edition)
            proc = get_context('spawn').Process(target=check, args=(root, edition))
            proc.start()
            proc.join()
            if proc.exitcode:
                raise SystemExit(f'Edition {edition} dungeon checks failed')
        print('Verified saved enemies, drops, single entry costs and one-time victory rewards on all three routes.')
