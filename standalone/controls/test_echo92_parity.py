"""Check identical rewards on two copies of each paid save from the signed package."""
import csv,json,os,random,sys,tempfile
from pathlib import Path
from collections import Counter
from copy import deepcopy
from unittest.mock import patch
from test_campaign_upgrade import PROFILE as uid,LOGIN,unpack

with tempfile.TemporaryDirectory() as scratch:
    out=Path(scratch).resolve()
    unpack(Path(sys.argv[1]).resolve(),out,106)
    from zipfile import ZipFile
    import io
    with ZipFile(Path(sys.argv[1]).resolve()) as apk,ZipFile(io.BytesIO(apk.read("assets/ire-data.zip"))) as payload:
        for name in payload.namelist():
            if name.endswith(".py") and "/" not in name:payload.extract(name,out)
    os.chdir(out)
    sys.path.insert(0,str(out))
    for k in list(os.environ):
        if k.startswith('IRE_'):del os.environ[k]
    os.environ.update(IRE_DB_PATH=str(out/'save.json'),IRE_DB_DATA_DIR=str(out/'DB_Data'),
      IRE_SOLO='1',IRE_EDITION_SOLO='1',IRE_GUILD_RELOAD='1',IRE_LOCAL_SHOP='0',IRE_CAMPAIGN_GRACE_SECONDS='3600')
    from bmnet_handler import db
    from ire_server import _run_action
    from expansion import echo
    from player_db import _level_starts
    from QuestsHandlers import scavenging,otherquests_handler as work
    def call(pid,**kw):
        with db.packet():
            reply=_run_action(uid,pid,kw)
            assert reply['error_code']==0,(pid,reply['error_code'])
            return reply
    def totals(p):
        items=Counter()
        for r in p['inventory']:items[r['item_index']]+=r['item_count']
        return items
    def reset(seed):
        db.data=deepcopy(base)
        random.seed(seed)
        scavenging._dungeon.seed(seed+19)
        scavenging._materials.seed(seed+61)
        with db.packet():
            p=db.get_player(uid)
            p['character_exp']=_level_starts()[lv-1]
            p['inven_index']=1000
            p['quests']['cleared_map']['20051:1']=True
            db.add_item(uid,97400,3)
        return totals(db.get_player(uid))
    n=0
    with patch('time.time',return_value=1797343200):
        call(80101,character_name="EchoQA",weapon_item_type=1,device_type=2)
        call(80001,**LOGIN)
        base=deepcopy(db.data)
        for i in (215000,215010,215020):
            for lv in (121,130,131,140,141,150):
                g=21+(lv-121)//10
                for seed in range(20):
                    seed=seed+1000*lv+i
                    before=reset(seed)
                    rooms=call(82812,dungeon_index=i,dungeon_lev=g,buy_type="Item")['dungeonData']
                    expect=Counter()
                    for room in rooms:
                        for label in ('boss_data','item_data','monster_data'):
                            for mob in room[label]:
                                for d in mob['drop_items']:expect[d['item_index']]+=d['item_count']
                    pickups=[dict(item_index=k,item_count=c) for k,c in expect.items()]
                    if db.get_player(uid)['dungeon_state']['session']['refined_amber']:expect[97203]+=1
                    result=call(82814,dungeon_index=i,dungeon_level=g,quest=[True]*3,items_drop=pickups)
                    p=db.get_player(uid)
                    assert totals(p)-before==expect and before-totals(p)=={97400:1}
                    reset(seed)
                    with db.packet(), patch.object(echo,'random',**{'randrange.return_value':1}):
                        reply=echo._one(uid,db.get_player(uid),2,i,g,(0,0,0,0),0)
                    p=db.get_player(uid)
                    assert reply==expect,(i,lv,seed,reply,expect)
                    assert totals(p)-before==expect and before-totals(p)=={97400:1}
                    assert p['character_exp']==result['remain_exp'] and p['currency']['gold']==result['remain_gold'],(lv,i,seed,p['character_exp'],result['remain_exp'],p['currency']['gold'],result['remain_gold'])
                    n+=1
    print('PASS',n,'matched manual and Echo full pickups, XP, gold and key charges. Three routes at both ends of each level band, no optional breaks or Discovery.')
