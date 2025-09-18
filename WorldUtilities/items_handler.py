# items_handler.py — Items / crafting / sockets / upgrade / collections / presets handlers
# Drop‑in rewrite with a local ItemType resolver (fixes empty Hone list when item_type=0)

from typing import Dict, Any, List, Optional
import os
import csv

from player_db import db

# --------------------------------------------------------------------------------------
# Paths / CSVs
# --------------------------------------------------------------------------------------
# Keep the same fallback directory logic the project uses: DB_Data under the server root.
# (ire_server.py sets IRE_DB_DATA_DIR -> <server>/DB_Data)
SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # up one level from WorldUtilities
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
ITEM_CSV   = os.path.join(DB_DIR, "SystemData_Item.csv")

_ITEMTYPE_MTIME = 0.0
_ITEMTYPE_CACHE: Dict[int, int] = {}

def item_type_num_for_index(item_index: int) -> int:
    """
    Resolve numeric item_type for a given Index using SystemData_Item.csv.
    - WeaponUpgrade -> 301
    - ArmorUpgrade  -> 302
    - otherwise     -> 0
    Optional safety: any item with UpgradeExp > 0 is treated as 301 so the list isn’t empty.
    """
    global _ITEMTYPE_MTIME, _ITEMTYPE_CACHE
    try:
        if not os.path.isfile(ITEM_CSV):
            return 0
        m = os.path.getmtime(ITEM_CSV)
        if not _ITEMTYPE_CACHE or m > _ITEMTYPE_MTIME:
            cache: Dict[int, int] = {}
            with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        idx = int(float(row.get("Index", "0")))
                    except Exception:
                        continue
                    t = (row.get("Type") or row.get("ItemType") or "").strip().lower()
                    code = 0
                    if t == "weaponupgrade":
                        code = 301
                    elif t == "armorupgrade":
                        code = 302
                    else:
                        # safety fallback based on UpgradeExp
                        try:
                            up = int(float((row.get("UpgradeExp") or "0") or 0))
                        except Exception:
                            up = 0
                        if up > 0:
                            code = 301
                    cache[idx] = int(code)
            _ITEMTYPE_CACHE = cache
            _ITEMTYPE_MTIME = m
        return int(_ITEMTYPE_CACHE.get(int(item_index), 0))
    except Exception:
        return 0
# --------------------------------------------------------------------------------------
# OK envelope / helpers
# --------------------------------------------------------------------------------------
def _ok_base() -> Dict[str, Any]:
    return {"error_code": 0, "result": 0, "success": True, "status": 0}

def _as_int(v, default=0) -> int:
    try:
        return int(v)
    except Exception:
        return int(default)

# InventoryData / ItemData builders the client expects
def _build_itemdata(inven_sn: int, item_index: int, item_type: int, item_count: int) -> Dict[str, Any]:
    return {
        "inven_sn":   int(inven_sn),
        "item_index": int(item_index),
        "item_type":  int(item_type),
        "item_count": int(item_count),
    }

def _build_inventorydata(slot: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not slot:
        return {
            "inven_sn": 0, "is_lock": False, "item_index": 0, "item_count": 0, "item_state": 0,
            "awake_count": 0, "trust_count": 0, "item_exp": 0, "item_level": 0,
            "transcendence_exp": 0, "transcendence_level": 0,
            "items_socket": [], "items_skill": [],
        }
    return {
        "inven_sn": int(slot.get("inven_sn", 0)),
        "is_lock": bool(slot.get("is_lock", False)),
        "item_index": int(slot.get("item_index", 0)),
        "item_count": int(slot.get("item_count", 0)),
        "item_state": int(slot.get("item_state", 0)),
        "awake_count": int(slot.get("awake_count", 0)),
        "trust_count": int(slot.get("trust_count", 0)),
        "item_exp": int(slot.get("item_exp", 0)),
        "item_level": int(slot.get("item_level", 0)),
        "transcendence_exp": int(slot.get("transcendence_exp", 0)),
        "transcendence_level": int(slot.get("transcendence_level", 0)),
        "items_socket": list(slot.get("items_socket", [])),
        "items_skill": list(slot.get("items_skill", [])),
    }

def _find_slot(inv: List[Dict[str, Any]], sn: int) -> Optional[Dict[str, Any]]:
    sn = _as_int(sn)
    for s in inv:
        if _as_int(s.get("inven_sn", 0)) == sn:
            return s
    return None

def _ensure_sockets(slot: Dict[str, Any], upto_count: int) -> None:
    sockets = slot.get("items_socket")
    if not isinstance(sockets, list):
        sockets = []
    cur = len(sockets)
    for i in range(cur, max(cur, upto_count)):
        sockets.append({"socket_arr": i, "socket_index": 0, "isfree": True})
    slot["items_socket"] = sockets

def _rng_like(n: int) -> int:
    n = (n ^ 0x9E3779B9) & 0xFFFFFFFF
    n = (n * 2654435761) & 0xFFFFFFFF
    return n

def _skill_rolls(item_index: int, inven_sn: int, count: int = 3) -> List[Dict[str, int]]:
    base = _rng_like(item_index ^ (inven_sn & 0xFFFF))
    out = []
    for i in range(count):
        base = _rng_like(base + i*17)
        skill_index = 1000 + (base % 500)
        skill_point = 1 + (base % 5)
        out.append({"skill_index": int(skill_index), "skill_point": int(skill_point)})
    return out

# --------------------------------------------------------------------------------------
# CSV-backed caches: Upgrade params, Buy/Sell price, ItemType resolver
# --------------------------------------------------------------------------------------
_UPG_MTIME = 0.0
_UPG_CACHE: Dict[int, Dict[str, int]] = {}  # idx -> {"cost": UpgradeExp, "next": UpgradeIndex}

def _load_upgrade_params_cache() -> None:
    """Index -> {cost:UpgradeExp, next:UpgradeIndex} for both upgrade chains and stone EXP."""
    global _UPG_MTIME, _UPG_CACHE
    if not os.path.isfile(ITEM_CSV):
        _UPG_CACHE = {}; _UPG_MTIME = 0.0
        return
    try:
        m = os.path.getmtime(ITEM_CSV)
        if m <= _UPG_MTIME and _UPG_CACHE:
            return
        cache: Dict[int, Dict[str, int]] = {}
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                except Exception:
                    continue
                try:
                    cost = int(float((row.get("UpgradeExp") or "0") or 0))
                except Exception:
                    cost = 0
                try:
                    nxt = int(float((row.get("UpgradeIndex") or "0") or 0))
                except Exception:
                    nxt = 0
                cache[idx] = {"cost": max(0, cost), "next": max(0, nxt)}
        _UPG_CACHE = cache
        _UPG_MTIME = m
    except Exception:
        _UPG_CACHE = {}

def _upgrade_cost(idx: int) -> int:
    _load_upgrade_params_cache()
    rec = _UPG_CACHE.get(int(idx))
    return int(rec["cost"]) if rec else 0

def _upgrade_next(idx: int) -> int:
    _load_upgrade_params_cache()
    rec = _UPG_CACHE.get(int(idx))
    return int(rec["next"]) if rec else 0

def _material_exp(idx: int) -> int:
    """
    EXP granted by an upgrade material. Many stones have UpgradeExp>0 in the CSV.
    Example: index 97029 in your dataset has a large UpgradeExp value (stone).  :contentReference[oaicite:3]{index=3}
    """
    return _upgrade_cost(idx)

# --------- Sell/Buy price ----------
_PRICE_CACHE: Dict[int, int] = {}
def _load_price_csv():
    """Index -> SellPrice"""
    global _PRICE_CACHE
    if not os.path.isfile(ITEM_CSV):
        _PRICE_CACHE = {}
        return
    try:
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cache = {}
            for row in reader:
                try:
                    idx = int(float(row.get("Index","0"))); price = int(float(row.get("SellPrice","0")))
                except Exception:
                    continue
                cache[idx] = max(0, price)
            _PRICE_CACHE = cache
    except Exception:
        _PRICE_CACHE = {}

def _sell_price_one(item_index: int) -> int:
    if not _PRICE_CACHE:
        _load_price_csv()
    if item_index in _PRICE_CACHE:
        return int(_PRICE_CACHE[item_index])
    tail = abs(int(item_index)) % 1000
    return int((tail + 50) * 5)

_BUY_PRICE_CACHE: Dict[int, int] = {}
def _load_buy_price_csv():
    """Index -> BuyPrice (gem) for quick material buys."""
    global _BUY_PRICE_CACHE
    if not os.path.isfile(ITEM_CSV):
        _BUY_PRICE_CACHE = {}
        return
    try:
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cache = {}
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                    price = int(float(row.get("BuyPrice", "0")))
                except Exception:
                    continue
                cache[idx] = max(0, price)
            _BUY_PRICE_CACHE = cache
    except Exception:
        _BUY_PRICE_CACHE = {}

def _buy_price_one(item_index: int) -> int:
    if not _BUY_PRICE_CACHE:
        _load_buy_price_csv()
    return int(_BUY_PRICE_CACHE.get(int(item_index), 0))

# --------- ItemType resolver (NEW) ----------
# Minimal name→number map needed by the client Hone filter.
# Anything with UpgradeExp>0 is treated as WeaponUpgrade (301) as a safe fallback.
_TYPE_MTIME = 0.0
_TYPE_CACHE: Dict[int, int] = {}  # Index -> numeric ItemType

_ITEMTYPE_NAME_TO_NUM = {
    "weaponupgrade": 301,
    "armorupgrade": 302,
    "weapon_upgrade": 301,
    "armor_upgrade": 302,
    "weapon-upgrade": 301,
    "armor-upgrade": 302,
    # Optional generic types (not used by Hone but harmless to keep)
    "weapon": 1, "armor": 2, "accessory": 3, "expendable": 4, "shard": 5,
}

def _load_type_cache() -> None:
    """Build Index -> ItemType code from CSV Type column; fallback by UpgradeExp>0."""
    global _TYPE_MTIME, _TYPE_CACHE
    if not os.path.isfile(ITEM_CSV):
        _TYPE_CACHE = {}; _TYPE_MTIME = 0.0
        return
    try:
        m = os.path.getmtime(ITEM_CSV)
        if m <= _TYPE_MTIME and _TYPE_CACHE:
            return
        cache: Dict[int, int] = {}
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                except Exception:
                    continue
                typ = (row.get("Type") or row.get("ItemType") or "").strip().lower()
                norm = typ.replace(" ", "").replace("-", "").replace("_", "")
                code = int(_ITEMTYPE_NAME_TO_NUM.get(norm, 0))
                if code == 0:
                    # Fallback: if it grants upgrade EXP, we treat it as a WeaponUpgrade stone.
                    try:
                        up = int(float((row.get("UpgradeExp") or "0") or 0))
                    except Exception:
                        up = 0
                    if up > 0:
                        code = 301
                cache[idx] = code
        _TYPE_CACHE = cache
        _TYPE_MTIME = m
    except Exception:
        _TYPE_CACHE = {}



# --------------------------------------------------------------------------------------
# Leveling helpers
# --------------------------------------------------------------------------------------
MAX_ITEM_LEVEL = 20
XP_PER_LEVEL   = 100

def _add_exp_and_level(slot: Dict[str, Any], exp_gain: int) -> None:
    cur_exp   = int(slot.get("item_exp", 0))
    cur_level = int(slot.get("item_level", 0))
    cur_exp += max(0, int(exp_gain))
    while cur_level < MAX_ITEM_LEVEL and cur_exp >= XP_PER_LEVEL:
        cur_exp  -= XP_PER_LEVEL
        cur_level += 1
    if cur_level >= MAX_ITEM_LEVEL:
        cur_level = MAX_ITEM_LEVEL
        cur_exp   = 0
    slot["item_exp"]   = cur_exp
    slot["item_level"] = cur_level

# ======================================================================================
# Handlers
# ======================================================================================

def handle_item_change(udid: str, inven_sn: int, new_item_index: int) -> Dict[str, Any]:
    sn = _as_int(inven_sn)
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        for slot in inv:
            if _as_int(slot.get("inven_sn", 0)) == sn:
                slot["item_index"] = _as_int(new_item_index)
                break
        db._save()
    out = _ok_base()
    out["inven_sn"] = sn
    return out

def handle_item_upgrade(udid: str, inven_sn: int, item_index: int, level_point: int,
                        ugr_stone: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Req_ItemUpgrade (80211) -> Res_ItemUpgrade (80212)
    - Each material contributes its UpgradeExp from CSV (via _material_exp).
    - Consume materials by inven_sn; accumulate EXP; walk item UpgradeIndex chain while pool >= cost.
    - Return leftover EXP in the slot and echo remaining stones as ItemData[].
    """
    total_exp_from_stones = 0
    remain_stone: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        inv = p.get("inventory") or []

        # Consume materials and compute EXP pool contribution
        for mat in (ugr_stone or []):
            msn  = _as_int(mat.get("inven_sn", 0))
            midx = _as_int(mat.get("item_index", 0))
            mtyp = _as_int(mat.get("item_type", 0))
            usec = max(0, _as_int(mat.get("item_count", 0)))

            if usec > 0:
                total_exp_from_stones += _material_exp(midx) * usec
                slot = _find_slot(inv, msn)
                if slot and _as_int(slot.get("item_index", 0)) == midx:
                    new_cnt = max(0, _as_int(slot.get("item_count", 0)) - usec)
                    if new_cnt <= 0:
                        try: inv.remove(slot)
                        except Exception: pass
                        remain_cnt = 0
                    else:
                        slot["item_count"] = new_cnt
                        remain_cnt = new_cnt
                else:
                    remain_cnt = 0
            else:
                slot = _find_slot(inv, msn)
                remain_cnt = _as_int(slot.get("item_count", 0)) if slot and _as_int(slot.get("item_index", 0)) == midx else 0

            remain_stone.append(_build_itemdata(msn, midx, mtyp, remain_cnt))

        # Walk the upgrade chain
        target_slot = _find_slot(inv, _as_int(inven_sn))
        cur_idx = _as_int(target_slot.get("item_index", item_index)) if target_slot else _as_int(item_index)
        pool = max(0, _as_int(level_point, 0)) + max(0, total_exp_from_stones)

        steps = 0
        while True:
            cost = _upgrade_cost(cur_idx)
            nxt  = _upgrade_next(cur_idx)
            if cost <= 0 or nxt <= 0: break
            if pool < cost: break
            pool -= cost
            cur_idx = nxt
            steps += 1
            if steps > 100: break  # safety

        # Persist new index and leftover exp
        if target_slot:
            target_slot["item_index"] = int(cur_idx)
            target_slot.setdefault("item_exp", 0)
            target_slot["item_exp"] = int(pool)
            target_slot.setdefault("item_level", 0)
            target_slot.setdefault("transcendence_exp", 0)
            target_slot.setdefault("transcendence_level", 0)
            target_slot.setdefault("items_socket", [])
            target_slot.setdefault("items_skill", [])
            db._save()

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "remain_stone": remain_stone,
        "upgrade_item": _build_inventorydata(target_slot if 'target_slot' in locals() else None),
    })
    return out

def handle_item_upgrade_exp(udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Req_ItemUpgradeExp (80255) -> Res_ItemUpgradeExp (80256)
    - Convert materials to EXP (25 each), remove them, add EXP to slot, return result_item (ItemData[]).
    """
    total_units = 0
    consumed: List[Dict[str, Any]] = []
    for m in (materials or []):
        cnt = _as_int(m.get("item_count", 0))
        if cnt <= 0: continue
        di = db.consume_item(udid, _as_int(m.get("item_index", 0)), cnt)
        if di:
            consumed.append(di)
            total_units += cnt

    exp_gain = 25 * total_units

    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p.get("inventory", []), inven_sn)
        if slot:
            _add_exp_and_level(slot, exp_gain)
            db._save()
        result_item = ([_build_itemdata(
            _as_int(slot.get("inven_sn", 0)),
            _as_int(slot.get("item_index", 0)),
            0,  # not used by client here
            _as_int(slot.get("item_count", 0)),
        )] if slot else [])

    with db.lock:
        p = db.get_player(udid)
        remain_exp = _as_int(p.get("character_exp", 0))

    out = _ok_base()
    out.update({"remain_exp": int(remain_exp), "result_item": result_item})
    return out

def handle_item_sell(udid: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    gain = 0
    remain: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        by_sn = {int(s.get("inven_sn", 0)): s for s in inv}
        for it in (items or []):
            sn  = _as_int(it.get("inven_sn", 0))
            idx = _as_int(it.get("item_index", 0))
            cnt = _as_int(it.get("item_count", 0))
            if cnt <= 0: continue
            slot = by_sn.get(sn)
            if slot and _as_int(slot.get("item_index", 0)) == idx and _as_int(slot.get("item_count", 0)) >= cnt:
                gain += _sell_price_one(idx) * cnt
                new_cnt = _as_int(slot.get("item_count", 0)) - cnt
                if new_cnt <= 0:
                    try: inv.remove(slot)
                    except Exception: pass
                    by_sn.pop(sn, None)
                else:
                    slot["item_count"] = new_cnt
                    remain.append(_build_itemdata(sn, idx, _as_int(it.get("item_type", 0)), new_cnt))
        db._save()
    cur = db.adjust_currency(udid, gold=gain)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "remain_item": remain})
    return out

def handle_use_consumable(udid: str, use_type: int, trade_type: int) -> Dict[str, Any]:
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_count": 0,
        "return_type": int(use_type),
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
    })
    return out

def handle_item_enchant_reg(udid: str, inven_sn: int, item_index: int,
                            shard_inven_sn: int, shard_item_index: int, shard_slot_num: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, max(1, _as_int(shard_slot_num)+1))
            s = slot["items_socket"][_as_int(shard_slot_num)]
            s["socket_arr"] = _as_int(shard_slot_num)
            s["socket_index"] = _as_int(shard_item_index)
            s["isfree"] = False
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "remain_item": _build_inventorydata(slot if 'slot' in locals() else None),
        "remain_shard": _build_inventorydata(_find_slot(db.get_player(udid)["inventory"], shard_inven_sn)),
    })
    return out

def handle_item_enchant_del(udid: str, inven_sn: int, item_index: int,
                            shard_item_index: int, shard_slot_num: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, max(1, _as_int(shard_slot_num)+1))
            s = slot["items_socket"][_as_int(shard_slot_num)]
            s["socket_arr"] = _as_int(shard_slot_num)
            s["socket_index"] = 0
            s["isfree"] = True
            db._save()
    shard_added = db.add_item(udid, _as_int(shard_item_index), 1, equipped=False)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "remain_item": _build_inventorydata(slot if 'slot' in locals() else None),
        "new_shard": _build_inventorydata(shard_added),
    })
    return out

def handle_recipe_unlocked_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        recipes = p.get("recipes", [])
        if not isinstance(recipes, list):
            recipes = []
            p["recipes"] = recipes
            db._save()
    out = _ok_base()
    out["recipe_indexes"] = list(recipes)
    return out

def handle_recipe_unlock(udid: str, index: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        arr = p.get("recipes", [])
        if not isinstance(arr, list):
            arr = []
            p["recipes"] = arr
        if int(index) not in arr:
            arr.append(int(index))
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"index": int(index), "remain_gem": int(cur.get("gem", 0))})
    return out

def handle_set_inventory_slot(udid: str, buy_type: int, add_count: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        cur_idx = int(p.get("inven_index", 0))
        new_idx = cur_idx + max(0, int(add_count))
        p["inven_index"] = new_idx
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"inven_index": new_idx, "remain_gem": int(cur.get("gem", 0)), "remain_gold": int(cur.get("gold", 0))})
    return out

def handle_inventory_reg_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        reg = p.get("inventory_reg_list", [])
        if not isinstance(reg, list):
            reg = []
            p["inventory_reg_list"] = reg
            db._save()
    out = _ok_base()
    out["inventory_reg_list"] = list(reg)
    return out

def handle_buy_shard_slot(udid: str, inven_sn: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, len(slot.get("items_socket", [])) + 1)
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"remain_gem": int(cur.get("gem", 0)), "item_info": _build_inventorydata(slot if 'slot' in locals() else None)})
    return out

def handle_change_item_skill(udid: str, inven_sn: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            item_idx = _as_int(slot.get("item_index", 0))
            slot["items_skill"] = _skill_rolls(item_idx, _as_int(slot.get("inven_sn", 0)), 3)
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"remain_gem": int(cur.get("gem", 0)), "item_info": _build_inventorydata(slot if 'slot' in locals() else None)})
    return out

def _box_reward_index(box_idx: int) -> int:
    pool = [56350, 61350, 66350, 71350, 76350]
    h = _rng_like(int(box_idx))
    return pool[h % len(pool)]

def handle_get_item_in_box(udid: str, inven_sn: int, item_index: int) -> Dict[str, Any]:
    remain_slot_snapshot = None
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        slot = _find_slot(inv, inven_sn)
        if slot and _as_int(slot.get("item_index", 0)) == _as_int(item_index):
            cnt = _as_int(slot.get("item_count", 0)) - 1
            if cnt <= 0:
                try: inv.remove(slot)
                except Exception: pass
                remain_slot_snapshot = {
                    "inven_sn": _as_int(inven_sn), "is_lock": False,
                    "item_index": _as_int(item_index), "item_count": 0, "item_state": 0
                }
            else:
                slot["item_count"] = cnt
                remain_slot_snapshot = slot
            db._save()
        else:
            remain_slot_snapshot = {
                "inven_sn": _as_int(inven_sn), "is_lock": False,
                "item_index": _as_int(item_index), "item_count": 0, "item_state": 0
            }
    reward_idx = _box_reward_index(int(item_index))
    reward = db.add_item(udid, reward_idx, 1, equipped=False)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "get_item": _build_inventorydata(reward),
        "remain_item": _build_inventorydata(remain_slot_snapshot),
    })
    return out

def handle_add_preset_slot(udid: str, add_count: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        cur_cnt = int(p.get("preset_slots", 0))
        new_cnt = cur_cnt + max(0, int(add_count))
        p["preset_slots"] = new_cnt
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "remain_presetslot_count": int(new_cnt)})
    return out

def handle_bonus_reset(udid: str, bonusreset_item: Dict[str, Any], materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    del_list: List[Dict[str, Any]] = []
    for m in (materials or []):
        del_item = db.consume_item(udid, _as_int(m.get("item_index", 0)), _as_int(m.get("item_count", 1)))
        if del_item:
            del_list.append(del_item)
    main_sn = _as_int((bonusreset_item or {}).get("inven_sn", 0))
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], main_sn)
        if slot:
            slot["items_skill"] = []
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "bonusreset_material_result": del_list,
        "bonusreset_item_result": _build_inventorydata(slot if 'slot' in locals() else None),
    })
    return out

# ---- Collections
def handle_collection_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        col = p.get("collections")
        if not isinstance(col, dict):
            col = {"completed": [], "points": 0}
            p["collections"] = col
            db._save()
        completed = list(dict.fromkeys(int(x) for x in col.get("completed", [])))
        points    = int(col.get("points", 0))
    out = _ok_base()
    out.update({"collection_list": completed, "collection_point": points})
    return out

def handle_collection_success(udid: str, index: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        col = p.get("collections")
        if not isinstance(col, dict):
            col = {"completed": [], "points": 0}
            p["collections"] = col
        if int(index) not in col["completed"]:
            col["completed"].append(int(index))
            col["points"] = int(col.get("points", 0)) + 1
        db._save()
        completed = list(dict.fromkeys(int(x) for x in col.get("completed", [])))
        points    = int(col.get("points", 0))
    out = _ok_base()
    out.update({"index": int(index), "collection_point": points, "collection_list": completed})
    return out

# ---- Transcendence (gold / gem variants share logic)
def handle_item_transcendence(udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    consumed: List[Dict[str, Any]] = []
    for m in materials or []:
        del_item = db.consume_item(udid, _as_int(m.get("item_index", 0)), _as_int(m.get("item_count", 1)))
        if del_item:
            consumed.append(del_item)
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            lvl = int(slot.get("transcendence_level", 0)) + 1
            slot["transcendence_level"] = lvl
            slot["transcendence_exp"]   = 0
            db._save()
    cur = db.get_currency(udid)
    invdata = _build_inventorydata(slot if 'slot' in locals() else None)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "transcendence_item": invdata, "upgrade_item": invdata, "del_item": consumed})
    return out

def handle_item_transcendence_gem(udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    consumed: List[Dict[str, Any]] = []
    for m in materials or []:
        del_item = db.consume_item(udid, _as_int(m.get("item_index", 0)), _as_int(m.get("item_count", 1)))
        if del_item:
            consumed.append(del_item)
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            lvl = int(slot.get("transcendence_level", 0)) + 1
            slot["transcendence_level"] = lvl
            slot["transcendence_exp"]   = 0
            db._save()
    cur = db.get_currency(udid)
    invdata = _build_inventorydata(slot if 'slot' in locals() else None)
    out = _ok_base()
    out.update({"remain_gem": int(cur.get("gem", 0)), "transcendence_item": invdata, "upgrade_item": invdata, "del_item": consumed})
    return out

# ---- Limited shard slot (cap)
MAX_SHARD_SOCKETS = 6
def handle_buy_limit_shard_slot(udid: str, inven_sn: int) -> Dict[str, Any]:
    limit_remain = 0
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            cur_cnt = len(slot.get("items_socket", [])) if isinstance(slot.get("items_socket"), list) else 0
            if cur_cnt < MAX_SHARD_SOCKETS:
                _ensure_sockets(slot, cur_cnt + 1)
                cur_cnt += 1
                db._save()
            limit_remain = max(0, MAX_SHARD_SOCKETS - cur_cnt)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "item_info": _build_inventorydata(slot if 'slot' in locals() else None),
        "limit_remain": int(limit_remain)
    })
    return out

# ---- Lock
def handle_item_lock(udid: str, inven_sn: int, is_lock: Optional[int] = None, lock_state: Optional[int] = None) -> Dict[str, Any]:
    new_state = bool(is_lock if is_lock is not None else lock_state if lock_state is not None else 1)
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            slot["is_lock"] = bool(new_state)
            db._save()
    out = _ok_base()
    out.update({"inven_sn": int(inven_sn), "is_lock": bool(new_state)})
    return out

# ---- Preset sets
def handle_item_set_save(udid: str, itemset_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        if not isinstance(itemset_list, list):
            itemset_list = []
        p["item_sets"] = itemset_list
        if "preset_slots" not in p:
            p["preset_slots"] = 0
        db._save()
        presets = int(p.get("preset_slots", 0))
    out = _ok_base()
    out.update({"itemset_list": itemset_list, "presetslot_count": presets})
    return out

# ---- Quick buy by gem
def handle_item_material_buy(udid: str, item_index: int, buy_count: int) -> Dict[str, Any]:
    idx = _as_int(item_index, 0)
    cnt = max(1, _as_int(buy_count, 1))
    unit = _buy_price_one(idx)
    total = unit * cnt
    cur_after = db.adjust_currency(udid, gem=-total) if total > 0 else db.get_currency(udid)
    added = db.add_item(udid, idx, cnt, equipped=False)
    out = _ok_base()
    out.update({
        "remain_gem":  int(cur_after.get("gem", 0)),
        "remain_gold": int(cur_after.get("gold", 0)),
        "itembuy_data": _build_inventorydata(added),
    })
    return out

# ---- Bonus passive upgrade demo
def handle_bonus_passive_upgrade(udid: str, up_type: int, item_main: Dict[str, Any], item_material: List[Dict[str, Any]]) -> Dict[str, Any]:
    main_sn = _as_int((item_main or {}).get("inven_sn", 0))
    target_slot = None
    with db.lock:
        p = db.get_player(udid)
        if main_sn:
            target_slot = _find_slot(p["inventory"], main_sn)
        if not target_slot and item_main:
            want_idx = _as_int(item_main.get("item_index", 0))
            for s in p["inventory"]:
                if _as_int(s.get("item_index", 0)) == want_idx:
                    target_slot = s; break
        if target_slot:
            skills = target_slot.get("items_skill")
            if not isinstance(skills, list) or not skills:
                target_slot["items_skill"] = _skill_rolls(
                    _as_int(target_slot.get("item_index", 0)),
                    _as_int(target_slot.get("inven_sn", 0)),
                    1
                )
            else:
                skills[0]["skill_point"] = int(skills[0].get("skill_point", 1)) + 1
            db._save()

    consumed: List[Dict[str, Any]] = []
    for m in (item_material or []):
        cnt = _as_int(m.get("item_count", 0))
        if cnt <= 0: continue
        di = db.consume_item(udid, _as_int(m.get("item_index", 0)), cnt)
        if di: consumed.append(di)

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "item_result": _build_inventorydata(target_slot if 'target_slot' in locals() else None),
        "item_material": [
            _build_itemdata(_as_int(d.get("inven_sn", 0)),
                            _as_int(d.get("item_index", 0)),
                            _as_int(d.get("item_type", 0)),
                            _as_int(d.get("item_count", 0))) for d in consumed
        ],
    })
    return out

# ---- Disassemble / Compose
def handle_disassemble_item(udid: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    gain = 0
    removed: List[Dict[str, Any]] = []
    awarded_slots: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        by_sn = {int(s.get("inven_sn", 0)): s for s in inv}
        for it in (items or []):
            sn  = _as_int(it.get("inven_sn", 0))
            idx = _as_int(it.get("item_index", 0))
            cnt = _as_int(it.get("item_count", 0))
            if cnt <= 0: continue
            slot = by_sn.get(sn)
            if slot and _as_int(slot.get("item_index", 0)) == idx and _as_int(slot.get("item_count", 0)) >= cnt:
                new_cnt = _as_int(slot.get("item_count", 0)) - cnt
                if new_cnt <= 0:
                    try: inv.remove(slot)
                    except Exception: pass
                    by_sn.pop(sn, None)
                else:
                    slot["item_count"] = new_cnt
                removed.append(_build_itemdata(sn, idx, _as_int(it.get("item_type", 0)), cnt))
                gain += max(0, _sell_price_one(idx) // 2) * cnt
                token_idx = _box_reward_index(idx)
                awarded_slots.append(db.add_item(udid, token_idx, 1, equipped=False))
        db._save()
    cur = db.adjust_currency(udid, gold=gain) if gain else db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "items_remove": removed,
        "items_get": [_build_inventorydata(s) for s in awarded_slots],
    })
    return out

def handle_compose_item(udid: str,
                        compose_main: Dict[str, Any],
                        compose_sub: List[Dict[str, Any]],
                        compose_material: List[Dict[str, Any]]) -> Dict[str, Any]:
    for m in (compose_material or []):
        cnt = _as_int(m.get("item_count", 0))
        if cnt > 0:
            _ = db.consume_item(udid, _as_int(m.get("item_index", 0)), cnt)
    
    base_idx    = _as_int((compose_main or {}).get("item_index", 0))
    # Use the player's selected target; if zero, keep your old fallback.
    result_idx  = base_idx if base_idx > 0 else _box_reward_index(0)
    result_slot = db.add_item(udid, result_idx, 1, equipped=False)

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "compose_main": _build_itemdata(_as_int((compose_main or {}).get("inven_sn", 0)),
                                        _as_int((compose_main or {}).get("item_index", 0)),
                                        _as_int((compose_main or {}).get("item_type", 0)),
                                        _as_int((compose_main or {}).get("item_count", 1))),
        "compose_sub": [
            _build_itemdata(_as_int(x.get("inven_sn", 0)),
                            _as_int(x.get("item_index", 0)),
                            _as_int(x.get("item_type", 0)),
                            _as_int(x.get("item_count", 1))) for x in (compose_sub or [])
        ],
        "compose_material": [
            _build_itemdata(_as_int(x.get("inven_sn", 0)),
                            _as_int(x.get("item_index", 0)),
                            _as_int(x.get("item_type", 0)),
                            _as_int(x.get("item_count", 1))) for x in (compose_material or [])
        ],
        "compose_result": _build_inventorydata(result_slot),
    })
    return out
