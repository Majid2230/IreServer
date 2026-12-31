"""Exercise level-up purchases on temporary saves from two trusted standalone APKs."""
import argparse
from collections import Counter
from multiprocessing import get_context
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_campaign_upgrade import LOGIN, PROFILE, unpack


def check(root, edition):
    source = root / str(edition)
    os.chdir(source)
    sys.path.insert(0, str(source))
    for key in list(os.environ):
        if key.startswith('IRE_'):
            del os.environ[key]
    os.environ.update(IRE_DB_PATH=str(root / 'profile.json'), IRE_DB_DATA_DIR=str(source / 'DB_Data'),
                      IRE_SOLO='1', IRE_EDITION_SOLO='1', IRE_GUILD_RELOAD='1', IRE_LOCAL_SHOP='0')
    from bmnet_handler import db, handle
    from Shop_Handler import budget
    from Shop_Handler.catalog import shop

    def request(pid, expected=0, **fields):
        with db.packet():
            reply = handle(pid, fields, {'udid': PROFILE})
            assert reply['error_code'] == expected, (pid, expected, reply['error_code'])
            return reply

    def totals():
        player = db.get_player(PROFILE)
        items = Counter()
        for slot in player['inventory']:
            items[slot['item_index']] += slot['item_count']
        return (items, dict(player['currency']), player['virtual_shop']['balance_cents'],
                player['character_exp'])

    # At level 65 an existing purchase of IV and a new purchase of V are both
    # in range. This exercises the one-time checks independently of level gates.
    with patch('time.time', return_value=1797343200):
        if edition == 100:
            request(80101, character_name='PackQA', weapon_item_type=1, device_type=2)
            request(80001, **LOGIN)
            with db.packet():
                player = db.get_player(PROFILE)
                player['character_exp'] = shop.get(128052)['start_buy_exp']
                budget.credit(player, 20000)
                db._save()
            request(80803, index=128042)
            assert totals()[0][96565] == 5
            return

        request(80001, **LOGIN)
        before = totals()
        assert before[0][96565] == 5
        request(80803, 907, index=128042)
        assert totals() == before
        request(80803, index=128052)
        db._load()
        after = totals()
        items, currency, credit, xp = before
        items.update({96532: 4, 163220: 3, 163320: 5, 97751: 50, 98762: 30})
        for name, gain in (('gem', 3000), ('bone', 6000), ('mileage', 6000)):
            currency[name] += gain
        assert after == (items, currency, credit - 5999, xp)
        for index in (128042, 128052):
            request(80803, 907, index=index)
            assert totals() == after


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run with assertions enabled')
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for revision, apk in ((100, args.previous), (105, args.candidate)):
            unpack(apk, root / str(revision), revision)
            worker = get_context('spawn').Process(target=check, args=(root, revision))
            worker.start()
            worker.join()
            if worker.exitcode:
                raise SystemExit(f'Edition {revision} shop check failed')
    print('PASS at level 65. Pack IV stayed claimed, existing XP scrolls persisted and Pack V granted its new contents exactly once.')
