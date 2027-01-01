"""Run two complete rotations at two character levels using a signed local APK."""
import sys,os,tempfile,io
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch
from copy import deepcopy
from test_campaign_upgrade import PROFILE as uid,LOGIN,unpack
if __name__!="__main__":
    # This check requires a trusted APK passed explicitly on the command line.
    __test__=False
elif len(sys.argv)!=2:
    raise SystemExit("Supply a trusted Edition 96, 97, 98, 99, 100, 101, 102, 103, 104, 105 or 106 APK.")
else:
    with tempfile.TemporaryDirectory() as scratch:
        out=Path(scratch).resolve()
        file=Path(sys.argv[1]).resolve()
        with ZipFile(file) as host,ZipFile(io.BytesIO(host.read("assets/ire-data.zip"))) as files:
            edition=int(files.read("patch/Android/251/0/bundle_version.txt"))
            assert edition in (96,97,98,99,100,101,102,103,104,105,106)
            unpack(file,out,edition)
            for n in files.namelist():
                if n.endswith('.py') and '/' not in n:files.extract(n,out)
        os.chdir(out)
        sys.path.insert(0,str(out))
        for k in list(os.environ):
            if k.startswith('IRE_'):del os.environ[k]
        os.environ.update(IRE_DB_PATH=str(out/'save.json'),IRE_DB_DATA_DIR=str(out/'DB_Data'),
           IRE_SOLO='1',IRE_EDITION_SOLO='1',IRE_GUILD_RELOAD='1',IRE_LOCAL_SHOP='0',IRE_CAMPAIGN_GRACE_SECONDS='3600')
        from bmnet_handler import db
        from ire_server import _run_action
        from expansion import gauntlet as g
        from player_db import _level_starts
        def call(pid,**kw):
            with db.packet():
                reply=_run_action(uid,pid,kw)
                assert reply["error_code"]==0,(pid,reply["error_code"])
                return reply
        def board(mode,tap=0):
            with db.packet():
                p=db.get_player(uid)
                return g.request_board(p,dict(mode=mode,tap=tap,seq=p.get('gauntlet',{}).get('seq',0)),0).split('|')
        call(80101,character_name='Playtest',weapon_item_type=1,device_type=2)
        call(80001,**LOGIN)
        with db.packet():
            p=db.get_player(uid)
            p["quests"]['cleared_map']={f"{i}:1":True for i in range(20000,20064)}
            p['inven_index']=400
        base=deepcopy(db.data)
        for level in (96,150):
            db.data=deepcopy(base)
            with db.packet():
                p=db.get_player(uid)
                p['character_exp']=_level_starts()[level-1]
                p['character_level']=level
            call(80001,**LOGIN)
            tick=g.shop_clock.elapsed()
            with patch.object(g.shop_clock,"elapsed",side_effect=lambda:tick):
                for cycle in range(2):
                    c=deepcopy(db.get_player(uid)["currency"])
                    for mode in range(4):
                        # Read the new board before tapping. Stale taps at the reset are rejected.
                        board(mode)
                        v=board(mode,1)
                        for f in range(1,16):
                            assert int(v[7])==f and v[28]=='1' and v[2]=='1',v
                            call(80407,quest_index=int(v[9]),quest_level=41+mode)
                            tick+=110
                            flags=[False]*5+[bool((int(v[0])+(850<<31))&(1<<j)) for j in range(41)]
                            out1=call(80403,quest=flags,recovery_use_count=0)
                            assert out1['reward_gold']==int(v[25])
                            if f%5==0:db._load()
                            v=board(mode)
                    end=db.get_player(uid)['currency']
                    assert int(v[40])==end['gem']-c["gem"]==5000,(v,end,c)
                    assert end['gold']-c['gold']==5100000,(end,c)
                    print("PASS",file.name,"level",level,"rotation",cycle+1,"60 wins including reloads, +5000 gems, +5100000 gold")
                    tick+=72*3600
