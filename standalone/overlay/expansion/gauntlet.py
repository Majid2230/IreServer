"""Four 72-hour routes. Selection, reservations and payments live in the player transaction."""
import os
from collections import Counter
from QuestsHandlers import encounters
from . import challenge_cards as cards, shop_clock
from .field_parcel import _fits

RUSH, ABYSS, NIGHTMARE, RETURN = range(4)
TITLES = ("Boss Rush", "Endless Abyss", "Nightmare", "NG+ March")
AURAS = ("No aura", "Cinder / enemy attack -8%", "Tide / enemy HP -10%", "Dawn / gold and XP +25%")
LENGTH = (15,0,15,15)
# Combined HP, combined attack per actor, weak defence, strong defence,
# break threshold, status threshold. The client divides HP between leaders.
CURVE = (
 (180000,15500,2100,11700,14500,15000), (285000,18900,3600,16600,16800,22000),
 (435000,21900,5800,22100,19400,28500), (610000,24500,7600,26400,23500,39000),
 (865000,28500,9900,31800,28900,54000), (1110000,30400,12600,36600,32800,71000),
 (1450000,32300,14900,41300,38300,92000), (1810000,34600,17100,46200,43800,119000),
 (2150000,37100,19000,50500,49400,153000), (2510000,39800,20700,54400,55100,196000),
 (2930000,42300,22000,57700,60600,243000), (3390000,45200,23100,60900,66700,295000),
 (3940000,48600,24100,63700,73400,359000), (4750000,53600,25000,66200,80700,429000),
 (5770000,60400,25900,68500,90500,515000))

def _stats(s,mode,run):
    f,stage=run['floor'],run['stage']
    hp,power,weak,strong,meter,status=CURVE[min(f,15)-1]
    beyond=max(f-15,0)
    hp=round(hp*(1+min(10,beyond*.06)))
    power=round(power*(1+min(.75,beyond*.015)))
    count=len(stage['leaders'])+bool(stage['mask']&cards.bit(20))
    aura=s.get('aura',0)
    # The native bosses have very different starting HP and element splits.
    # Normalise their combined budget before applying the selected aura.
    if mode==NIGHTMARE:hp=hp*90//100
    if mode==RETURN:hp=hp*83//100
    if count>1:power=power*(85 if count==2 else 76)//100
    if aura==1:power=power*92//100
    if aura==2:hp=hp*90//100
    return dict(life=hp,power=power,weak=weak,strong=strong,meter=meter,status=status,
                seconds=600 if f>=11 else 420,hp=run["hp"],flasks=run["flasks"],aura=aura,
                count=count)

def _bump(s):
    s["seq"]=(s["seq"]+1)%0x3fffffff or 1

def _run(s,mode,floor):
    return dict(floor=floor,hp=1000,flasks=3 if mode==RUSH else 2,stage=cards.draw(s,mode,floor))

def _sync(p):
    s=p.setdefault("gauntlet",dict(seq=0))
    active=p["quests"].get("active") or {}
    tick=shop_clock.elapsed()
    if "seed" not in s:
        s.update(seed=os.urandom(16).hex(),epoch=tick,cycle=0)
        s["seq"]%=0x3fffffff
        for mode in range(4):
            route=s.setdefault(str(mode),dict(best=0,wins=0))
            old=route.get("run")
            if not old:continue
            f=old["floor"]
            if active.get("gauntlet")==mode:
                # Keep the old paid board's actors and carried life. Its old
                # payout and duration are locked until this fight resolves.
                old["stage"].update(mask=0,roll=0)
                old["legacy"]=True
                active["stats"].update(weak=0,strong=0,meter=0,status=0,count=1)
                active["prize"]=_legacy(mode,f,active["stats"]["aura"])
                active["legacy"]=True
            else:
                route["run"]=_run(s,mode,f)
                if mode==RUSH:
                    route["run"].update(hp=old["hp"],flasks=old["flasks"])
            route.update(paid=0,claims=0)
    for mode in range(4):
        route=s[str(mode)]
        run=route.get("run")
        if run and run.get("legacy") and active.get("gauntlet")!=mode:
            # An old reservation may expire or be displaced. Refresh before
            # preview and validation, never change the arena after selection.
            route["run"]=_run(s,mode,run["floor"])
            if mode==RUSH:route["run"].update(hp=run["hp"],flasks=run["flasks"])
            _bump(s)
    cycle=max(s["cycle"],(tick-s["epoch"])//cards.PERIOD)
    if cycle>s["cycle"] and "gauntlet" not in active:
        for m in range(4):
            route=s[str(m)]
            route.pop("run",None)
            route.update(paid=0,claims=0,checkpoint=1,note="New rotation. Records and auras kept.")
        s["cycle"]=cycle
        s.pop("selected",None)
        _bump(s)
    return s,max(0,s["epoch"]+(s["cycle"]+1)*cards.PERIOD-tick)

def _legacy(mode,floor,aura):
    special=floor==(5,0,4,12)[mode] or mode==ABYSS and floor%5==0
    idx=((98763,96200,97202,98763) if special else (96200,97202,96200,97202))[mode]
    gold=(1500+min(40,floor)*200)*(2 if special else 1)
    if aura==3:gold=gold*5//4
    items={idx:(3 if special else 1)+min(5,floor//10)*(mode==ABYSS)}
    if special:items[97400]=1
    return dict(items=items,gem=0,gold=gold*(4 if mode!=ABYSS or special else 2),xp=gold*4,first=True)

def _unlocked(p):
    clear=p.get("quests",{}).get("cleared_map",{})
    return any(clear.get(f"20063:{level}") for level in range(1,7))

def _possible(prize,stage):
    items=Counter({int(k):n for k,n in prize["items"].items()})
    if prize["first"] and stage["mask"]&cards.bit(19):items[cards.S]+=2
    return items

def request_board(player,packet,now):
    from QuestsHandlers.quests_handler import quests
    mode,tap=packet["mode"],packet["tap"]
    if type(mode) is not int or mode not in range(4) or type(tap) is not int or tap not in range(4):
        raise ValueError("Invalid route")
    encounters.expire(player)
    s,remaining=_sync(player)
    route=s[str(mode)]
    unlocked=_unlocked(player) and quests.get_exact(20055,6) is not None
    run=route.get("run")
    active=player["quests"].get("active") or {}
    available=min(3,s["3"]["best"]//4)
    serial=s["seq"]
    if unlocked and tap and type(packet.get("seq")) is int and packet["seq"]==serial:
        if tap==2 and run:
            if active.get("gauntlet")==mode:
                encounters.end(player)
                active={}
            route.pop("run")
            run=None
            route["checkpoint"]=1
            route["note"]="Retired. All earned rewards kept."
        elif tap==3 and available and "gauntlet" not in active:
            s["aura"]=(s.get("aura",0)+1)%(available+1)
        elif tap==1 and not run and remaining:
            f=route.get("checkpoint",1)
            run=route["run"]=_run(s,mode,f)
            route.pop("note",None)
        _bump(s)
    aura=s.get("aura",0)
    f=run["floor"] if run else route.get("checkpoint",1)
    view=run or _run(s,mode,f)
    stage=view["stage"]
    reserved=active.get("gauntlet")==mode
    stats=active["stats"] if reserved else _stats(s,mode,view)
    prize=active["prize"] if reserved else cards.prize(s,mode,f,aura)
    if run and s.get("selected")!=mode:
        if s["seq"]==serial:_bump(s)
        s["selected"]=mode
    name,weak,rules=cards.describe(stage)
    if view.get("legacy"):
        name=stage.get("name",name)
        rules="Finish your saved fight for its original reward."
    note=route.get("note","")
    ready=unlocked and (remaining or reserved)
    if not unlocked:note="Finish the campaign first."
    elif not remaining:note="Finish the active battle to rotate."
    if ready and not _fits(player,_possible(prize,stage)):
        ready=False
        note="Free space for all rewards before entering."
    if ready and (player["currency"]["gold"]+2*prize["gold"]>2147483647 or
                  player["currency"]["gem"]+prize["gem"]>2147483647):
        note="Spend gold or gems before entering."
        ready=False
    return "|".join(map(str,(s["seq"],mode,int(bool(ready)),TITLES[mode],route["best"],route["wins"],
        note,f if run else 0,LENGTH[mode],stage["scene"] if run else 0,name,rules,stats["life"],
        stats["power"],stats["hp"],stats["flasks"],stats["seconds"],cards.label(prize),
        aura,AURAS[aura],available,remaining,stage["mask"],stage["roll"],weak,prize["gold"],
        prize["xp"],prize["gem"],int(prize["first"]),stats["weak"],stats["strong"],stats["meter"],
        stats["status"],stats["count"],stage["extra"],",".join(map(str,stage["leaders"])),
        player["currency"]["gem"],cards.claims(route),f,route.get("miss",0),
        sum(sum(v for k,v in cards.GEMS.items() if cards.claims(s[str(m)])&cards.bit(k-1)) for m in range(4)),
        int(bool(view.get("legacy"))))))

def start(uid,scene,level):
    from QuestsHandlers import quests_handler as q
    from QuestsHandlers.otherquests_handler import get_character_buffs
    p=q.db.get_player(uid)
    mode=level-41
    if not (encounters.solo() and os.environ.get("IRE_EDITION_SOLO")=="1" and mode in range(4) and _unlocked(p)):
        return {"error_code":403}
    encounters.expire(p)
    s,remaining=_sync(p)
    run=s[str(mode)].get("run")
    if not run or s.get("selected")!=mode or run["stage"]["scene"]!=scene:
        return {"error_code":403}
    row=q.quests.get_exact(scene,1)
    if not any(p["quests"]["cleared_map"].get(f"{scene}:{lv}") for lv in range(1,7)):
        return {"error_code":403}
    if not row or row["quest_type"]!="Normal" or not q.quests.get_exact(scene,6):
        return {"error_code":401}
    active=p["quests"].get("active") or {}
    if active.get("gauntlet")==mode:
        active["token"]=s["seq"]
        return active["start"]
    if not remaining:return {"error_code":403}
    stage=run["stage"]
    stats=_stats(s,mode,run)
    prize=cards.prize(s,mode,run["floor"],stats["aura"])
    if (not _fits(p,_possible(prize,stage)) or
            p["currency"]["gold"]+2*prize["gold"]>2147483647 or
            p["currency"]["gem"]+prize["gem"]>2147483647):
        return {"error_code":403}
    comrades=[]
    if stage["mask"]&cards.bit(9):
        points=q.spawner_index.find_spawners_for_quest(scene,("Corrupt",))
        comrades=encounters.corrupts(uid,points,min(150,70+run["floor"]*6),required=True)
    out=dict(q._ok_base(),monster_data=cards.actors(stage),item_data=[],object_data=[],
             comrade_data=comrades,is_first_try=False,character_buff=get_character_buffs(uid),
             subquest_index=[x for x in row["subquests"] if x],event_flow_index=0)
    allowance=max(0,180-encounters.combat_grace())
    encounters.begin(p,"gauntlet",dict(row,level=level,limit_time=stats["seconds"]+allowance))
    p["quests"]["active"]=dict(gauntlet=mode,quest_index=scene,quest_level=level,
                                  start=out,stats=stats,token=s["seq"],prize=prize,cycle=s["cycle"],floor=run["floor"])
    if stage["mask"]&cards.bit(5):
        p["quests"]["active"]["survive_until"]=shop_clock.elapsed()+90
    return out

def finish(uid,active,packet,win):
    from QuestsHandlers import quests_handler as q
    p=q.db.get_player(uid)
    if not encounters.solo() or os.environ.get("IRE_EDITION_SOLO")!="1":
        return {"error_code":403}
    mode=active["gauntlet"]
    s,_=_sync(p)
    route=s[str(mode)]
    run=route.get("run")
    if not run or active.get("floor",run["floor"])!=run["floor"] or active.get("cycle",s["cycle"])!=s["cycle"]:
        return {"error_code":9997}
    floor=run["floor"]
    out=dict(q._ok_base(),quest_index=active["quest_index"],quest_level=active["quest_level"],achieve_update_datas=[])
    if not win:
        if mode!=RETURN:
            route.pop("run")
            route["checkpoint"]=1+5*((floor-1)//5) if mode==RUSH else 1
        route["note"]="Fallen. Retry from stage "+str(floor if mode==RETURN else route["checkpoint"])+"."
        out.update(dead_count=0,try_again_sec=0)
    else:
        bits=packet.get("quest")
        used=packet.get("recovery_use_count",0)
        if (not isinstance(bits,list) or len(bits)!=46 or any(type(v) is not bool for v in bits)
                or type(used) is not int or not 0<=used<=active["stats"]["flasks"]
                or packet.get("items_drop") or packet.get("summonedCompanions")):
            return {"error_code":9999}
        code=sum(int(v)<<k for k,v in enumerate(bits[5:]))
        hp,token,caught=code>>31,code&0x3fffffff,bool(code&0x40000000)
        if not 1<=hp<=1000 or token!=active["token"] or caught and not run["stage"]["mask"]&cards.bit(19):
            return {"error_code":9997}
        if active.get("survive_until",0)>shop_clock.elapsed():return {"error_code":9997}
        prize=active["prize"]
        gold,xp,gems=prize["gold"],prize["xp"],prize["gem"]
        items=Counter({int(i):n for i,n in prize["items"].items()})
        if caught and prize["first"]:items[cards.S]+=2
        row=q.quests.get_exact(active["quest_index"],1)
        # Retain the previous order of rounding for an inherited battle.
        legacy=active.get("legacy")
        sample=xp//2 if legacy else xp
        bonuses=q.reward_skills.bonuses(packet,sample,sample//2 if legacy else gold,active=active)
        if bonuses is None:return {"error_code":9999}
        bonus_xp=(bonuses.exp+q.subquest_exp(row,packet,sample))*(2 if legacy else 1)
        if legacy:bonuses=bonuses._replace(gold=bonuses.gold*(2 if gold==sample else 4))
        rank=q.quest_rank(row,dict(packet,quest=bits[:5]),0)
        prizes=[dict(inven_sn=0,item_index=i,item_type=q.util_item_type_num_for_index(i),item_count=n)
                for i,n in items.items()]
        grants=encounters.grant(uid,prizes)
        cur=q.db.adjust_currency(uid,gold=gold+bonuses.gold,gem=gems)
        out.update(clear_rank=rank,get_exp=bonus_xp,reward_exp=xp,remain_exp=q._add_character_exp(uid,xp+bonus_xp),
                   get_gold=bonuses.gold,reward_gold=gold,remain_gold=cur["gold"],
                   get_bone=0,reward_bone=0,remain_bone=cur["bone"],get_first_clear_item=[],
                   get_items_drop=[],get_quest_Items=prizes,total_remain_items=grants,
                   is_new_clear=False,tutorial_index=0,shop_index=0)
        previous=route["best"]
        route["best"]=max(previous,floor)
        if prize["first"] and not active.get("legacy"):
            if floor<=15:route["claims"]=cards.claims(route)|cards.bit(floor-1)
            route["paid"]=max(route.get("paid",0),floor)
            if cards.UNIQUE[mode] in items:route["miss"]=0
            elif floor==15:route["miss"]=route.get("miss",0)+1
        route["note"]=f"Cleared {floor}."+(f" +{gems} gems" if gems else "")
        if floor==((5,0,4,12)[mode] if active.get("legacy") else LENGTH[mode]):
            route["wins"]+=1
            route["checkpoint"]=1
            route["note"]="Route complete!"+(f" +{gems} gems" if gems else "")
            route.pop("run")
        else:
            if mode==RUSH:
                run.update(hp=min(1000,hp+150),flasks=(3 if floor%5==0 else run["flasks"]-used))
                if floor%5==0:run["hp"]=1000
            if mode==ABYSS and floor%5==0:route["wins"]+=1
            run.pop("legacy",None)
            run.update(floor=floor+1,stage=cards.draw(s,mode,floor+1))
        if mode==RETURN and previous<floor<=12 and floor%4==0:
            route["note"]+=" Unlocked "+AURAS[floor//4]
    _bump(s)
    encounters.end(p)
    return out
