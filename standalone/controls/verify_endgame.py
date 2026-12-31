"""Replay real three-room generators. Pass grade, route, run count. No player save required."""
import math, random, sys, os, tempfile, json, functools
from pathlib import Path
from collections import Counter
tmp=tempfile.TemporaryDirectory()
os.environ.update(IRE_SOLO="1",IRE_DB_PATH=str(Path(tmp.name)/'save.json'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'baked105'))
from QuestsHandlers import otherquests_handler as o, quests_handler as q, scavenging as s
from expansion import echo

grade,ix,N=map(int,sys.argv[1:])
meta=dict(index=ix,quest_indices=[ix+i for i in (1,2,3)])
seed=grade*100000+ix
random.seed(seed);s._materials.seed(seed+1);s._dungeon.seed(seed+2)
counts=Counter()
rolls=Counter()
gear=Counter()
knights=Counter()
personal=Counter()
shards=Counter()
ambers=Counter()
bonus=Counter()
clear=Counter()
raw=s._rank
def record(weights,rng):
    r=raw(weights,rng)
    if weights is s.EQUIPMENT[grade]:rolls[r]+=1
    return r
s._rank=record
promo=s.promotion
def watch(*args):
    r=promo(*args)
    bonus[r]+=1
    return r
s.promotion=watch
# This process reads a fixed, fully baked catalog. Cache only its file
# timestamps to avoid tens of millions of unchanged stat calls.
getmtime=os.path.getmtime
@functools.lru_cache(maxsize=64)
def cached(path):
    return getmtime(path)
os.path.getmtime=cached
catalog=q._items_index
equipment={k:(int(row["grade"])-11)//5 for k in q.quests.get_exact(ix+3,grade)['drop_items']
           if (row:=catalog.info(k))["category"] in ("Weapon","Armor")}
for j in range(N):
    rooms=o._build_dungeon_info(meta,grade)
    assert len(rooms)==3
    pickups=rooms[-1]["boss_data"][0]["drop_items"]
    counts[len(pickups)]+=1
    ids=[v["item_index"] for v in pickups]
    assert len(set(ids))==len(ids)
    assert all(i in equipment or catalog.info(i)['category']=='Expendable' for i in ids)
    ranks=[equipment[i] for i in ids if i in equipment]
    gear.update(ranks)
    clear[max(ranks,default=-1)]+=1
    if s.refined_amber(grade):counts["refined"]+=1
    a=b=0
    for room in rooms:
        for m in room["monster_data"]:
            seat=m['index']%10
            if seat>=4:
                d,=m["drop_items"]
                k=d["item_index"]
                if seat in (4,5):
                    if k in equipment:
                        assert catalog.info(k)["category"]=="Armor" and d['item_count']==1
                        knights[equipment[k]]+=1
                        personal[0]+=1
                    else:
                        assert d['item_count']==2 and k in (97351,97202)
                        personal[1 if k==97351 else 2]+=1
                else:assert seat==6 and k in (97353,97202)
                continue
            for d in m['drop_items']:
                k=d["item_index"];n=d['item_count']
                if 97200<=k<=97202:
                    ambers[k-97200]+=n;a+=n
                else:
                    assert k in (97012,97017,97022,97027,97112,97117,97122,97127) and n==1
                    shards[(k%100-12)//5]+=1;b+=1
    assert a==30+5*(grade-21) and 10+2*(grade-21)<=b<=14+2*(grade-21)
    if j%500==0:
        for room in rooms:
            for boss in room["boss_data"]:
                for i in range(1,4):boss.pop("parts%d_item"%i,None)
        actual={r["item_index"]:r["item_count"] for r in echo._collect(dict(dungeonData=rooms),ordinary=())}
        full=Counter()
        for room in rooms:
            for label in ("monster_data","boss_data","item_data"):
                for m in room[label]:
                    for d in m["drop_items"]:full[d["item_index"]]+=d['item_count']
        assert actual==full
def check(table,expect,offset=0,divisor=None,spread=1):
    size=divisor or sum(table.values())
    for i,percent in enumerate(expect,offset):
        p=percent/100
        assert not (p==0 and table[i])
        assert abs(table[i]-size*p)<=6*math.sqrt(size*p*(1-p)*spread)+1,(table,expect,i,size)
    return [round(100*table[i]/size,4) for i in range(offset,offset+len(expect))]
eq=[(60,39,1,0),(10,85,4,1),(0,87,10,3)][grade-21]
report=dict(grade=grade,route=ix,runs=N,regular=check(rolls,eq),boss_count=check(counts,[60,30,10],1,N),
    boss_floor=check(bonus,[(1,0),(5,0),(5,3)][grade-21],2,N),boss_best_no_gear_B_A_S_plus=[clear[k] for k in (-1,0,1,2,3)],
    shards=check(shards,[(60,38,2,0),(25,70,5,0),(0,90,8,2)][grade-21]),
    amber=check(ambers,[(50,40,10),(45,40,15),(40,40,20)][grade-21],spread=4),
    refined=check({0:counts['refined']},[2*grade-41],divisor=N)[0],equipment_rolls=sum(rolls.values()))
assert sum(gear.values())+sum(knights.values())==sum(rolls.values())
if grade==23:assert gear[0]==knights[0]==shards[0]==0
if grade==21:assert gear[3]==knights[3]==shards[3]==0
if ix!=215020:
    report["knights"]=check(knights,eq)
    report["knight_per_enemy"]=check(personal,(40,50,10))
print(json.dumps(report),flush=True)
