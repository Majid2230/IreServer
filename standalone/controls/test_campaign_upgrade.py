"""Exercise 51–56 to 57, 57 to 58 and later campaign upgrades with temporary, synthetic player profiles.

    python3 -B controls/test_campaign_upgrade.py previous.apk candidate.apk

Use trusted release APKs. This executes each embedded Python service in a fresh
process. It simulates campaign results and does not launch Unity or use a device.
Only the Python 3.11+ standard library is needed.
"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import io
import json
import multiprocessing
import os
from pathlib import Path
import random
import sys
import tempfile
from unittest.mock import patch
from types import SimpleNamespace
from zipfile import ZipFile


PROFILE = 'campaign-upgrade-test'
MONSTER_FIXES = {(i, c) for i in (20019, 20022, 20034, 20043, 20046, 20049, 20053)
                 for c in range(1, 6)} | {(20005, 1), (20005, 2)}
LEADER_FIXES = {(20044, 3), (20044, 4), (20050, 6)}
LOGIN = dict(device_type=2, android_uid=PROFILE)


def unpack(apk, path, revision):
    with ZipFile(apk) as host:
        payload = host.read('assets/ire-data.zip')
    with ZipFile(io.BytesIO(payload)) as data:
        actual = data.read('patch/Android/251/0/bundle_version.txt').decode().strip()
        if actual != str(revision):
            raise ValueError(f'Expected Edition {revision}, found {actual} in {apk.name}')
        for name in data.namelist():
            if name.startswith(('DB_Data/', 'inventorydata/', 'DaungenFiles/',
                                'WorldUtilities/', 'QuestsHandlers/', 'Shop_Handler/', 'expansion/')) \
                    or name in ('player_db.py', 'bmnet_handler.py'):
                if not (path / name).resolve().is_relative_to(path):
                    raise ValueError(f'Invalid archive entry {name}')
                data.extract(name, path)


def profile(save):
    return save['players'][PROFILE]


def signature(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


# Edition 58 upgrades first-clear packages for all seven NG+5 finales.
# Saved pickup IDs, character state and ordinary rewards must still match.
FINALES = (20005, 20014, 20025, 20039, 20050, 20057, 20063)


def check_chapter(index, revision, before, after, result):
    def totals(rows, field="item_count"):
        amounts = Counter()
        for row in rows:
            amounts[row["item_index"]] += row[field]
        return amounts

    prize = totals(result["get_first_clear_item"])
    pos = FINALES.index(index)
    if index == 20063:
        from expansion.world_rules import RIFT_WEAPONS, RIFT_ARMOR
        expected = Counter({97203: 30 if revision>=67 else 15}) if revision >= 58 else Counter()
        for pool in (RIFT_WEAPONS, RIFT_ARMOR):
            selected = set(prize).intersection(pool)
            assert len(selected) == (2 if revision>=67 else 1)
            for code in selected:expected[code] = 1
    else:
        box = (163020, 163120, 163220, 163320, 163020, 163120)[pos]
        if revision >= 58:
            count = (12, 14, 17, 20, 23, 26)[pos]
            expected = Counter({box + 5: (1, 1, 1, 3, 2, 2)[pos], 97027: count, 97127: count})
        else:
            count = (10, 12, 15, 17, 20, 7)[pos]
            shard = 97027 if pos == 5 else 97022
            expected = Counter({box: 3 if pos == 3 else 1, shard: count, shard + 100: count})
    if revision>=67 and index!=20063:expected.update(dict(expected))
    assert prize == expected, (index, revision, prize, expected)
    gains = totals(result["get_items_drop"] + result["get_quest_Items"]) + expected
    assert totals(result["total_remain_items"], "get_item_count") == gains
    assert totals(after["inventory"]) == totals(before["inventory"]) + gains
    current = {s["inven_sn"]: s for s in after["inventory"]}
    assert len(current) == len(after["inventory"])
    assert after["next_inven_sn"] > max(current)
    for saved in before["inventory"]:
        kept = current[saved["inven_sn"]]
        assert kept["item_count"] >= saved["item_count"]
        assert dict(kept, item_count=saved["item_count"]) == saved
    # Compare every other field across the two processes. Both bonus items
    # and merged stacks can legitimately change the number of used slots.
    root, packet = deepcopy(after), deepcopy(result)
    for key in ("inventory", "next_inven_sn"):
        del root[key]
    for key in ("get_first_clear_item", "total_remain_items"):
        del packet[key]
    return root, packet


def setup_case(base, index, level, kind):
    # Preserve history in earlier cycles, including the same stage on a lower difficulty.
    save = deepcopy(base)
    quests = profile(save)['quests']
    for cycle in range(1, level + 1):
        for prev in range(20000 if cycle == 1 else 20001, index if cycle == level else 20064):
            key = f'{prev}:{cycle}'
            quests['cleared_map'][key] = True
            quests['best_rank'].setdefault(str(prev), {})[str(cycle)] = 2
            quests['clear_count'][key] = 1
    if kind == 'replay':
        key = f'{index}:{level}'
        quests['cleared_map'][key] = True
        quests['best_rank'].setdefault(str(index), {})[str(level)] = 2
        quests['clear_count'][key] = 2
        quests['try_count'][key] = 4
    return save


def validate_actors(index, level, start, points, monsters, upgraded):
    actors = {m['uid']: m['index'] for m in start['monster_data']}
    assert len(actors) == len(start['monster_data']) and actors.keys() == points.keys()
    bosses = 0
    for uid, actor in actors.items():
        point = points[uid]
        leader = point['name'].startswith('[Boss]') or point['parent'].startswith('KeyMother')
        resource = monsters.by_index[actor]['resource']
        boss = not resource.startswith('Normal/')
        bosses += int(boss)
        if upgraded:
            assert leader == boss, (point['name'], resource)
            if index == 20043 and level <= 5:
                expected = 'Boss/Nir_Boss_001' if leader else 'Normal/UndeadLion_Normal_001'
                assert resource == expected, (point['name'], resource)
            if index == 20049 and level <= 5:
                electronic = 'Electronic' in (point['name'] if leader else point['parent'])
                assert resource.endswith('_002' if electronic else '_001'), (point['name'], resource)
    assert (bosses > 3) == (not upgraded and (index, level) in MONSTER_FIXES), bosses
    if index == 20043 and level <= 5:
        assert len(actors) == 10 and bosses == (1 if upgraded else 10)
    return actors


def pickups(packet):
    earned = Counter()
    for node in packet['item_data'] + packet['monster_data']:
        for item in node['drop_items']:
            earned[item['item_index']] += item['item_count']
    return earned


def run(root, revision, previous):
    os.chdir(root)
    source = root / str(revision)
    sys.path.insert(0, str(source))
    sys.dont_write_bytecode = True
    save_path = root / 'test-profile.json'
    save_path.unlink(missing_ok=True)
    for name in list(os.environ):
        if name.startswith('IRE_'):
            del os.environ[name]
    os.environ.update(IRE_DB_PATH=str(save_path), IRE_DB_DATA_DIR=str(source / 'DB_Data'),
                      IRE_SOLO='1', IRE_EDITION_SOLO='1', IRE_GUILD_RELOAD='1',
                      IRE_CAMPAIGN_GRACE_SECONDS='3600', IRE_LOCAL_SHOP='0')
    from bmnet_handler import db, handle
    from QuestsHandlers import scene_index
    from QuestsHandlers.quests_handler import monsters

    assert Path(db.path) == save_path
    upgraded = revision != previous
    if upgraded:
        from QuestsHandlers.campaign_roles import FIRST_CYCLE_VARIANTS
        assert set(FIRST_CYCLE_VARIANTS) == {20029, 20030, 20031, 20038, 20042, 20048, 20051,
                                             20052, 20054, 20056, 20058, 20059, 20060}
    points = {k: {p['guid']: p for p in v if p['type'] == 'Monster'}
              for k, v in scene_index.levels().items()}
    counts = Counter()

    def call(pid, error=0, **packet):
        with db.packet():
            response = handle(pid, packet, {'udid': PROFILE})
            assert response['error_code'] == error, (pid, error, response['error_code'])
        counts[pid] += 1
        return json.loads(json.dumps(response))

    def restore(save):
        save_path.write_text(json.dumps(save))
        db._load()

    def saved():
        return json.loads(save_path.read_bytes())

    def check(index, level, kind):
        key = f'{index}:{level}'
        req = dict(quest_index=index, quest_level=level)
        case = root / f'{index}-{level}-{kind}.json'
        if revision >= 70:
            # Each scenario restores a different snapshot of the same named
            # fixture and represents its own fresh installation.
            from expansion.campaign_repair import receipt_path
            receipt_path(db, PROFILE).unlink(missing_ok=True)
        restore(setup_case(base, index, level, kind))
        random.seed(index * 10 + level)
        # 54 added a separate random stream for petrified merchants. Match
        # both streams for fresh starts, then change both for the resume check.
        if 54 <= revision < 58:
            from QuestsHandlers.scavenging import _rng as chest_rng
            chest_rng.seed(1000000 + index * 10 + level)
        if kind == 'retry':
            assert call(80407, **req)['is_first_try']
            call(80405, **req)
        fresh = call(80407, **req)
        assert fresh['is_first_try'] == (kind == 'first')
        actors = validate_actors(index, level, fresh, points[str(index)], monsters, revision >= 52)
        if kind == 'retry':
            call(80221, use_type=305, trade_type=1)
        attempt = saved()
        q = profile(attempt)['quests']
        assert q['try_count'][key] == {'first': 1, 'retry': 2, 'replay': 5}[kind]
        assert q['active']['start'] == fresh
        if not upgraded:
            case.write_bytes(save_path.read_bytes())
        original = json.loads(case.read_bytes())
        expected = deepcopy(original)
        # The full saved state may change only in the IDs bound to existing spawn points.
        cached = profile(expected)['quests']['active']['start']
        # Old attempts retain their original level variants, loot and timer.
        # Only the Edition 51 role repairs apply to an in-flight encounter.
        variants = FIRST_CYCLE_VARIANTS.get(index, {}) if upgraded and previous < 53 and level == 1 else {}
        changed = False
        replaced = set()
        for mob in cached['monster_data']:
            actor = actors[mob['uid']]
            if variants:
                old_actor = mob['index']
                assert actor == variants.get(old_actor, old_actor)
                if actor != old_actor:
                    replaced.add(old_actor)
                    assert monsters.by_index[actor]['resource'] == monsters.by_index[old_actor]['resource']
                    if kind == 'first':
                        counts['changed_slots'] += 1
            if revision>=67 and previous<67 and level==6 and 20001<=index<20063:
                assert 184000+(index-20000)*10 <= actor <=184004+(index-20000)*10
                assert mob['index'] in monsters.by_index and mob['index'] != actor
                continue
            changed |= mob['index'] != actor
            mob['index'] = actor
        assert replaced == set(variants)
        assert changed == (bool(variants) or
                           (upgraded and previous == 51 and (index, level) in MONSTER_FIXES | LEADER_FIXES))
        if upgraded and previous < 54:
            # The new roll can only replace gear on a freshly generated chest.
            # Compare every other field including enemy drops and saved RNG results.
            from QuestsHandlers.quests_handler import _items_index
            from QuestsHandlers.scavenging import resources
            new_boxes = fresh['item_data']
            assert len(cached['item_data']) == len(new_boxes)
            for old, new in zip(cached['item_data'], new_boxes):
                if old == new:
                    continue
                a, = old['drop_items']
                b, = new['drop_items']
                assert old['spawner_type'] == new['spawner_type'] == 0
                assert _items_index.info(a['item_index'])['category'] in ('Weapon', 'Armor')
                assert b['item_index'] in resources(level) and a['item_count'] == b['item_count'] == 1
                assert b['item_type'] in (300, 301, 302) and b['inven_sn'] == 0
                old['drop_items'] = new['drop_items']
            profile(expected)['quests']['active']['loot'] = {str(k):v for k,v in pickups(cached).items()}
        if revision >= 58:
            # Edition 58 changed fresh pickups, but in-flight attempts below
            # must still use every byte of the previous start and its budget.
            from expansion.world_rules import SEALS
            from QuestsHandlers.quests_handler import quests
            assert q['active']['loot'] == {str(k): v for k, v in pickups(fresh).items()}
            assert len(fresh['item_data']) == len(cached['item_data'])
            for box in fresh['item_data']:
                ore, = box['drop_items']
                assert (ore['item_index'], ore['item_count']) == (96499 + level, 1)
            new_drop = q['active'].get('boss_drop')
            if new_drop:
                codes=new_drop if isinstance(new_drop,list) else [new_drop]
                assert len(set(codes))==(2 if revision>=67 and level==6 else 1)
                assert all(code in quests.get_exact(index, level)['drop_items'] for code in codes)
            physical = []
            shards = amber = weapons = 0
            eligible = 0
            for mob in fresh['monster_data']:
                point = points[str(index)][mob['uid']]
                ordinary = not (point['name'].startswith('[Boss]') or point['parent'].startswith('KeyMother'))
                if revision >= 59 and ordinary and 20001 <= index <= 20062 and index not in SEALS:
                    eligible += 1
                    assert len(mob['drop_items']) <= (2 if revision >= 60 else 1)
                    for drop in mob['drop_items']:
                        assert drop['item_count'] == 1
                        if revision >= 60 and drop['item_index'] == 97200:
                            assert drop['item_type'] == 300
                            amber += 1
                            continue
                        if revision >= 60 and drop['item_type'] in range(7):
                            assert drop['item_index'] in quests.get_exact(index, level)['drop_items']
                            weapons += 1
                            continue
                        assert drop['item_type'] in (301, 302)
                        assert drop['item_index'] in (97002, 97007, 97012, 97017, 97102, 97107, 97112, 97117)
                        shards += 1
                else:
                    physical.extend(item['item_index'] for item in mob['drop_items'])
            assert amber <= 1 and weapons <= 1
            assert (1 <= shards <= min(4, eligible)) if eligible else (shards == 0)
            assert sorted(physical) == ([] if index in SEALS or not new_drop else sorted(codes))
        else:
            assert expected == attempt, 'Unexpected change in fresh start or pickup budget'

        # Resume and finish the OLD roll including its exact IDs and budget.
        if upgraded:
            expected = deepcopy(original)
            if changed and not variants:
                for mob in profile(expected)['quests']['active']['start']['monster_data']:
                    mob['index'] = actors[mob['uid']]
        resume_start = profile(expected)['quests']['active']['start']
        # Use different randomness so a regenerated roll cannot silently pass as a resume.
        random.seed(index + level)
        if 54 <= revision < 58:
            chest_rng.seed(index + level)
        # Exercise the actual first launch over a previous APK before
        # checking the historical receipt on a separate, already migrated save.
        migrating = previous < 69 <= revision
        if migrating:
            restore(original)
            before = profile(original)
            def inventory(p):
                counts = Counter()
                for slot in p['inventory']:
                    counts[slot['item_index']] += slot['item_count']
                return counts
            def history(p):
                return {k:v for k,v in p['quests']['cleared_map'].items() if not k.endswith(':6')}
            assert 'campaign_repair_69' not in before
            call(80001, **LOGIN)
            now = profile(saved())
            assert inventory(now) == inventory(before) + Counter({97202: 6})
            assert now['quests']['cleared_map'] == history(before)
            assert now['currency'] == (dict(before['currency'],gem=before['currency']['gem']+1000)
                                       if revision >= 70 else before['currency'])
            if revision >= 70:
                assert now['gem_gift_70']==1000
            record = now['campaign_repair_69']
            assert record['rift_access'] == sum(bit for i,bit in ((20035,1),(20063,2))
                                               if before['quests']['cleared_map'].get(str(i)+':6'))
            db._load()
            call(80001, **LOGIN)
            again = profile(saved())
            assert inventory(again) == inventory(now) and again['campaign_repair_69'] == record
            assert again['currency']==now['currency']
            if level == 6:
                assert not again['quests']['active'] and not again.get('battle')
                assert record['previous']['active']['start'] == resume_start
                call(80403, error=9997, items_drop=[])
                if index != 20001:
                    call(80407, error=403, **req)
                assert call(80407, quest_index=20001, quest_level=6)['is_first_try']
            else:
                assert call(80407, **req) == resume_start
            counts['migrations'] += 1

        for login in (False, True):
            target = deepcopy(expected)
            prior = deepcopy(original)
            if migrating:
                # A later suspension on this build must survive another login,
                # including every NG+5 stage, exactly as it did before.
                for snapshot in (target, prior):
                    profile(snapshot)['campaign_repair_69'] = {'amber':6,'rift_access':0}
            if revision >= 70:
                receipt_path(db,PROFILE).unlink(missing_ok=True)
            restore(prior)
            if login:
                call(80001, **LOGIN)
                if previous >= 70:
                    # Already on the banked-shop build. The save and paid attempt
                    # must survive logins without a new replay, gift or credit.
                    assert profile(saved())['gem_gift_70'] == profile(prior)['gem_gift_70']
                    assert profile(saved())['virtual_shop'] == profile(prior)['virtual_shop']
                    call(80001, **LOGIN)
                elif revision >= 70:
                    q = profile(target)
                    assert 'virtual_shop' not in q and 'gem_gift_70' not in q
                    q['gem_gift_70'] = 1000
                    q['currency']['gem'] += 1000
                    q['virtual_shop'] = dict(balance_cents=4000,next_credit=186400)
                    call(80001, **LOGIN)
                    assert profile(saved())['currency']==q['currency']
                p = profile(target)
                if kind == 'retry':
                    active = p['quests']['active']
                    assert active.pop('revives_used') == 1
                    active.pop('revive_potions')
                    p['battle']['revived_before_resume'] = True
            for _ in range(2):
                assert call(80407, **req) == resume_start, 'Resume packet mismatch'
                assert saved() == target, 'Saved player changed on resume'
                db._load()

        earned = pickups(profile(original)['quests']['active']['start'])
        items = [dict(item_index=i, item_count=n) for i, n in earned.items()]
        if items:
            inflated = [dict(items[0], item_count=items[0]['item_count'] + 1)]
            call(80403, error=306, items_drop=inflated)
            assert saved() == target, 'Rejected pickup consumed the attempt'
        random.seed(index + level)
        # Edition 62 introduced independent quality rolls for newly awarded
        # weapons. Replay the same quality stream in the two isolated services
        # so we can compare the entire receipt and save, including these rolls.
        def finish():
            return call(80403, items_drop=items, quest=[True] * 3, isdamage=False,
                      recovery_use_count=0, revive_use_count=0)
        if revision >= 62 and previous >= 62:
            from expansion import honing
            quality = random.Random(index * 10 + level)
            with patch.object(honing, 'random', SimpleNamespace(SystemRandom=lambda: quality)):
                result = finish()
        else:
            result = finish()
        assert result['clear_rank'] == (2 if kind == 'retry' or index == 20000 else 1)
        assert result['is_new_clear'] == (kind != 'replay')
        assert (result['quest_index'], result['quest_level']) == (index, level)
        # Seal victories award the saved roll once. It is never a client pickup.
        saved_boss = profile(original)['quests']['active'].get('boss_drop')
        if saved_boss:
            codes=saved_boss if isinstance(saved_boss,list) else [saved_boss]
            assert len(codes)==len(set(codes))==(2 if previous>=67 and level==6 else 1)
            if previous>=58 and index in SEALS:
                # A guard can independently drop one of the same codes.
                earned.update(codes)
            else:
                assert all(earned.get(code,0)>0 for code in codes)
        # A boss and a guard can roll the same item. Those are separate
        # equipment instances and must each count exactly once.
        granted = Counter()
        for item in result['get_items_drop']:
            granted[item['item_index']] += item['item_count']
        assert granted == earned, (granted, earned)
        final = saved()
        player = profile(final)
        assert not player['quests']['active'] and not player.get('battle')
        assert player['quests']['clear_count'][key] == (3 if kind == 'replay' else 1)
        call(80403, error=9997, **req)
        assert saved() == final, 'Duplicate payout changed the save'
        if previous < 70 <= revision:
            assert player.pop('gem_gift_70') == 1000
            assert player.pop('virtual_shop') == dict(balance_cents=4000,next_credit=186400)
            player['currency']['gem'] -= 1000
        if migrating:
            assert player.pop('campaign_repair_69') == {'amber':6,'rift_access':0}
        if revision >= 81 and previous < 81:
            # Check the exact scale for all four client fields, then remove
            # only the increase before hashing against the older result.
            from bisect import bisect_right
            from player_db import _level_starts
            starts = _level_starts()
            rate = 4 if level == 6 else 3 if level == 5 else 2
            assert result['remain_gold'] == player['currency']['gold']
            assert result['remain_exp'] == player['character_exp']
            assert player['character_level'] == bisect_right(starts,player['character_exp'])
            for currency in ('gold', 'exp'):
                delta = 0
                for prefix in ('reward_', 'get_'):
                    field = prefix + currency
                    assert result[field] % rate == 0
                    result[field] //= rate
                    delta += result[field] * (rate-1)
                result['remain_' + currency] -= delta
                if currency == 'gold':
                    player['currency']['gold'] -= delta
                else:
                    player['character_exp'] -= delta
                    player['character_level'] = bisect_right(starts,player['character_exp'])
        if revision >= 62 and previous < 62:
            # Compare the old savings and all unchanged rewards byte-for-byte
            # after verifying and undoing only the two intentional differences.
            gold = 0
            for field in ("reward_gold","get_gold"):
                assert result[field] % 2 == 0
                result[field] //= 2
                gold += result[field]
            assert result["remain_gold"] == player["currency"]["gold"]
            result["remain_gold"] -= gold
            player["currency"]["gold"] -= gold
            from WorldUtilities import item_handler
            from expansion import forge_slot
            old = {s["inven_sn"] for s in profile(original)["inventory"]}
            fields = forge_slot._HONES
            fresh = {}
            for slot in player["inventory"]:
                if slot["inven_sn"] in old:
                    continue
                info = item_handler._item_master(slot["item_index"])
                if info["Category"] != "Weapon" or not info["BonusReset"]:
                    continue
                limits = slot.pop("hone_caps")
                assert limits == list(forge_slot.caps(info))
                roll = slot.pop("bonus_roll")
                assert set(roll) == set(fields)
                for key, limit in zip(fields, limits):
                    assert roll[key] in {min(max(0,limit-1),(n*limit+50)//100) for n in range(60,81)}
                fresh[slot["inven_sn"]] = (roll, limits)
            for slot in result["total_remain_items"]:
                if slot["inven_sn"] in fresh:
                    roll, limits = fresh[slot["inven_sn"]]
                    for key, limit in zip(fields, limits):
                        assert slot[key] == roll[key]
                        slot[key] = limit
            assert set(fresh) <= {s["inven_sn"] for s in result["total_remain_items"]}
        if previous >= 57 and index in FINALES and level == 6 and kind != 'replay':
            state, packet = check_chapter(index, revision, profile(original), player, result)
            outcome = signature([dict(final, players={PROFILE: state}), packet])
        else:
            outcome = signature([final, result])
        if not upgraded:
            case.with_suffix('.sha256').write_text(outcome)
        assert outcome == case.with_suffix('.sha256').read_text(), 'Reward or completed save changed'
        if index == 20000:
            assert call(80407, quest_index=20001, quest_level=1)['is_first_try']
        counts['cases'] += 1

    with patch('time.time', return_value=1797343200), patch('time.monotonic',return_value=100000):
        initial = root / 'initial.json'
        if not upgraded:
            call(80101, character_name='CampaignQA', weapon_item_type=1, device_type=2)
            call(80001, **LOGIN)
            initial.write_bytes(save_path.read_bytes())
        base = json.loads(initial.read_bytes())
        for index in range(20000, 20064):
            for level in range(1, 2 if index == 20000 else 7):
                for kind in (('first',) if index == 20000 else ('first', 'retry', 'replay')):
                    try:
                        check(index, level, kind)
                    except Exception as exc:
                        raise AssertionError((revision, index, level, kind, str(exc))) from exc
    assert counts['cases'] == 1135
    if previous < 69 <= revision:
        assert counts['migrations'] == counts['cases']
        print("Checked 1,135 first logins including 189 NG+5 restarts and repeat logins.", flush=True)
    assert counts['changed_slots'] == (118 if upgraded and previous < 53 else 0)
    print(f"Edition {revision} passed {counts['cases']} scenarios, {counts[80407]} start requests.",
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run without -O so assertions are enabled')
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        with ZipFile(args.previous) as host, ZipFile(io.BytesIO(host.read('assets/ire-data.zip'))) as data:
            previous = int(data.read('patch/Android/251/0/bundle_version.txt'))
        if previous not in (51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105):
            raise ValueError('Use a previous APK with data revision 51 through 81, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104 or 105')
        unpack(args.previous, root / str(previous), previous)
        with ZipFile(args.candidate) as host, ZipFile(io.BytesIO(host.read('assets/ire-data.zip'))) as data:
            target = int(data.read('patch/Android/251/0/bundle_version.txt'))
        if target != max(previous + 1, 57) and (previous, target) not in ((81, 87), (81, 86), (58, 60), (68, 70), (68, 71), (69, 71), (68, 72), (69, 72), (70, 72), (68, 73), (69, 73), (70, 73), (71, 73), (68, 74), (69, 74), (70, 74), (71, 74), (72, 74), (68, 75), (69, 75), (70, 75), (71, 75), (72, 75), (73, 75), (68, 76), (69, 76), (70, 76), (71, 76), (72, 76), (73, 76), (74, 76), (68, 77), (69, 77), (70, 77), (71, 77), (72, 77), (73, 77), (74, 77), (75, 77), (68, 78), (69, 78), (70, 78), (71, 78), (72, 78), (73, 78), (74, 78), (75, 78), (76, 78), (68, 79), (69, 79), (70, 79), (71, 79), (72, 79), (73, 79), (74, 79), (75, 79), (76, 79), (77, 79), (68, 80), (69, 80), (70, 80), (71, 80), (72, 80), (73, 80), (74, 80), (75, 80), (76, 80), (77, 80), (78, 80), (68, 81), (69, 81), (70, 81), (71, 81), (72, 81), (73, 81), (74, 81), (75, 81), (76, 81), (77, 81), (78, 81), (79, 81), (90, 92), (92, 94), (94, 97), (95, 97), (97, 99), (97, 100), (98, 100), (97, 101), (98, 101), (99, 101), (97, 102), (98, 102), (99, 102), (100, 102), (97, 103), (98, 103), (99, 103), (100, 103), (101, 103), (97, 104), (98, 104), (99, 104), (100, 104), (101, 104), (102, 104), (97, 105), (98, 105), (99, 105), (100, 105), (101, 105), (102, 105), (103, 105), (97, 106), (98, 106), (99, 106), (100, 106), (101, 106), (102, 106), (103, 106), (104, 106)):
            raise ValueError(f'Unsupported campaign upgrade test from {previous} to {target}')
        unpack(args.candidate, root / str(target), target)
        for revision in (previous, target):
            worker = multiprocessing.get_context('spawn').Process(target=run, args=(root, revision, previous))
            worker.start()
            worker.join()
            if worker.exitcode:
                raise SystemExit(f'Edition {revision} checks failed')
    print(f'Verified Edition {previous} saved starts against {target} for the prologue and 63 stages in all six cycles.')


if __name__ == '__main__':
    main()
