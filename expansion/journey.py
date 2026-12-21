"""Solo journal and first-time boss challenges. Retire legacy test loans."""
import csv
from functools import lru_cache
import os
from pathlib import Path

from . import rift_forge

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


def retire_test_settings(p):
    """Reclaim only tracked temporary stock; retain earned rewards and marks.

    Called inside the existing save transaction. Repeated calls are harmless.
    """
    state = p.get("journey")
    if not state or not ("loan" in state or state.get("stock")):
        return False
    reclaim(p, state)
    state["stock"] = False
    state["revision"] = state.get("revision", 0) + 1
    return True


def request_board(p, packet, now):
    if not local():
        raise ValueError("Not a solo character")
    tap = packet.get("tap",0)
    if type(tap) is not int or tap not in (0,1,2):
        raise ValueError("Bad settings action")
    versioned = "revision" in packet
    if versioned and (type(packet["revision"]) is not int or not 0 <= packet["revision"] < 2**63):
        raise ValueError("Bad settings revision")
    # Old clients may still submit their previous switches. Neither action
    # can issue supplies; reply with the current disabled state.
    retire_test_settings(p)
    revision = p.get("journey", {}).get("revision", 0)
    stats = {k:(v,0) for k,v in p.get("exp_cards",{}).items()}
    for k,v in p.get(RECORDS,{}).items():
        stats[k]=(v["wins"],v["badges"])
    from Shop_Handler.budget import balance
    budget=balance(p)
    status = "$%d.%02d left today" % divmod(budget["remaining_cents"],100)
    fields = ["41","0",status,
              ",".join(f"{k}:{a}:{b}" for k,(a,b) in sorted(stats.items()) if k.isdecimal()),"0"]
    if versioned:
        fields.append(str(revision))
    return "|".join(fields)
