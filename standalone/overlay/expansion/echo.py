"""Echo Replay, inside the same atomic PlayerDB transaction as a normal clear.

Only selectors cross the UI boundary. The save supplies ownership, counters, clears,
entry prices, equipped skills, paid summons and every reward roll.
"""
import json
import random
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from player_db import db, _level_starts
from QuestsHandlers import encounters, scavenging
from QuestsHandlers import otherquests_handler as work
from QuestsHandlers import quests_handler as quests
from QuestsHandlers import quests_bosscrack_handler as bosses
from WorldUtilities.item_handler import build_inventorydata, item_type_num_for_index
from . import festival, journey, progression
from .echo_prices import REPLAY_DAY, echo_price

KEY = "echo_replay_84"
GRANT = (100, 7, 20, 15, 10, 5, 3, 2, 1)
CAP = tuple(n*3 for n in GRANT)
RELIC, CAMPAIGN, DUNGEON, WORLD, RIFT = range(5)
VIEW, REFILL, PLAY = range(3)
FIELDS = ("character","action","mode","index","level","preset","count","revision","price","ticket")


class Refused(Exception):
    """Raise past the save transaction, including when a native handler fails."""


def require(ok, message="Refresh Echo and try again."):
    if not ok:
        raise Refused(message)


def checked(reply):
    require(reply.get("error_code") == 0, "Entry unavailable. Refresh the stage and check its requirements.")
    return reply


@lru_cache(maxsize=1)
def _traits():
    return json.loads((Path(quests.DB_DIR)/"Android251_Replay.json").read_text())


def skills(p, preset):
    """Resolve a saved, typed equipment preset. A request cannot supply stats."""
    from WorldUtilities.item_handler_part3 import _SET_TYPES
    from WorldUtilities.item_handler import item_type_num_for_index
    by_sn = {s["inven_sn"]:s for s in p["inventory"]}
    current = [s for s in by_sn.values() if s.get("item_state") == 1]
    if preset != -1:
        require(0 <= preset < p["preset_slots"])
        selected = next((r for r in p.get("item_sets",[]) if r["set_num"] == preset), None)
        require(selected, "Choose a saved preset or your equipped gear.")
        current = []
        for field, types in _SET_TYPES.items():
            sn = selected.get(field)
            if sn:
                s = by_sn.get(sn)
                require(s and item_type_num_for_index(s["item_index"]) in types and s not in current)
                current.append(s)
    pts = [0]*4
    table = _traits()
    for slot in current:
        item = build_inventorydata(slot)
        for i in [item["item_index"], *(s["socket_index"] for s in item["items_socket"])]:
            for j, value in enumerate(table.get(str(i), ())):
                pts[j] += value
        for affix in item["items_skill"]:
            j = affix["skill_index"]-26
            if 0 <= j < 4:
                pts[j] += max(0,affix["skill_point"])
    return tuple(min(x,y) for x,y in zip(pts,(200,100,100,100)))


def _replay_offer(state, now):
    # Old saves keep every balance and receipt. The former facility timer and
    # counter stay with Auto Play. A missing day means a free daily refill.
    day = now // REPLAY_DAY
    claimed = state.get("replay_day", -1)
    if claimed < day:
        return 0, 0
    return echo_price(state.get("replay_paid", 0)), (claimed+1)*REPLAY_DAY-now


def _quote(uid,p,mode,index,level,now):
    # Return the balance index, price per use, entry item, prepaid serial, lock and missing encounters.
    slot,price,item,ticket,reason,missing = -1,0,0,0,"",[]
    if mode == RELIC:
        require(index==185040 and level==1)
        row = work._current_expedition(uid,5)
        require(row and row["index"]==index and work._expedition_open(uid,row))
        task = work.expedition_task(uid,row)
        if task["expedition_status"]:
            reason = "Recover Echo's Relic first."
        price, _ = _replay_offer(p[KEY], now)
    elif mode == CAMPAIGN:
        require(20001 <= index <= 20063 and 1 <= level <= 6 and quests.quests.get_exact(index,level))
        slot = 0
        cleared = quests._collect_cleared_map(p["quests"])
        missing = [i for i in range(20001,20064) if not cleared.get(f"{i}:{level}")]
        if missing:
            reason = f"Finish this campaign cycle first. {63-len(missing)} / 63 cleared."
    elif mode == DUNGEON:
        require(index in work._DUNGEON_GROUPS and work.dungeons.get(index))
        require(level == progression.dungeon_grade(p["character_level"]), "Your dungeon grade changed. Reopen the dungeon.")
        slot,price,item = 1,1,work.DUNGEON_KEY
        if not p.get("dungeon_state",{}).get("runs",{}).get(str(index),{}).get("cleared"):
            reason = "Win this three-room expedition once to unlock Echo Replay."
    elif mode == WORLD:
        require((index,level) in bosses.worldboss.by_grade)
        st = p.get("world_bosses",{}).get(str(index),{})
        require(level == st.get("grade",1), "World Boss grade changed. Reopen the statue.")
        slot = 2
        price = festival.fee(p,bosses.worldboss.by_grade[index,level])
        require(price is not None and price>0,"World Boss price changed. Return to camp.")
        if level not in st.get("cleared",()):
            reason = "Defeat this boss at this exact grade once before using Echo."
    elif mode == RIFT:
        row = bosses.cracks.get(index)
        require(row and level==1 and 1<=row["difficulty"]<=6)
        depth = row["difficulty"]
        slot,price,item = 2+depth,row["offering_amount"],row["offering_index"]
        require(price>0 and item>0)
        cards = [i for i,r in bosses.cracks.by_index.items() if r["difficulty"]==depth]
        missing = [i for i in cards if max(p.get("exp_cards",{}).get(str(i),0),
                     p.get(journey.RECORDS,{}).get(str(i),{}).get("wins",0))<1]
        if missing:
            reason = f"Clear this whole depth first. {len(cards)-len(missing)} / {len(cards)} won."
        elif not bosses._can_enter(p,row):
            reason = "Unlock this Rift first."
        paid = bosses._available(uid).get(index)
        if paid:
            ticket = paid["crack_sn"]
    else:
        raise Refused("Echo is unavailable in this mode.")
    if p.get("battle") or p.get("quests",{}).get("active") or p.get("cracks",{}).get("active") or \
            p.get("dungeon_state",{}).get("session") or p.get("dungeon_state",{}).get("resume_offer") or \
            p.get("salvation",{}).get("active") or p.get("despair",{}).get("active") or \
            p.get("blood_active") or p.get("exped_state",{}).get("battle") or any(
                b.get("active") for b in p.get("world_bosses",{}).values()):
        reason = "Finish or leave your suspended fight first."
    return slot,price,item,ticket,reason,missing


def _balance(p,mode,item,price,ticket,uses):
    if mode==RELIC:
        return int(p["currency"]["gem"]>=price)
    if mode==WORLD:
        return min(uses,p["currency"]["bone"]//price)
    if item:
        # Count whole charges in each unlocked stack. Never substitute gems.
        available = sum(s["item_count"]//price for s in p["inventory"]
                        if s["item_index"]==item and not s.get("is_lock"))
        return min(uses,available+int(bool(ticket)))
    return uses


def _refill(uid,p,balance,price,now):
    require(tuple(balance)!=CAP, "Every allowance is full. Use some replays first.")
    state = p[KEY]
    if price:
        require(p["currency"]["gem"]>=price, "Not enough gems.")
        db.adjust_currency(uid,gem=-price)
        state["replay_paid"] = state.get("replay_paid",0)+1
    else:
        state.update(replay_day=now//REPLAY_DAY, replay_paid=0)
    for k,n in enumerate(GRANT):
        balance[k] = min(balance[k]+n,CAP[k])


def _collect(start, ordinary=None):
    # Amber and parts are type 300, weapon and armour shards are 301 and 302.
    items = Counter()
    for room in start.get("dungeonData",[start]):
        for group in ("boss_data","monster_data","item_data"):
            for node in room.get(group,()):
                for drop in node.get("drop_items",()):
                    idx, qty = drop["item_index"], drop["item_count"]
                    # Campaign boss drops may share monster_data with ordinary
                    # spawners. Only reduce material units from ordinary enemies.
                    if (group == "monster_data" and (ordinary is None or node.get("uid") in ordinary)
                            and item_type_num_for_index(idx) in (300,301,302)):
                        qty = sum(random.randrange(100) < 85 for _ in range(qty))
                    items[idx] += qty
                # One 25% roll per boss with breakable parts. Identical part
                # slots represent alternatives, never three guaranteed carves.
                if group=="boss_data":
                    parts=[node.get(f"parts{k}_item") for k in (1,2,3)]
                    parts=[s for s in parts if s and s["item_index"]>0 and s["item_count"]>0]
                    if parts and random.randrange(4)==0:
                        part=random.choice(parts)
                        items[part["item_index"]]+=part["item_count"]
    return [dict(item_index=i,item_count=n) for i,n in items.items() if i>0 and n>0]


def _one(uid,p,mode,index,level,points,paid):
    # Use normal paid starts and successes. Never accept a loot or rank report
    # from the phone. The Echo button cannot finish an in-progress battle.
    xp,gold,disc,atone = points
    if mode==WORLD:
        xp,disc = disc,xp
    data = dict(add_reward_exp=xp,add_reward_gold=gold,add_reward_item=disc,
                add_reward_bone=atone, recovery_use_count=1)
    previous = p["character_exp"]
    from WorldUtilities.postfriend_handler import apply_progress
    if mode==CAMPAIGN:
        tutorial=deepcopy(p.get("tutorial",{}))
        start=checked(quests.handle_create_quest(uid,index,level))
        active=p["quests"]["active"]
        require(active.get("campaign_level",active["quest_level"])==level)
        data["killedCorrupts"]=[e["comrade_data"]["character_sn"] for e in start.get("comrade_data",[])
                                 if e.get("spawner_type")==3]
        points = quests.spawner_index.find_spawners_for_quest(index, ("Monster",))
        data["items_drop"]=_collect(start, scavenging.ordinary_ids(points))
        ranks=p["quests"]["best_rank"]
        key=str(index)
        old=deepcopy(ranks.get(key))
        result=checked(quests.handle_success_quest(uid,index,quest_level=level,extra=data,echo_replay=True))
        if old is None:
            ranks.pop(key,None)
        else:
            ranks[key]=old
        p["tutorial"]=tutorial
        require(not result.get("get_first_clear_item"))
    elif mode==DUNGEON:
        start=checked(work.handle_dungeon_create(uid,index,level,work.REVIVE_TRADE_ITEM))
        require(len(start["dungeonData"])==3)
        # The three endgame grades collect the full paid material budget.
        data.update(dungeon_index=index,dungeon_level=level,
                    items_drop=_collect(start, ordinary=() if level>20 else None))
        result=checked(work.handle_dungeon_success(uid,data))
    elif mode==WORLD:
        prior=p.get("current_boss")
        st=p["world_bosses"][str(index)]
        attempts=st.get("tries",0)
        start=checked(bosses.handle_create_worldboss(uid,index,level,replay=True))
        data["items_drop"]=_collect(start)
        result=checked(bosses.handle_success_worldboss(uid,data,replay=True))
        st["tries"]=attempts
        if prior is None:
            p.pop("current_boss",None)
        else:
            p["current_boss"]=prior
    else:
        if index in bosses.rifts.PRELUDE_PRICES:
            # The original prelude clear grants a unique unlock and offering.
            # A historical journal mark alone must never mint them again.
            wins=p.setdefault("exp_cards",{})
            wins[str(index)]=max(1,wins.get(str(index),0))
        if paid:
            require(bosses._available(uid).get(index,{}).get("crack_sn")==paid,
                    "Summon expired. Reopen the Rift.")
        else:
            require(index not in bosses._available(uid), "Summon changed. Reopen the Rift.")
            checked(bosses.handle_crack_open(uid,index))
        start=checked(bosses.handle_create_crack(uid,index))
        apply_progress(uid,82009,dict(crack_index=index),start,None)
        data["items_drop"]=_collect(start)
        result=checked(bosses.handle_success_crack(uid,index,data))
    # Count ordinary wins without counting manually earned perfect ranks.
    apply_progress(uid,(0,80403,82814,82710,82015)[mode],data,dict(result,clear_rank=3),None)
    progression.limit_reward(p,previous,result)
    p["character_level"]=max(1,bisect_right(_level_starts(),p["character_exp"]))
    require(not p.get("battle") and result.get("remain_exp")==p["character_exp"])
    drops=Counter()
    for row in result["get_items_drop" if mode==DUNGEON else "total_remain_items"]:
        drops[row["item_index"]]+=row["get_item_count"]
    return drops


def _batch(uid,p,slot,mode,index,level,preset,count,ticket):
    points=skills(p,preset)
    earned=Counter()
    played=0
    reason=""
    for n in range(count):
        if len(p["inventory"])>=p["inven_index"]:
            reason="Inventory full. Clear some space."
            break
        if mode==DUNGEON and progression.dungeon_grade(p["character_level"]) != level:
            reason="New dungeon grade reached. Reopen the dungeon."
            break
        # A run may roll more than one equipment piece or split a stack. Roll
        # back only this last run on overflow, including keys, marks and mail.
        # One outer commit covers the whole batch even if the app is killed.
        before=deepcopy(p)
        serial=db.data.get("next_crack_sn")
        # Guild contribution and the season transition live outside the
        # player record. Neither may survive an uncharged, rolled-back run.
        guilds=deepcopy(db.data.get("guilds")) if p.get("guild_sn") else None
        drops=_one(uid,p,mode,index,level,points,ticket if n==0 else 0)
        if len(p["inventory"])>p["inven_index"] or any(
                x>2147483647 for x in p["currency"].values() if type(x) is int):
            p.clear()
            p.update(before)
            if guilds is not None:
                db.data["guilds"]=guilds
            if serial is None:
                db.data.pop("next_crack_sn",None)
            else:
                db.data["next_crack_sn"]=serial
            reason="Insufficient inventory space or currency limit reached."
            break
        p[KEY]["uses"][slot]-=1
        played+=1
        earned.update(drops)
    require(played,reason or "No runs available.")
    return played,earned,reason


def _numbers(values):
    return ",".join(map(str,values))


def request(uid,p,packet):
    require(journey.local() and db._in_packet)
    require(set(packet)==set(FIELDS)|{"profile"} and all(type(packet[k]) is int for k in FIELDS))
    char,act,mode,index,level,preset,n,rev,cost,paid=(packet[k] for k in FIELDS)
    require(0<char==p["character_sn"] and act in (VIEW,REFILL,PLAY))
    require(0<=mode<=RIFT and 1<=index<=999999 and 1<=level<=255)
    require(-1<=preset<100 and rev>=0 and paid>=0 and cost>=0)
    require(mode!=RELIC or preset==-1)
    require((act==VIEW and n==rev==cost==paid==0) or
            (act==REFILL and mode==RELIC and n==1) or
            (act==PLAY and mode!=RELIC and 1<=n<=max(GRANT)))
    db.normalize_progression(p)
    battle=p.get("battle")
    if battle and "expires" in battle and encounters._expired(battle):
        encounters.expire(p)
    state=p.setdefault(KEY,dict(revision=0,uses=[0]*len(CAP)))
    require(len(state["uses"])==len(CAP) and all(type(v) is int and 0<=v<=cap
                for v,cap in zip(state["uses"],CAP)))
    signature=[act,mode,index,level,preset,n,rev,cost,paid]
    if act:
        if rev+1==state["revision"] and state.get("last")==signature:
            # Return only the old deltas. Current totals always come from this save.
            return _receipt(p,state["report"])
        require(rev==state["revision"],"Echo balance changed. Reopen to refresh.")
    festival.sync(p)
    now=work._eco_now()
    slot,price,item,ticket,reason,missing=_quote(uid,p,mode,index,level,now)
    balance=state["uses"]
    uses=1 if slot<0 else min(GRANT[slot],balance[slot])
    limit=_balance(p,mode,item,price,ticket,uses)
    if mode==WORLD and (index,level+1) not in bosses.worldboss.by_grade:
        used=p.get("world_bosses",{}).get(str(index),{}).get("clear_count",0)
        limit=min(limit,max(0,3-used))
        if not reason and used>=3:
            reason="Final grade fully cleared. Lower the grade before replaying."
    if act==VIEW:
        if mode==RELIC and tuple(balance)==CAP:
            reason="All replay allowances are full."
        elif mode!=RELIC and not reason:
            if not uses:
                reason="Refill Echo Replay at Echo's Relic."
            elif not limit:
                reason=("Not enough Bones." if mode==WORLD else "No unlocked expedition keys." if mode==DUNGEON else "Not enough unlocked offerings.")
            elif len(p["inventory"])>=p["inven_index"]:
                reason="Inventory full. Clear some space."
        clipped=int(mode==RELIC and any(v+g>cap for v,g,cap in zip(balance,GRANT,CAP)))
        # Only the relic panel needs both clocks. The last two receipt
        # fields and the native world packet always describe Auto Play.
        auto_wait,auto_paid = work.autoplay_offer(p,now)
        fields=["V",state["revision"],_numbers(balance),slot,price,item,ticket,limit,
                reason,_numbers(missing),clipped,p["currency"]["gem"],auto_paid]
        if mode==RELIC:
            _,replay_wait = _replay_offer(state,now)
            auto_price = echo_price(auto_paid) if auto_wait else 0
            fields.extend((auto_wait,replay_wait,auto_price))
        return "|".join(map(str,fields))
    require(not reason,reason)
    require((cost,paid)==(price,ticket),"Entry or price changed. Reopen Echo.")
    require(n<=limit,"Check your Echo balance and entry costs.")
    exp=p["character_exp"]
    start=p["currency"].copy()
    if act==REFILL:
        _refill(uid,p,balance,price,now)
        played,earned,reason=0,{},''
    else:
        played,earned,reason=_batch(uid,p,slot,mode,index,level,preset,n,ticket)
    require(p["currency"]["gem"]==start["gem"]-(price if act==REFILL else 0),
            "Unexpected gem change. No replays or entries spent.")
    if mode==WORLD:
        require(start["bone"]-p["currency"]["bone"]==price*played)
    report=[played,p["currency"]["gold"]-start["gold"],p["character_exp"]-exp,
            p["currency"]["bone"]-start["bone"],p["currency"]["gem"]-start["gem"],
            ",".join(f"{i}:{earned[i]}" for i in sorted(earned)),reason]
    p[KEY].update(revision=rev+1,last=signature,report=report)
    return _receipt(p,report)


def _receipt(p,report):
    return "|".join(map(str,["R",p[KEY]["revision"],_numbers(p[KEY]["uses"]),*report,
                    p["currency"]["gold"],p["character_exp"],p["currency"]["bone"],p["currency"]["gem"],
                    *work.autoplay_offer(p,work._eco_now())]))
