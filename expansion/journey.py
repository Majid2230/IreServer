"""Solo journal, repeatable test supplies and first-time boss challenges."""
import csv
from functools import lru_cache
import os
from pathlib import Path

from . import rift_forge

FLOORS = dict(gem=10_000_000, gold=100_000_000, bone=1_000_000, mileage=100_000)
RECORDS = "boss_marks"


def local():
    return os.environ.get("IRE_SOLO") == "1" and os.environ.get("IRE_EDITION_SOLO") == "1"


def mastery(player, index, request):
    """Called only from an accepted victory inside the normal reward transaction."""
    if not local():
        return []
    entry = player.setdefault(RECORDS, {}).setdefault(str(index), {"wins":0, "badges":0})
    baseline = player.get("exp_cards", {}).get(str(index), 0)
    entry["wins"] = max(entry["wins"], baseline) + 1
    count = request.get("recovery_use_count")
    mask = 1 | (2 if type(count) is int and count == 0 else 0) | (4 if entry["wins"] >= 5 else 0)
    # Do not issue another reward for an already earned mark on later victories.
    fresh = mask & ~entry["badges"]
    entry["badges"] |= mask
    return [v for bit,v in ((1,96200),(2,rift_forge.BREAKS.get(index,97200)),(4,97202)) if bit & fresh]


@lru_cache(maxsize=3)
def supplies(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        return {int(x["Index"]): int(x["MaxCount"]) for x in csv.DictReader(f)
                if int(x["MaxCount"]) > 1 and (x["Category"] == "Shard" or
                x["Category"] == "Expendable" and x["Type"] in ("Material","WeaponUpgrade","ArmorUpgrade"))}


def _limits():
    from player_db import _item_table_candidates
    return supplies(next(path for path in _item_table_candidates() if Path(path).is_file()))


def _inventory(p):
    """Serial numbers are the Android client's identity for a stack."""
    inventory = {int(i["inven_sn"]):i for i in p["inventory"]}
    if len(inventory) != len(p["inventory"]) or any(sn <= 0 for sn in inventory):
        raise ValueError("Invalid inventory serials")
    return inventory


def issue(p, state):
    if state.get("loan"):
        return
    table = _limits()
    inventory = _inventory(p)
    # Imported saves may have an old next_inven_sn. Do not let new gear
    # reuse a serial that the loan will restore after the packet finishes.
    p["next_inven_sn"] = max(int(p.get("next_inven_sn",1)), max(inventory,default=0)+1)
    loan = state["loan"] = {"slots":{}, "coins":{}, "first_new":p["next_inven_sn"]}
    for key,floor in FLOORS.items():
        value = p["currency"].get(key,0)
        extra = max(0, floor-value)
        p["currency"][key] = value+extra
        loan["coins"][key] = extra
    # Freeze eligibility at activation. Newly obtained gear, locked items
    # and undiscovered ingredients are never added by this switch.
    for sn,item in inventory.items():
        index = item["item_index"]
        if index not in table or item.get("item_state") or item.get("is_lock") or item["item_count"] <= 0:
            continue
        extra = max(0,table[index]-item["item_count"])
        loan["slots"][str(sn)] = [index, extra]
        item["item_count"] += extra


def _sockets(p):
    return {(int(item["inven_sn"]),pos,socket["socket_index"]):socket
            for item in p["inventory"] for pos,socket in enumerate(item.get("items_socket") or ())
            if socket.get("socket_index")}


def reclaim(p, state):
    loan = state.pop("loan", None)
    if not loan:
        return
    for k,n in loan["coins"].items():
        p["currency"][k] = max(0,p["currency"][k]-n)
    sockets = _sockets(p)
    for key in loan.get("attached",()):
        if tuple(key) in sockets:
            sockets[tuple(key)]["socket_index"] = 0
    table, inventory = _limits(), _inventory(p)
    original = {}
    for sn,item in inventory.items():
        record = loan["slots"].get(str(sn))
        index = item["item_index"]
        if record and index == record[0]:
            item["item_count"] = max(0,item["item_count"]-record[1])
            if index in table and not item.get("is_lock") and not item.get("item_state"):
                original.setdefault(index,[]).append(item)
    # Real drops can overflow a temporarily full stack. At the next login
    # fold those units back into the original serial where they fit.
    for sn,item in inventory.items():
        if sn < loan.get("first_new",p["next_inven_sn"]) or item.get("is_lock") or item.get("item_state"):
            continue
        index = item["item_index"]
        for slot in original.get(index,()):
            if int(slot["inven_sn"]) >= sn:
                continue
            move = min(item["item_count"],max(0,table[index]-slot["item_count"]))
            slot["item_count"] += move
            item["item_count"] -= move
    p["inventory"][:] = [item for item in p["inventory"] if item["item_count"] > 0]


def refill_slots(p):
    """Stacks whose serial and count survive material consumption."""
    loan = p.get("journey",{}).get("loan")
    if not loan or not local() or p.get("character_sn") != 10000:
        return None
    owned = {}
    for sn,item in _inventory(p).items():
        record = loan["slots"].get(str(sn))
        if record and record[0] == item["item_index"] and not item.get("item_state") and not item.get("is_lock"):
            owned[sn] = dict(item)
    return owned


def snapshot(p):
    owned = refill_slots(p)
    if owned is None:
        return None
    return dict(p["currency"]), owned, set(_sockets(p))


def _transfer(p, result, prior, owned):
    """Socketing moves one unit. Only copies beyond actual stock are temporary."""
    loan = p["journey"]["loan"]
    if "remain_shard" in result:
        sn = result["remain_shard"]["inven_sn"]
        item = owned.pop(sn, None)
        if item and item["item_count"] <= loan["slots"][str(sn)][1]:
            added = set(_sockets(p)) - prior
            if len(added) != 1:
                raise ValueError("Missing shard placement")
            loan.setdefault("attached",[]).append(list(added.pop()))
            loan["slots"][str(sn)][1] -= 1
    elif "new_shard" in result and loan.get("attached"):
        for key in prior - set(_sockets(p)):
            if list(key) not in loan["attached"]:
                continue
            loan["attached"].remove(list(key))
            returned = result["new_shard"]
            slot = loan["slots"].setdefault(str(returned["inven_sn"]),[returned["item_index"],0])
            slot[1] += 1


def replenish(p, before, result):
    coins, owned, sockets = before
    _transfer(p,result,sockets,owned)
    inventory = _inventory(p)
    repaired = {}
    sale = isinstance(result.get("remain_item"),list) and "remain_gold" in result
    for sn,item in owned.items():
        now = inventory.get(sn)
        if now and (now["item_index"] != item["item_index"] or now["item_count"] >= item["item_count"]):
            continue
        if sale:
            # Selling a replenishing stack is a no-op. Mixed sales still
            # award the normal price for gear and unprotected stacks.
            from WorldUtilities.item_handler import _sell_price_one, item_type_num_for_index, _build_itemdata
            idx = item["item_index"]
            sold = item["item_count"] - (now["item_count"] if now else 0)
            p["currency"]["gold"] -= _sell_price_one(idx) * sold
            if not now:
                result["remain_item"].append(_build_itemdata(sn,idx,item_type_num_for_index(idx),item["item_count"]))
        if now:
            now["item_count"] = item["item_count"]
        else:
            p["inventory"].append(item)
        repaired[sn] = item
    for key in FLOORS:
        p["currency"][key] = max(coins[key],p["currency"][key])
        if "remain_"+key in result:
            result["remain_"+key] = p["currency"][key]
    if "remaind_gem" in result:
        result["remaind_gem"] = p["currency"]["gem"]
    if result.get("return_type") in (303,307,350) and "remain_count" in result:
        result["remain_count"] = p["currency"]["bone"]
    if not repaired:
        return

    def sync(obj):
        if isinstance(obj,dict):
            row = repaired.get(obj.get("inven_sn")) if type(obj.get("inven_sn")) is int else None
            if row and obj.get("item_index") == row["item_index"] and "item_count" in obj:
                obj["item_count"] = row["item_count"]
            for value in obj.values():
                sync(value)
        elif isinstance(obj,list):
            for x in obj:
                sync(x)
    sync(result)


def request_board(p, packet, now):
    if not local():
        raise ValueError("Not a solo character")
    tap = packet.get("tap",0)
    if type(tap) is not int or tap not in (0,1,2):
        raise ValueError("Bad settings action")
    state = p.get("journey",{})
    # Edition 41 clients expect exactly five fields. Supplying the current
    # revision opts into the sixth field, including on a read-only refresh.
    versioned = "revision" in packet
    revision = state.get("revision",0)
    if versioned and (type(packet["revision"]) is not int or not 0 <= packet["revision"] < 2**63):
        raise ValueError("Bad settings revision")
    if tap and (p.get("character_sn") != 10000 or packet.get("character") != 10000):
        raise ValueError("Personal testing switches only")
    stale = tap and versioned and packet["revision"] != revision
    if tap and not stale:
        # The title screen may be reached after a terminated game. Apply
        # the same expiry rules as BMNet, including untimed story scenes.
        battle = p.get("battle")
        if battle and "expires" in battle:
            from QuestsHandlers import encounters
            if encounters._expired(battle):
                encounters.end(p)
        if p.get("battle") or p.get("quests",{}).get("active"):
            return "BUSY"
        state = p.setdefault("journey",{})
        enabled = tap == 1
        if enabled and not state.get("loan"):
            issue(p,state)
        if not enabled and state.get("loan"):
            reclaim(p,state)
        state["stock"] = enabled
        # Even a legacy Set fences off delayed writes from newer clients.
        revision += 1
        state["revision"] = revision
    stats = {k:(v,0) for k,v in p.get("exp_cards",{}).items()}
    for k,v in p.get(RECORDS,{}).items():
        stats[k]=(v["wins"],v["badges"])
    from Shop_Handler.budget import balance
    budget=balance(p)
    status = "Unlimited" if budget.get("unlimited") else "$%d.%02d left today" % divmod(budget["remaining_cents"],100)
    fields = ["STALE" if stale else "41",str(int(bool(state.get("loan")))),status,
              ",".join(f"{k}:{a}:{b}" for k,(a,b) in sorted(stats.items()) if k.isdecimal()),
              str(len(state.get("loan",{}).get("slots",{})))]
    if versioned:
        fields.append(str(revision))
    return "|".join(fields)
