"""Sweep 1,000 reproducible offline rotations against the baked catalog and scene data."""
import csv
from collections import Counter
from pathlib import Path
import sys
from functools import lru_cache

catalog=Path(__file__).resolve().parents[1]/"baked106"
sys.path.insert(0,str(catalog))
from expansion import gauntlet as g, challenge_cards as c
from QuestsHandlers.quests_handler import spawner_index
from player_db import _item_stack_limit

def read(name):
    with (catalog/"DB_Data"/("SystemData_"+name+".csv")).open(encoding="utf-8-sig") as f:
        return {int(x["Index"]):x for x in csv.DictReader(f)}

def run():
    monsters=read("Monster")
    gear=read("Item")
    assert len({gear[i]["Group"] for i in c.UNIQUE})==4
    assert len(spawner_index.find_spawners_for_quest(20055,("Corrupt",)))==2
    caps=lru_cache(None)(_item_stack_limit)
    labels=set()
    twists=Counter()
    hits=Counter()
    for n in range(1000):
        s=dict(seed="trial-%04d"%(n//10),cycle=n%10)
        gems=gold=xp=0
        for mode in range(4):
            route=s[str(mode)]={"paid":0}
            first=0
            previous=(0,)*len(g.CURVE[0])
            routes=set()
            for f in range(1,16):
                r=g._run(s,mode,f)
                card=r["stage"]
                mask=card["mask"]
                scene=card["scene"]
                fighters=c.actors(card)
                groups=c.layout(scene)
                assert len(fighters)==len(groups)>0
                assert len({x["uid"] for x in fighters})==len(groups)
                assert all(not x["drop_items"] for x in fighters)
                assert all(x["index"] in monsters for x in fighters)
                ids=[x["index"] for x in fighters]+([card["extra"]] if mask&c.bit(20) else [])
                assert all(monsters[i]["Tribe"]=="Nightmare" for i in ids)
                assert all(monsters[i]["Resource"] for i in ids)
                if mode!=1 or f%5==0:
                    assert [x["index"] for x,(_,key) in zip(fighters,groups) if key]==card["leaders"]
                    assert len(set(card["leaders"]))==len(card["leaders"])
                    assert not any(idx in card['leaders'] for idx,(_,key) in zip(ids,groups) if not key)
                if mode in (0,2):
                    unique=tuple(sorted(card["leaders"]))
                    assert unique not in routes
                    routes.add(unique)
                if mode==3:
                    assert scene not in routes
                    routes.add(scene)
                    assert card["extra"] in ids and not card["extra"] in card["leaders"]
                if mode==2:
                    first|=mask
                    assert mask.bit_count()==1+(f-1)//5
                if mask&(c.bit(5)|c.bit(9)|c.bit(11)|c.bit(15)|c.bit(17)|c.bit(20)):
                    assert scene==20055
                    assert len({x["parent"] for x in spawner_index.find_spawners_for_quest(scene,("Monster",))})==1
                for i in range(len(c.RULES)):
                    if mask & c.bit(i):twists[i]+=1
                assert all(c.describe(card))
                stats=g._stats(s,mode,r)
                for j,key in enumerate(("life","power","weak","strong","meter","status")):
                    assert 0<stats[key]<=g.CURVE[f-1][j]
                    if key!="power":assert stats[key]>previous[j]
                previous=tuple(stats[k] for k in ("life","power","weak","strong","meter","status"))
                reward=c.prize(s,mode,f,0)
                assert reward["items"] and reward["first"]
                assert reward==c.prize(s,mode,f,0)
                a=c.prize(s,mode,f,3)
                assert a["gem"]==reward["gem"] and a["items"]==reward["items"]
                for idx,amount in g._possible(reward,card).items():
                    assert idx in gear and 0<amount<=caps(idx)
                    labels.add(idx)
                assert "|" not in c.label(reward)
                if c.UNIQUE[mode] in reward["items"]:
                    assert f in (10,15)
                    hits[f]+=1
                gems+=reward["gem"]
                gold+=reward["gold"]
                xp+=reward["xp"]
                route.update(paid=f,claims=(1<<f)-1)
                again=c.prize(s,mode,f,0)
                assert not again["items"] and not again["gem"] and not again["first"]
                assert again["gold"]*5==reward["gold"] and again["xp"]*5==reward["xp"]
            if mode==2:assert first&32767==32767
            assert c.claims(route)==32767
        assert (gems,gold,xp)==(5000,5100000,3400000)
    assert len(twists)==len(c.RULES)
    assert all(item in labels for item in c.UNIQUE)
    assert 135<hits[10]<270 and 490<hits[15]<705
    print("PASS 1,000 rotations, 60,000 stage draws, 60,000 repeats and 60,000 Dawn previews.")
    print("PASS 22 twists, spawn groups, enemy teams, item stacks, milestone amounts and 5,000 gems per rotation.")
    print("Exclusive drops without pity in 4,000 draws per milestone",dict(hits))
if __name__=="__main__":run()
