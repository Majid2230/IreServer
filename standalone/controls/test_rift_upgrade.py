"""Resume paid Rifts across the upgrade from 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104 or 105 to 106 and check all World Boss grades and Bridge floors."""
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


def check(root, edition, previous):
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
    with (source/'DB_Data/SystemData_Item.csv').open(encoding='utf-8-sig') as f:
        shards = {int(r['Index']):(r['Rarity'],int(r['Grade'])) for r in csv.DictReader(f)
                  if r['Category']=='Shard'}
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

    # Compare actual packets and player deltas with the previous release.
    prior = root / 'battle-receipts.json'
    receipts = {} if edition < 106 else json.loads(prior.read_text())
    def record(key, ratio, pid, **fields):
        before = account()['character_exp'], account()['currency']['gold']
        result = call(pid, **fields)
        values = [result[k] for k in ('reward_exp','get_exp','reward_gold','get_gold')]
        assert result['remain_exp'] == account()['character_exp'] == before[0]+sum(values[:2])
        assert result['remain_gold'] == account()['currency']['gold'] == before[1]+sum(values[2:])
        if edition < 106:
            receipts[key] = values
        elif str(key).startswith('176080-'):
            # Bounties use their own reward schedule. This fixture is level 1
            # without an event or subquest. Check both skill bonuses separately.
            from expansion.balance87 import HUNTS
            xp,gold = HUNTS[int(key.split('-')[1])-1][-2:]
            assert values == [xp*2, (xp*23*30//10000)*2, gold*4, (gold*19*30//10000)*4], (key,values)
            if key=='176080-12':
                assert receipts[key][::2]==([150000,500000] if previous >= 97 else [65000,280000])
                assert values[::2]==[150000,500000]
            else:
                assert values == receipts[key]
        else:
            assert values == receipts[key], (key, ratio, receipts[key], values)
        return result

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
        resumed = fresh = missed = multi = 0
        for card,depth in cards.items():
            req = dict(crack_index=card,crack_level=1)
            path = root / f'{card}.json'
            expected = (3,5,8,14,17,25)[depth-1]
            if edition < 106:
                reload(initial)
                call(82005,crack_index=card,is_gem=True)
                with patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count",return_value=3):
                    call(82009,**req)
                path.write_bytes(save.read_bytes())
                record(str(card),1,82015,items_drop=[],recovery_use_count=0,
                       add_reward_exp=23,add_reward_gold=19,add_reward_item=100)
                continue

            def finish(picks, force_bonus):
                before = totals(account()['inventory'])
                # Exercise the last successful and first unsuccessful 5% roll on each card.
                # Leave ordinary rewards and independent equipment rolls intact.
                from expansion import rifts
                def draw(scale):
                    return (4 if force_bonus else 5) if scale==100 else scale-1
                with patch.object(rifts, 'randrange', side_effect=draw) as rolls:
                    result = record(str(card),(2,2,3,4,4,4)[depth-1],82015,items_drop=picks,
                                    recovery_use_count=0,add_reward_exp=23,add_reward_gold=19,add_reward_item=100)
                    assert sum(c.args==(100,) for c in rolls.call_args_list)==1
                gained = totals(result['get_items_drop'])+totals(result['get_quest_Items'])
                offerings = sum(gained[i] for i in (97600,97601,97602))
                assert offerings == int(force_bonus) + int(175600 <= card <= 175602)
                assert not {97600,97601,97602}.intersection(totals(result['get_items_drop']))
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
            # Restore the saved claim marker on a fresh test installation.
            from expansion.campaign_repair import receipt_path
            receipt_path(db,PROFILE).unlink(missing_ok=True)
            call(80001,**LOGIN)
            start=call(82009,**req)
            assert start['boss_data']==old_start['boss_data']
            assert account()['currency']['gem']==old['currency']['gem']
            assert account()['gem_gift_70']==old['gem_gift_70']==0
            assert account()['cracks']['active']['sn']==old['cracks']['active']['sn']
            assert account()['battle']['expires']==old['battle']['expires']
            saved=[i for b in start['boss_data'] for i in b['drop_items']]
            loot=totals(saved)
            assert 96200 not in loot
            assert finish(saved, True)==loot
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
                assert finish([], False)==totals(items)
                missed+=len(items)
            else:
                assert finish(items, False)==totals(items)
            fresh+=1
        if edition < 106:
            print(f'Edition {edition} prepared 50 paid Rift saves.')
        else:
            assert multi==6 and resumed==fresh==50
            print(f'PASS {resumed} paid Rift resumes with Klaus offerings, {fresh} new wins without bonus rolls landing, '
                  f'{multi} multi-actor rooms and {missed} missed pickups recovered. '
                  'No duplicate grants, lost charges or save resets.')

        from QuestsHandlers.quests_bosscrack_handler import _ensure_worldboss_state
        from expansion import rifts
        with (source/'DB_Data/SystemData_WorldBoss.csv').open(encoding='utf-8-sig') as f:
            grades = [(int(r['Index']), int(r['BossGrade'])) for r in csv.DictReader(f)]
        assert len(set(grades)) == len(grades) == 197
        tokens = [token for _,token in rifts.KLAUS]
        for ix,(boss,grade) in enumerate(grades):
            reload(initial)
            with db.packet():
                state = _ensure_worldboss_state(PROFILE,boss)
                state.update(grade=grade,top=grade)
                db.set_currency(PROFILE,bone=20000)
            start = call(82704,boss_index=boss,boss_grade=grade)
            picks = [i for actor in start['boss_data'] for i in actor['drop_items']]
            assert not set(totals(picks)).intersection(tokens)
            pending = save.read_bytes()
            if boss==176080:
                # A paid hunt from the previous APK keeps its original pickups.
                # The skill shard comes from the version accepting victory.
                path = root/f'hunt-{grade}.json'
                if edition < 106:
                    path.write_bytes(pending)
                else:
                    reload(path.read_bytes())
                    locked = account()['currency']['bone']
                    old_start = account()['world_bosses'][str(boss)]['start']
                    resumed_hunt = call(82704,boss_index=boss,boss_grade=grade)
                    assert account()['currency']['bone']==locked
                    assert resumed_hunt['boss_data']==old_start['boss_data']
                    picks = [i for actor in resumed_hunt['boss_data'] for i in actor['drop_items']]
                    pending = save.read_bytes()
            for n in (4,5):
                reload(pending)
                before = totals(account()['inventory'])
                with patch.object(rifts,'randrange',return_value=n) as roll, \
                        patch.object(rifts,'choice',side_effect=lambda pool:pool[ix%3]):
                    win = record(f'{boss}-{grade}',2,82710,items_drop=picks,
                                 add_reward_item=23,add_reward_gold=19)
                    roll.assert_called_once_with(100)
                bonus = totals(win['get_quest_Items'])
                if edition==106:
                    awarded = {k:v for k,v in bonus.items() if k in shards}
                    assert sum(awarded.values()) == int(boss==176080 and grade>=5), (boss,grade,awarded)
                    if awarded:
                        allowed = {('Normal',20)}
                        if grade <= 10: allowed.add(('Normal',15))
                        if grade >= 9: allowed.add(('Normal',25))
                        if grade >= 11: allowed.add(('Normal',30))
                        if grade == 12: allowed.add(('OtherWorldly',30))
                        assert shards[next(iter(awarded))] in allowed
                if edition==106 and boss==176080:
                    band,step=divmod(grade-1,3)
                    assert bonus[97200+band]==(5 if grade==12 else (2,3,2,1)[band]+step)
                    if grade==12:
                        assert bonus[97755]==10 and bonus[97756]==5 and bonus[96200]>=30
                        posts=[r for r in account()['posts'] if r['title']=='The First Hunter']
                        assert len(posts)==2 and posts[0]['gem']==1000
                        assert posts[1]['items']==[dict(item_index=97756,item_count=50)]
                assert [bonus[i] for i in tokens] == [int(n==4 and j==ix%3) for j in range(3)]
                assert totals(win['get_items_drop']) == totals(picks)
                assert totals(win['total_remain_items'],'get_item_count') == totals(picks)+bonus
                call(82710,9997,items_drop=picks)
                db._load()
                assert totals(account()['inventory']) == before+totals(picks)+bonus
        # The same guide is read by the info button and the active floor.
        # Exercise every actual floor and check its clear packet, including
        # boss floors, Corrupt opponents, and a duplicate result after saving.
        for league in range(1, 6):
            for index in range(270001, 270051):
                reload(initial)
                with db.packet():
                    account()['quests']['cleared_map']['20032:1']=True
                    account()['despair']=dict(league=league,floor=index-270001,points=1,
                                               tries=0,resets=0,day=1797343200//86400)
                call(83103,despair_index=index,despair_lev=league)
                fields = dict(despair_index=index,despair_level=league,clear_rank=1,
                              add_reward_exp=23,add_reward_gold=19)
                win = record(f'bridge-{index}-{league}',2,83105,**fields)
                call(83105,9997,**fields)
                db._load()
                assert account()['character_exp']==win['remain_exp']
                assert account()['currency']['gold']==win['remain_gold']
                assert account()['despair']['floor']==index-270000
        if edition < 106:
            assert len(receipts)==497
            prior.write_text(json.dumps(receipts))
        else:
            print('Checked 50 Rift, 197 World Boss and 250 Bridge receipts. Verified 12 paid bounty resumes, skill shard eligibility, grade 12 loot and mail.')
            print(f'PASS {len(grades)} grades across {len(set(b for b,_ in grades))} World Bosses. '
                  'Confirmed both bonus outcomes, unchanged pickups and one payment per victory.')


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
            proc = get_context('spawn').Process(target=check, args=(root, edition, previous))
            proc.start()
            proc.join()
            if proc.exitcode:
                raise SystemExit(f'Edition {edition} Rift checks failed')
