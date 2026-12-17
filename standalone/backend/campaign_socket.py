"""Use actual packaged logic in an isolated process. Report simulated victories."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import urllib.parse
import tempfile
import csv
import io
import json
import runpy
import shutil
import sys
from http.client import HTTPConnection

root = Path(__file__).resolve().parent
import ire_offline
wire = runpy.run_path(str(root.parent/'src/crypto_utils.py'))


def play(session, inspect_stage=None):
    files = Path(session)
    endpoint = urllib.parse.urlsplit(ire_offline.start(str(files)))
    headers = {'Content-Type':'application/x-www-form-urlencoded'}
    def call(pid, **packet):
        body = json.dumps(dict(pid=pid,packet=json.dumps(packet))).encode()
        request = urllib.parse.urlencode({'payload':wire['aes_encode_urlsafe'](body)}).encode()
        conn = HTTPConnection(endpoint.hostname, endpoint.port, timeout=15)
        try:
            conn.request('POST',endpoint.path+'/patch/',request,headers)
            response = conn.getresponse()
            assert response.status == 200
            if cookie := response.getheader('Set-Cookie'):
                headers['Cookie'] = cookie.split(';',1)[0]
            encrypted = response.read().decode()
        finally:
            conn.close()
        envelope = json.loads(wire['aes_decode_urlsafe'](encrypted))
        assert envelope['pid'] == pid+1
        reply = json.loads(envelope['packet'])
        assert reply['error_code'] == 0,(pid,packet,reply['error_code'])
        return reply

    profile = 'campaign-first-play'
    login = call(10001, device_uid=profile, version_string='2.5.1',os_type_I0_A1=1)
    assert login['first_time']
    assert call(80001,android_uid=profile,device_type=2)['character_sn']==0
    call(80101,character_name='Pilgrim', weapon_item_type=1,device_type=2)
    with ZipFile(files/'ire-data.zip') as data:
        def rows(name):
            return csv.DictReader(io.StringIO(data.read(f'DB_Data/SystemData_{name}.csv').decode('utf-8-sig')))
        quests = {(int(r['Index']),int(r['QuestLevel'])):r for r in rows('Quest')}
        stages = {k for k,r in quests.items() if r['QuestType'] in ('Normal','Storyquest','Prologue')}
        assert len(stages)==379
        monsters = {int(row['Index']) for row in rows('Monster')}
        maps = json.loads(data.read('DB_Data/QuestIndex_Spawners.json'))
        spawns = {int(i):sorted(s['guid'] for s in group if s['type']=='Monster') for zone in maps.values() for i,group in zone.items()}
    cleared = set()
    for index, level in sorted(stages, key=lambda key:(key[1],key[0])):
        prerequisite = int(quests[index,level]['PrevIndex']), int(quests[index,level]['PrevLevel'])
        if prerequisite[0]:
            assert prerequisite in cleared,(index,level,prerequisite)
        stage = call(80407,quest_index=index,quest_level=level)
        entities = stage['monster_data']
        assert all(m['uid'] and m['index'] in monsters for m in entities)
        assert sorted(m['uid'] for m in entities) == spawns[index]
        if inspect_stage:
            inspect_stage(index, level, stage)
        # Match the Unity recorder's single stack per item ID. Keep the
        # delayed boss pickup path active by reporting only Forge materials.
        collected = Counter()
        for entity in entities:
            for item in entity['drop_items']:
                if item['item_type'] in (301,302) or item['item_index'] == 97200:
                    collected[item['item_index']] += item['item_count']
        report = [dict(item_index=i, item_count=n) for i,n in collected.items()]
        result = call(80403,quest=[True,True,True,False,False],items_drop=report)
        paid = Counter()
        for item in result['get_items_drop']:
            if item['item_type'] in (301,302) or item['item_index'] == 97200:
                paid[item['item_index']] += item['item_count']
        assert paid == collected, (index,level,paid,collected)
        assert (result['quest_index'],result['quest_level'],result['is_new_clear']) == (index,level,True)
        cleared.add((index,level))
        if len(cleared)%63==1:
            history = call(80409)['quest_info']
            wins = {(q['quest_index'],r['quest_level']) for q in history for r in q['clear_rank_info']}
            assert wins == cleared
            print('campaign',len(cleared),'completed. Current level',level,flush=True)
    assert len(cleared)==379
    print('Verified 379 simulated stage starts, spawns, victories, and saved clear ranks.',flush=True)


def run(apk_path=None, inspect_stage=None):
    with tempfile.TemporaryDirectory(dir=root) as session:
        if apk_path:
            with ZipFile(apk_path) as apk:
                (Path(session)/'ire-data.zip').write_bytes(apk.read('assets/ire-data.zip'))
        else:
            shutil.copy(root/'release/ire-data.zip',session)
        play(session, inspect_stage)


if __name__=='__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else None)
