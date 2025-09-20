# Shop_Handler/logic.py
from typing import Dict, Any, List, Tuple
from player_db import db
from WorldUtilities.items_handler import build_inventorydata
import time
from .catalog import shop, next_reset_epoch, reset_due

# ---------- Helpers to build client payloads ----------


BLACKMARKET_COUNT = 6
BLACKMARKET_REFRESH_GEM = 100


def _product_entry(row: dict, count: int, last_buy: int) -> Dict[str, Any]:
    """
    Build one ProductData entry for Res_MyShopInfo and for get_data inside Res_PremiumShopBuyItem.
    re_buy_date must be 0 for unlimited; for limited use the next period start epoch.
    """
    limited   = bool(row.get("limited", False))
    scope     = row.get("scope") or "none"
    limit_cnt = int(row.get("limit_count", 0))
    re_buy_date = 0 if not limited else next_reset_epoch(scope)
    return {
        "index":       int(row["index"]),
        "buy_count":   int(count),
        "re_buy_date": re_buy_date,
        # harmless UX extras (client ignores if unknown)
        "limited":     limited,
        "limit_count": limit_cnt,
        "scope":       scope,
    }

def _ensure_resets(udid: str):
    """
    Drop expired daily/weekly/monthly purchase records so availability refreshes properly.
    """
    db.clean_shop_resets(udid, reset_due)

# ---------- Currency & reward mutations ----------

def _deduct_for_purchase(udid: str, row: dict) -> Dict[str, int]:
    """
    Apply the cost according to row['currency'] and row['final_price'].
    Returns the new currency dictionary.
    """
    cur_name = (row.get("currency") or "").lower()
    price = int(row.get("final_price") or 0)

    if cur_name == "gem":
        return db.adjust_currency(udid, gem=-price)
    if cur_name == "gold":
        return db.adjust_currency(udid, gold=-price)
    if cur_name == "mileage":
        return db.adjust_currency(udid, mileage=-price)
    # 'pay' or 'free' => no in‑game deduction here
    return db.get_currency(udid)

def _grant_reward(udid: str, row: dict) -> Tuple[Dict[str,int], List[Dict[str,Any]]]:
    """
    Apply the reward described by CSV:
      - Gem/Gold/Mileage/Bone ⇒ adjust currency
      - Box/Forge ⇒ grant actual items from Preview list if present; else the BoxDropIndex token
      - Package ⇒ add RewardIndex as a simple item stack (placeholder; no package expansion)
    Returns (new_currency, reward_items_list) where reward_items_list contains InventoryData dicts.
    """
    rtype  = (row.get("reward_type") or "").lower()
    amount = int(row.get("reward_amount") or 0)
    items: List[Dict[str,Any]] = []

    # Currency rewards
    if rtype == "gem" and amount > 0:
        cur = db.adjust_currency(udid, gem=amount)
        return cur, items
    if rtype == "gold" and amount > 0:
        cur = db.adjust_currency(udid, gold=amount)
        return cur, items
    if rtype == "mileage" and amount > 0:
        cur = db.adjust_currency(udid, mileage=amount)
        return cur, items
    if rtype == "bone" and amount > 0:
        cur = db.adjust_currency(udid, bone=amount)
        return cur, items

    # Items / Forge / Box
    if rtype == "box":
        preview = row.get("preview") or []
        count   = int(row.get("box_drop_count") or 1)
        if preview:
            # Give 'count' items from the preview list (deterministic first N; replace with RNG if you prefer)
            for i in range(max(1, count)):
                idx = preview[i % len(preview)]
                slot = db.add_item(udid, idx, 1, equipped=False)
                items.append(build_inventorydata(slot))
            return db.get_currency(udid), items
        # no Preview? fall back to box token
        box_idx = int(row.get("box_drop_index") or 0)
        box_cnt = int(row.get("box_drop_count") or 1)
        if box_idx > 0 and box_cnt > 0:
            slot = db.add_item(udid, box_idx, box_cnt, equipped=False)
            items.append(build_inventorydata(slot))
        return db.get_currency(udid), items

    if rtype == "package":
        ridx = int(row.get("reward_index") or 0)
        rcnt = int(row.get("reward_amount") or 1)
        if ridx > 0:
            slot = db.add_item(udid, ridx, max(1, rcnt), equipped=False)
            items.append(build_inventorydata(slot))
        return db.get_currency(udid), items

    # Unknown/None → no additional rewards
    return db.get_currency(udid), items

# ---------- Public API (called from bmnet_handler) ----------

def build_myshop_info(udid: str) -> Dict[str, Any]:
    """
    Respond to Req_MyShopInfo (PID 80807)
    """
    _ensure_resets(udid)
    purchases = db.get_shop_purchases(udid)  # idx -> {count,last_buy,scope}
    currency  = db.get_currency(udid)

    products: List[Dict[str, Any]] = []
    for idx, row in sorted(shop.by_index.items()):
        if not shop.is_active_and_sold(row):
            continue
        meta = purchases.get(str(idx), {"count":0, "last_buy":0, "scope":"none"})
        products.append(_product_entry(row, meta["count"], meta["last_buy"]))

    return {
        "error_code": 0, "result": 0, "success": True, "status": 0,
        "gem": currency.get("gem", 0),
        "mileage": currency.get("mileage", 0),
        "mileage_remain_sec": 0,
        "product_data": products,
        "products": products,  # some client builds read this name
    }

def buy_shop_item_response(udid: str, index: int) -> Dict[str, Any]:
    """
    Respond to Req_PremiumShopBuyItem (PID 80803)
    """
    _ensure_resets(udid)
    row = shop.get(index)
    if not row or not shop.is_active_and_sold(row):
        cur = db.get_currency(udid)
        return {
            "error_code": 0, "result": 0, "success": True, "status": 0,
            "index": int(index),
            "remain_gem": cur.get("gem", 0),
            "remain_mileage": cur.get("mileage", 0),
            "remain_gold": cur.get("gold", 0),
            "remain_bone": cur.get("bone", 0),
            "del_item": None,
            "reward_items": None,
            "get_data": {"index": int(index), "buy_count": 0, "re_buy_date": 0},
            "server_note": "unknown-or-inactive-index"
        }

    # enforce limited count if any
    purchases = db.get_shop_purchases(udid)
    meta = purchases.get(str(index), {"count":0, "last_buy":0, "scope":"none"})
    count = int(meta.get("count", 0))
    limit = int(row.get("limit_count", 0))
    if row.get("limited", False) and limit > 0 and count >= limit:
        cur = db.get_currency(udid)
        get_data = _product_entry(row, count, meta.get("last_buy", 0))
        return {
            "error_code": 0, "result": 0, "success": True, "status": 0,
            "index": int(index),
            "remain_gem": cur.get("gem", 0),
            "remain_mileage": cur.get("mileage", 0),
            "remain_gold": cur.get("gold", 0),
            "remain_bone": cur.get("bone", 0),
            "del_item": None,
            "reward_items": None,
            "get_data": get_data,
        }

    # 1) charge
    _ = _deduct_for_purchase(udid, row)

    # 2) mileage bonus (CSV 'Mileage' column)
    mile_bonus = int(row.get("mileage_bonus") or 0)
    if mile_bonus > 0:
        _ = db.adjust_currency(udid, mileage=mile_bonus)

    # 3) grant reward (currency and/or items)
    cur_after_reward, reward_items = _grant_reward(udid, row)

    # 4) record purchase count with proper scope
    scope = row.get("scope") or "none"
    new_count, last_buy_ts = db.record_shop_buy(udid, index, scope=scope)

    # 5) build get_data reflecting new state
    get_data = _product_entry(row, new_count, last_buy_ts)

    # 6) final response (fresh currency snapshot)
    cur = db.get_currency(udid)
    return {
        "error_code": 0, "result": 0, "success": True, "status": 0,
        "index": int(index),
        "remain_gem": cur.get("gem", 0),
        "remain_mileage": cur.get("mileage", 0),
        "remain_gold": cur.get("gold", 0),
        "remain_bone": cur.get("bone", 0),
        "del_item": None,
        # IMPORTANT: return a list (not null) if we gave any items; otherwise None
        "reward_items": reward_items if reward_items else None,
        "get_data": get_data,
    }

# Backwards-compatible aliases (so bmnet_handler can import any naming)
myshop_info_response = build_myshop_info
execute_purchase     = buy_shop_item_response

def _rng_like(n: int) -> int:
    n = (n ^ 0x9E3779B9) & 0xFFFFFFFF
    n = (n * 2654435761) & 0xFFFFFFFF
    return n

def _roll_blackmarket_indices(udid: str, count: int = BLACKMARKET_COUNT) -> List[int]:
    """
    Pick a stable set of PremiumShop 'Index' values that are active+sold.
    Client maps these to item visuals/prices from SystemData_PremiumShop.
    """
    pool = [idx for idx, row in sorted(shop.by_index.items()) if shop.is_active_and_sold(row)]
    if not pool:
        return []
    # deterministic per-player-per-day sequence
    seed = 0
    for ch in (udid or ""):
        seed = (seed * 131 + ord(ch)) & 0xFFFFFFFF
    seed = _rng_like(seed + int(time.time() // (24*3600)))  # change daily
    start = seed % len(pool)
    step  = (seed % 7) + 3
    out: List[int] = []
    i = start
    while len(out) < min(count, len(pool)):
        v = pool[i % len(pool)]
        if v not in out:
            out.append(v)
        i += step
    return out

def blackmarket_list_response(udid: str, refresh: bool = False) -> Dict[str, Any]:
    """
    Req_BlackMarketList (82301) -> Res_BlackMarketList (82302)
    Returns { data:[{Index:int},...], remaind_sec:int }.
    """
    now = int(time.time())
    expire_at = next_reset_epoch("daily")
    with db.lock:
        p = db.get_player(udid)
        bm = p.get("blackmarket")
        if not isinstance(bm, dict):
            bm = {}
            p["blackmarket"] = bm
        indices = bm.get("indices")
        cur_exp = int(bm.get("expire_at", 0))
        if refresh or not isinstance(indices, list) or not indices or now >= cur_exp:
            indices = _roll_blackmarket_indices(udid)
            bm["indices"] = indices
            bm["expire_at"] = expire_at
        db._save()
    remain_sec = max(0, int(bm.get("expire_at", expire_at)) - now)
    data = [{"Index": int(ix)} for ix in (indices or [])]
    return {"error_code": 0, "result": 0, "success": True, "status": 0,
            "data": data, "remaind_sec": int(remain_sec)}

def blackmarket_refresh_response(udid: str) -> Dict[str, Any]:
    """
    Req_BlackMarketRefresh (82303) -> Res_BlackMarketRefresh (82304)
    Deduct a small Gem fee and re-roll server-side list (client then calls list again).
    """
    price = int(BLACKMARKET_REFRESH_GEM)
    cur = db.adjust_currency(udid, gem=-price) if price > 0 else db.get_currency(udid)
    with db.lock:
        p = db.get_player(udid)
        bm = p.get("blackmarket")
        if not isinstance(bm, dict):
            bm = {}
            p["blackmarket"] = bm
        # keep daily expiry the same; only swap items
        old_exp = int(bm.get("expire_at", next_reset_epoch("daily")))
        bm["indices"] = _roll_blackmarket_indices(udid)
        bm["expire_at"] = old_exp
        db._save()
    return {"error_code": 0, "result": 0, "success": True, "status": 0,
            "remaind_gem": int(cur.get("gem", 0))}
