"""End-to-end private app startup, isolated fresh player and process restart."""
import concurrent.futures
from http.client import HTTPConnection
from pathlib import Path
import json
import socket
import time
from unittest.mock import patch
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / 'release/ire-data.zip'


def simulate(files, reset):
    import ire_offline
    files = Path(files)
    # The expected game codec is imported independently of the packaged one.
    import runpy
    wire = runpy.run_path(str(ROOT.parent / 'src' / 'crypto_utils.py'))
    # Another process on the fixed port must fail closed, without publishing
    # any URL, creating a character, sending data, or choosing a remote service.
    with socket.socket() as reserved:
        reserved.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        reserved.bind(('127.0.0.1',18749))
        reserved.listen(1)
        try:
            ire_offline.start(str(files))
        except OSError:
            assert not ire_offline.status()
        else:
            raise AssertionError('Port conflict did not fail closed')
    base = ire_offline.start(str(files))
    assert base == ire_offline.start(str(files)) and ire_offline.status()
    from player_db import inventory_slot_table
    assert len(inventory_slot_table()) == 100
    endpoint = urllib.parse.urlsplit(base)
    prior = files / 'previous-token'
    if not reset:
        assert prior.read_text() != endpoint.path
    assert endpoint.hostname == '127.0.0.1' and endpoint.port == 18749 and len(endpoint.path) >= 33
    token = endpoint.path
    connection_cookie = {}
    profile = 'c46548b818eb47c7a0ff81a6eb4c1ee5'
    save = files / 'ire-solo/players.json'

    def request(route, body=None, *, headers=None, status=200, prefix=token, method=None):
        conn = HTTPConnection(endpoint.hostname, endpoint.port, timeout=15)
        try:
            conn.request(method or ('POST' if body is not None else 'GET'), prefix + route, body, headers or {})
            response = conn.getresponse()
            result = response.read()
            assert response.status == status, (route, response.status, status)
            if cookie := response.getheader('Set-Cookie'):
                connection_cookie['Cookie'] = cookie.split(';', 1)[0]
            return result
        finally:
            conn.close()

    for path in ('/admin/players', '/admin', '/', '/local-budget', '/local-shop', '/healthz',
                 '/patch/Android/251/0/../../ire_server.py', '/patch/Android/251/0/players.json'):
        request(path, status=404)
    if not reset:
        request('/service/serviceCheck', prefix=prior.read_text(), status=404)
    else:
        prior.write_text(token)
    request('/service/serviceCheck', prefix='', status=404)
    request('/service/serviceCheck', prefix='/wrong', status=404)
    request('/service/serviceCheck', headers={'Host':'localhost'}, status=404)
    request('/service/serviceCheck', headers={'Origin':'http://example.com'}, status=404)
    request('/patch/', b'', headers={'Content-Length':str(1024*1024+1)}, status=413)
    assert request('/service/serviceCheck') == b'0'
    assert request('/svr_info/Android/svr_2.5.1.txt') == (base+'/patch/').encode()
    assert not reset or not save.exists()
    revision = request('/patch/Android/251/bundle_version.txt').decode()
    root = '/patch/Android/251/' + revision + '/'
    with ZipFile(files/'ire-data.zip') as archive:
        items = {name.split('/')[-1]:archive.read(name) for name in archive.namelist()
                 if name.startswith(root[1:])}
    assert len(items) == 20
    for locale in 'kr de es fr it pt br ru th vn cs ct jp'.split():
        items['localize.'+locale] = items['localize.fallback']
    del items['localize.fallback']
    def bundle(name):
        assert request(root+name) == items[name]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(bundle, items))
    assert request(root+'defaultdata.10birds', method='HEAD') == b''
    assert request(root+'defaultdata.10birds', headers={'Range':'bytes=0-7'}, status=206) == b'UnityFS\0'
    request('/patch/', b'payload=?',status=400)
    def send(pid, error=0, **kwargs):
        body = json.dumps({'pid':pid, 'packet':json.dumps(kwargs)}).encode()
        payload = urllib.parse.urlencode({'payload':wire['aes_encode_urlsafe'](body)}).encode()
        raw = request('/patch/', payload, headers={'Content-Type':'application/x-www-form-urlencoded', **connection_cookie})
        outer = json.loads(wire['aes_decode_urlsafe'](raw.decode()))
        assert outer['pid'] == pid+1
        action = json.loads(outer['packet'])
        if error is not None:
            assert action['error_code'] == error,(pid, action['error_code'], error)
        return action
    def journal(tap=0, status=200):
        req = {'pid':91542,'packet':{'profile': profile,'character':10000,'tap':tap}}
        return request('/patch/',json.dumps(req).encode(),status=status).decode().split('|')
    login = send(10001, device_uid=profile, version_string='2.5.1', os_type_I0_A1=1)
    assert login['file_url'] == base+'/patch/' and login['first_time'] == reset
    handshake = send(80001, android_uid=profile, device_type=2)
    assert handshake['character_sn'] == login['character_sn']
    if reset:
        result = send(80101, character_name='Raven', weapon_item_type=3, device_type=2)
        assert result['quest_index'] == 20000
        assert journal()[2] == '$40.00 banked / +$40 in 24h 00m'
        for tap in (1,2):
            journal(tap,400)
        for level in (20000,20001):
            assert send(80407,quest_index=level,quest_level=1)['monster_data']
            assert send(80403,quest=[True, True, True, False, False])['is_new_clear']
            send(80403,9997)
        before = send(80103, device_type=2)['character_data']['character_gem']
        for _ in range(3):
            send(80803,index=125130)
        def purchase(_):
            return send(80803,error=None,index=125130, price=0, virtual_cents=0, unlimited=True)['error_code']
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(purchase,(0,1))) == [0,901]
        assert send(80103, device_type=2)['character_data']['character_gem'] == before + 4400
    camp=send(82507)
    assert camp['event_status']==1 and 0<=camp['event_type']<14 and 0<=camp['ire_theme']<6
    assert -1<=camp['ire_other']<6 and camp['ire_theme']!=camp['ire_other']
    assert 0<camp['event_remind_sec']<=86400
    event_record=files/'festival-proof.json'
    selection=[camp['event_type'],camp['ire_theme'],camp['ire_other']]
    if reset:event_record.write_text(json.dumps(selection))
    else:assert json.loads(event_record.read_text())==selection
    assert send(80103, device_type=2)['character_data']['character_name']=='Raven'
    assert all(slot['item_index'] != 3150000 for slot in send(80203)['inven_data'])
    assert {row['quest_index'] for row in send(80409)['quest_info']} >= {20000,20001}
    def board(pid, status=200, **extra):
        fields = {'profile':profile, 'character':10000, **extra}
        body = json.dumps({'pid':pid, 'packet':fields}).encode()
        return request('/patch/', body, status=status).decode().split('|')
    board(91525,410,tap=-1,seq=0)
    board(91546,410,action=-1)
    for mode in range(4):
        reply=board(91541,mode=mode,tap=0,seq=0)
        assert len(reply)==42 and int(reply[1])==mode and 0 < int(reply[21]) <= 259200 and int(reply[38]) == 1
    # A new character cannot reforge an unobtained Mythical item.
    board(91547,400,serial=999999,action=-1,revision=0,mask=0)
    send(83101)
    assert journal()[2].startswith('$0.04 banked / +$40 in ')
    before = save.read_bytes()
    send(80803,901,index=125160)
    send(80803,901,index=127500)
    assert before == save.read_bytes()
    assert json.loads(before)['players'][profile]['virtual_shop']['balance_cents'] == 4
    if not reset:
        day = int(time.time()) // 86400
        with patch('time.time',return_value=(day-1)*86400):
            assert journal()[2].startswith('$0.04 banked / +$40 in ')
        with patch('time.time',return_value=(day+4)*86400):
            assert journal()[2]=='$0.04 banked / +$40 in 24h 00m'
            send(80803,901,index=125105)
            assert journal()[2]=='$0.04 banked / +$40 in 24h 00m'
    print('PASS', 'new' if reset else 'reopened', 'revision',revision, len(items), 'bundle routes, campaign, read-only journal, banked credit and saved game')


def run(f):
    assert __debug__
    with tempfile.TemporaryDirectory(dir=ROOT) as sandbox:
        shutil.copyfile(f, Path(sandbox, 'ire-data.zip'))
        for mode in ('new','reopen'):
            subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), mode, sandbox], cwd=sandbox, check=True)
    print('PASS isolated cold starts, no external server or existing save')


if __name__ == '__main__':
    if len(sys.argv) == 3:
        simulate(sys.argv[2], sys.argv[1]=='new')
    else:
        run(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
