"""Resume all paid Rift fights across the Edition 64 to 65 Android update."""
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

    with (source/'DB_Data/SystemData_Crack.csv').open(encoding='utf-8-sig') as f:
        cards = {int(r['Index']):int(r['Difficulty']) for r in csv.DictReader(f)}
    assert len(cards)==50
    def totals(items, field='item_count'):
        counts = Counter()
        for item in items:
            counts[item['item_index']] += item[field]
        return counts

    def account():
        return db.get_player(PROFILE)

    def reload(data):
        save.write_bytes(data)
        db._load()

    with patch('time.time',return_value=1797343200):
        call(80101,character_name='RiftQA',weapon_item_type=1,device_type=2)
        call(80001,**LOGIN)
        with db.packet():
            account()['quests']['cleared_map'].update({
                '20001:1':True, '20025:2':True, '20032:2':True,
                '20035:6':True, '20063:6':True})
            db.set_currency(PROFILE,gem=20000)
            db.add_item(PROFILE,96200,998)
        initial = save.read_bytes()
        resumed = fresh = missed = loose = multi = 0
        for card,depth in cards.items():
            req = dict(crack_index=card,crack_level=1)
            path = root / f'{card}.json'
            expected = (3,5,8,14,17,25)[depth-1]
            if edition == 64:
                reload(initial)
                call(82005,crack_index=card,is_gem=True)
                # Prefer legacy loose shards so the transition cannot double-pay.
                def favor_shard(entries):
                    entries.sort(key=lambda i: i!=96200)
                with patch("random.shuffle",side_effect=favor_shard), \
                        patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count",return_value=3):
                    call(82009,**req)
                path.write_bytes(save.read_bytes())
                continue

            def finish(picks):
                before = totals(account()['inventory'])
                result = call(82015,items_drop=picks,recovery_use_count=0,add_reward_item=100)
                gained = totals(result['get_items_drop'])+totals(result['get_quest_Items'])
                assert [i['item_count'] for i in result['get_quest_Items'] if i['item_index']==96200]==[expected]
                assert gained[96200]==expected
                assert gained==totals(result['total_remain_items'],'get_item_count')
                assert totals(account()['inventory'])==before+gained
                call(82015,9997,items_drop=picks)
                db._load()
                assert totals(account()['inventory'])==before+gained
                return totals(result['get_items_drop'])

            reload(path.read_bytes())
            old=profile(json.loads(path.read_bytes()))
            old_start=old['cracks']['active']['start']
            call(80001,**LOGIN)
            start=call(82009,**req)
            assert start['boss_data']==old_start['boss_data']
            assert account()['currency']['gem']==old['currency']['gem']
            assert account()['cracks']['active']['sn']==old['cracks']['active']['sn']
            assert account()['battle']['expires']==old['battle']['expires']
            saved=[i for b in start['boss_data'] for i in b['drop_items']]
            loot=totals(saved)
            if loot.pop(96200,0):loose+=1
            assert finish(saved)==loot
            resumed+=1
            reload(initial)
            call(82005,crack_index=card,is_gem=True)
            start=call(82009,**req)
            actors=start['boss_data']
            assert all(1<=len(b['drop_items'])<=3 for b in actors)
            items=[i for b in actors for i in b['drop_items']]
            assert 96200 not in totals(items)
            call(82015,306,items_drop=[dict(item_index=96200,item_count=expected)])
            if len(actors)>1:
                multi+=1
                assert finish([])==totals(items)
                missed+=len(items)
            else:
                assert finish(items)==totals(items)
            fresh+=1
        if edition==64:
            print('Edition 64 prepared 50 paid Rift saves.')
        else:
            assert multi==6 and resumed==fresh==50 and loose>0
            print(f'PASS {resumed} paid Rift resumes, {loose} with old loose shards, {fresh} new wins, '
                  f'{multi} multi-actor rooms and {missed} missed pickups recovered. '
                  'No duplicate grants, lost charges or save resets.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run without -O so assertions are enabled')
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for edition, apk in ((64, args.previous), (65, args.candidate)):
            unpack(apk, root / str(edition), edition)
            proc = get_context('spawn').Process(target=check, args=(root, edition))
            proc.start()
            proc.join()
            if proc.exitcode:
                raise SystemExit(f'Edition {edition} Rift checks failed')
