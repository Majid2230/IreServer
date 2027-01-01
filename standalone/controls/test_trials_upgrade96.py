"""Compare suspended Challenge fights, wallets and records in two signed APKs."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from io import BytesIO
from zipfile import ZipFile
from test_campaign_upgrade import PROFILE,LOGIN,unpack

def run(path,edition):
    folder=path/str(edition)
    sys.path.insert(0,str(folder))
    os.chdir(folder)
    for key in list(os.environ):
        if key.startswith("IRE_"):del os.environ[key]
    os.environ.update(IRE_DB_PATH=str(folder/'save.json'),IRE_DB_DATA_DIR=str(folder/'DB_Data'),
        IRE_SOLO='1',IRE_EDITION_SOLO='1',IRE_GUILD_RELOAD='1',IRE_LOCAL_SHOP='0',IRE_CAMPAIGN_GRACE_SECONDS='3600')
    from bmnet_handler import db,handle
    from expansion import gauntlet as g
    def call(pid,**kw):
        with db.packet():
            v=handle(pid,kw,{"udid":PROFILE})
            assert v['error_code']==0,(mode,f,pid,v['error_code'])
            return json.loads(json.dumps(v))
    def board(m,tap=0):
        with db.packet():
            p=db.get_player(PROFILE)
            return g.request_board(p,dict(mode=m,tap=tap,seq=p.get("gauntlet",{}).get("seq",0)),0).split("|")
    if edition==95:
        call(80101,character_name='TrialsQA',weapon_item_type=1,device_type=2)
        call(80001,**LOGIN)
        with db.packet():
            p=db.get_player(PROFILE)
            p['quests']['cleared_map']={f"{i}:1":True for i in range(20000,20064)}
            p["inven_index"]=500
        base=deepcopy(db.data)
    cases=0
    for mode,limit in enumerate([5,17,4,12]):
        for f in range(1,limit+1):
            save=path/f'{mode}-{f}.json'
            result=path/f'result-{mode}-{f}.json'
            if edition==95:
                db.data=deepcopy(base)
                board(mode,1)
                with db.packet():
                    s=db.get_player(PROFILE)['gauntlet']
                    run=s[str(mode)]['run']
                    run.update(floor=f,hp=723,flasks=1)
                    run['stage']=g._draw(mode,f,run)
                    s['aura']=mode
                v=board(mode)
                call(80407,quest_index=int(v[9]),quest_level=41+mode)
                save.write_text(json.dumps(db.data))
            else:
                db.data=json.loads(save.read_bytes())
                expected=deepcopy(db.get_player(PROFILE)["quests"]["active"]["start"])
                v=board(mode)
                assert v[41]=="1" and v[40]=="0" and int(v[7])==f
                res=call(80407,quest_index=int(v[9]),quest_level=41+mode)
                assert res==expected
            value=int(v[0])+(870<<31)
            flags=[False]*5+[bool(value&(1<<k)) for k in range(41)]
            reply=call(80403,quest=flags,recovery_use_count=0)
            p=db.get_player(PROFILE)
            payout=[reply[k] for k in ('get_gold','get_exp','reward_gold','reward_exp','get_quest_Items')]
            payout.append(p['currency'])
            payout.extend(board(mode)[4:6])
            if edition==95:result.write_text(json.dumps(payout))
            else:
                assert payout==json.loads(result.read_bytes()),(mode,f,payout)
                assert board(mode)[40]=="0"
                board(mode,2)
                assert board(mode,1)[28]=="1"
            cases+=1
    print("PASS Edition",edition,cases,"saved challenges including actor, wallet, loot, XP, record and milestone checks.")

if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=="--case":
        run(Path(sys.argv[2]),int(sys.argv[3]))
    elif len(sys.argv)==3:
        with tempfile.TemporaryDirectory() as scratch:
            folder=Path(scratch).resolve()
            for i,target in enumerate(sys.argv[1:]):
                with ZipFile(target) as package, ZipFile(BytesIO(package.read("assets/ire-data.zip"))) as data:
                    n=int(data.read("patch/Android/251/0/bundle_version.txt"))
                assert n==95 if i==0 else n in (96,97,98,99,100,101,102,103,104,105,106)
                unpack(Path(target).resolve(),folder/str(n),n)
                subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--case',str(folder),str(n)],check=True)
    else:
        raise SystemExit("Supply trusted Edition 95 and 96, 97, 98, 99, 100, 101, 102, 103, 104, 105 or 106 APKs, in that order.")
