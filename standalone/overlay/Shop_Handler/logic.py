# Shop_Handler/logic.py
from typing import Dict, Any, List, Tuple, Optional
from player_db import db
from WorldUtilities.item_handler import _package_entries
from WorldUtilities.items_handler import (
    build_inventorydata, build_itemdata, item_type_num_for_index,
    grant_package_rewards, grant_box_item,
    roll_shop_box_drop,
)
from datetime import datetime, timezone
import random
from expansion import shop_clock
from .catalog import shop, next_reset_epoch, reset_due
from . import budget
from expansion import black_market

# ---------- Helpers to build client payloads ----------


BLACKMARKET_COUNT = 12
BLACKMARKET_REFRESH_GEM = 50
BLACKMARKET_SECONDS = 3600


_ZERO_REBUY_ISO = datetime(1970, 1, 1, tzinfo=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _iso_utc(ts: Optional[int]) -> str:
    """Serialize a UNIX timestamp as ISO8601 UTC (JsonFx -> DateTime)."""
    if not ts or ts <= 0:
        return _ZERO_REBUY_ISO
    try:
        dt = datetime.fromtimestamp(int(ts), tz=timezone.utc).replace(microsecond=0)
    except Exception:
        return _ZERO_REBUY_ISO
    return dt.isoformat().replace("+00:00", "Z")


def _product_entry(row: dict, count: int, last_buy: int) -> Dict[str, Any]:
    """
    Build one ProductData entry for Res_MyShopInfo and for get_data inside Res_PremiumShopBuyItem.
    re_buy_date must be an ISO8601 timestamp when a cooldown/limit applies (JsonFx expects DateTime).
    """
    limited   = bool(row.get("limited", False))
    scope     = row.get("scope") or "none"
    limit_cnt = int(row.get("limit_count", 0))
    free_timer = int(row.get("free_timer", 0) or 0)
    last_buy_ts = int(last_buy or 0)
    now = shop_clock.now()

    cooldown_epoch = 0
    if free_timer > 0 and last_buy_ts > 0:
        next_free = last_buy_ts + free_timer
        if next_free > now:
            cooldown_epoch = next_free

    if limited and limit_cnt > 0 and int(count) >= limit_cnt:
        reset_at = (last_buy_ts + 30 * 86400 if scope == "subscription"
                    else next_reset_epoch(scope))
        if reset_at and reset_at > now:
            cooldown_epoch = max(cooldown_epoch, reset_at)
        elif last_buy_ts:
            cooldown_epoch = max(cooldown_epoch, last_buy_ts)

    return {
        "index":       int(row["index"]),
        "buy_count":   int(count),
        "re_buy_date": _iso_utc(cooldown_epoch),
        # harmless UX extras (client ignores if unknown)
        "limited":     limited,
        "limit_count": limit_cnt,
        "scope":       scope,
    }

def _ensure_resets(udid: str):
    """
    Drop expired daily/weekly/monthly purchase records so availability refreshes properly.
    """
    # Earlier saves marked even one-time starter and level packages as daily.
    # Use the current catalog before deciding which counters to discard.
    player = db.get_player(udid)
    for key, saved in player.get("shop_purchases", {}).items():
        if isinstance(saved, dict) and str(key).isdigit():
            row = shop.by_index.get(int(key))
            if row:
                saved["scope"] = row["scope"]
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

# The MonthlyGuild offers have two lines in SystemData_Package. The first
# goes to the purchaser. The second is an inbox attachment for each guild
# member. The IDs below are the corresponding BMNet.PostSendType values.
GUILD_MAIL_TYPES = {127150: 209, 127151: 210, 127152: 212,
                    127153: 211, 127154: 211, 127155: 211, 127156: 211, 127157: 211}


def _guild_package(udid, index):
    from WorldUtilities.postfriend_handler import _seed_posts_if_empty

    direct, shared = _package_entries(index)
    buyer = db.get_player(udid)
    guild = db.data.get("guilds", {}).get(str(buyer.get("guild_sn", 0)), {})
    # Solo characters can also claim the restored offers on the local server.
    recipients = {udid}
    members = guild.get("members", {})
    from QuestsHandlers.encounters import solo
    if not solo() and str(buyer["character_sn"]) in members:
        recipients.update(uid for uid, player in db.data["players"].items()
                          if str(player.get("character_sn")) in members)
    kind = shared["reward_type"].lower()
    amount = shared["reward_amount"]
    if kind == "item":
        attachment = {"items": [dict(item_index=shared["item_index"], item_count=amount)]}
    else:
        attachment = {kind: amount}
    now = shop_clock.now()
    for uid in recipients:
        _seed_posts_if_empty(uid)
        posts = db.get_player(uid)["posts"]
        sn = 1 + max((post["post_sn"] for post in posts), default=0)
        posts.append(dict(attachment, title=buyer["character_name"], post_sn=sn,
                          post_type=GUILD_MAIL_TYPES[index], is_attach_received=False,
                          created_at=now, expire_at=0))
    if direct["reward_type"] == "Item":
        return [(direct["item_index"], direct["reward_amount"])], {}
    return [], {direct["reward_type"].lower(): direct["reward_amount"]}


def _grant_reward(udid: str, row: dict) -> Tuple[Dict[str,int], List[Dict[str,Any]]]:
    """Apply the reward described by CSV and return (currency_after, reward_items)."""
    rtype  = (row.get("reward_type") or "").lower()
    amount = int(row.get("reward_amount") or 0)
    reward_items: List[Dict[str, Any]] = []
    currency_delta = {"gem": 0, "gold": 0, "bone": 0, "mileage": 0}
    # db.add_item returns only its last slot. The client needs every changed
    # stack, including the amount added to a partially filled one.
    inventory = db.get_player(udid)["inventory"]
    before = {slot["inven_sn"]: slot["item_count"] for slot in inventory}

    # Currency rewards (direct)
    if rtype in ("gem", "gold", "mileage", "bone") and amount > 0:
        currency_delta[rtype] += amount

    elif rtype == "box":
        drop_source = int(row.get("box_drop_index") or 0)
        if drop_source <= 0:
            drop_source = int(row.get("reward_index") or 0) or int(row.get("index") or 0)
        draw_count = max(1, int(row.get("box_drop_count") or 1))
        drop_items, drop_currency = roll_shop_box_drop(row["index"], drop_source, draw_count)
        for cur, val in drop_currency.items():
            if cur in currency_delta:
                currency_delta[cur] += int(val)
        for item_idx, cnt in drop_items:
            grant_box_item(udid, item_idx, cnt, forge=True)

    elif rtype == "package":
        pkg_idx = int(row.get("reward_index") or 0) or int(row.get("index") or 0)
        pkg_count = max(1, amount or 1)
        if pkg_idx in GUILD_MAIL_TYPES:
            pkg_items, pkg_currency = _guild_package(udid, pkg_idx)
        else:
            pkg_items, pkg_currency = grant_package_rewards(udid, pkg_idx, pkg_count)
        for cur, val in pkg_currency.items():
            if cur in currency_delta:
                currency_delta[cur] += int(val)
        for item_idx, cnt in pkg_items:
            db.add_item(udid, int(item_idx), int(cnt), equipped=False)

    elif rtype == "item":
        ridx = int(row.get("reward_index") or 0)
        rcnt = max(1, amount or 1)
        if ridx > 0:
            db.add_item(udid, ridx, rcnt, equipped=False)

    if row["index"] == 125101:  # expansion keys listed in the English grant description
        db.add_item(udid, 97400, 2)

    for slot in inventory:
        added = slot["item_count"] - before.get(slot["inven_sn"], 0)
        if added > 0:
            reward_items.append(build_inventorydata(dict(slot, get_item_count=added)))

    # Apply any accumulated currency changes (box/package may award currency)
    if any(currency_delta.values()):
        cur = db.adjust_currency(
            udid,
            gem=currency_delta["gem"],
            gold=currency_delta["gold"],
            bone=currency_delta["bone"],
            mileage=currency_delta["mileage"],
        )
    else:
        cur = db.get_currency(udid)

    return cur, reward_items

# ---------- Public API (called from bmnet_handler) ----------

def free_draw_remaining(player):
    """Seconds until the next free forge draw, also shown in camp."""
    last = player.get("shop_free_draws", {}).get("126300", 0)
    duration = (shop.get(126300) or {}).get("free_timer", 0)
    return max(0, int(last) + int(duration) - shop_clock.now())


def build_myshop_info(udid: str) -> Dict[str, Any]:
    """
    Respond to Req_MyShopInfo (PID 80807)
    """
    _ensure_resets(udid)
    purchases = db.get_shop_purchases(udid)  # idx -> {count,last_buy,scope}
    currency  = db.get_currency(udid)

    free_draws = db.get_player(udid).get("shop_free_draws", {})
    products: List[Dict[str, Any]] = []
    for idx, row in sorted(shop.by_index.items()):
        if not shop.is_active_and_sold(row):
            continue
        meta = purchases.get(str(idx), {"count":0, "last_buy":0, "scope":"none"})
        products.append(_product_entry(row, meta["count"], free_draws.get(str(idx), meta["last_buy"])))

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
        return {"error_code": 9995}
    from expansion.shop100 import LEVEL_PACKS
    if index in LEVEL_PACKS:
        xp = int(db.get_player(udid)["character_exp"])
        if not row["start_buy_exp"] <= xp <= row["end_buy_exp"]:
            return {"error_code": 9995}
    from expansion import festival
    row=festival.quote(db.get_player(udid),row)
    if row is None:
        return {"error_code": 9995}
    market = None
    if row["category"] == "BlackMarket":
        market = db.get_player(udid).get("blackmarket")
        if not isinstance(market, dict) or not isinstance(market.get("indices"), list):
            return {"error_code": 820}  # BLACKMARKET_NOT_FOUND
        now = shop_clock.now()
        if _market_expiry(market) <= now:
            return {"error_code": 821}  # BLACKMARKET_CLOSED
        sold = _market_sold(udid, market, now)
        if index not in market["indices"] or index in sold:
            return {"error_code": 822}  # BLACKMARKET_NOT_HAVE_THAT_ITEM
    currency = row.get("currency")
    price = int(row["final_price"])
    if currency not in ("gem", "gold", "mileage", "free", "item", "pay") or price < 0:
        return {"error_code": 9999}
    # enforce limited count if any
    purchases = db.get_shop_purchases(udid)
    meta = purchases.get(str(index), {"count":0, "last_buy":0, "scope":"none"})
    count = int(meta.get("count", 0))
    limit = int(row.get("limit_count", 0))
    if row.get("limited", False) and limit > 0 and count >= limit:
        return {"error_code": 907}
    if row["must_buy_index"] and not purchases.get(str(row["must_buy_index"]), {}).get("count"):
        return {"error_code": 9999}

    # A PartFree forge draw is free once per timer. Extra paid draws
    # must not move the original free-draw deadline.
    timer = row["free_timer"]
    last_free = db.get_player(udid).get("shop_free_draws", {}).get(str(index), meta["last_buy"])
    free = timer > 0 and (not last_free or shop_clock.now() >= last_free + timer)
    if not free and currency in ("gem", "gold", "mileage") and db.get_currency(udid)[currency] < price:
        return {"error_code": {"gem": 302, "gold": 303, "mileage": 326}[currency]}

    # InventoryMgr.SetItem skips item_index zero for purchases without a trade.
    del_item = build_itemdata(0, 0, 0, 0)
    if currency == "pay":
        # Both Android and the local picker hold db.packet() throughout.
        # A later failed grant rolls back this debit with the reward.
        if not budget.charge(db.get_player(udid), row["virtual_cents"]):
            return {"error_code": budget.LIMIT_ERROR}
    elif currency == "item":
        trade = row["buy_index"]
        slot = next((s for s in db.get_player(udid)["inventory"]
                     if s["item_index"] == trade and s["item_count"] >= price
                     and not s.get("item_state") and not s.get("is_lock")), None)
        if not slot:
            return {"error_code": 836}
        result = db.consume_inventory_slot(udid, slot["inven_sn"], price)
        del_item = build_itemdata(slot["inven_sn"], trade, item_type_num_for_index(trade), result["remaining"])
    elif not free:
        _deduct_for_purchase(udid, row)

    # 2) mileage bonus (CSV 'Mileage' column)
    mile_bonus = int(row.get("mileage_bonus") or 0)
    if mile_bonus > 0:
        _ = db.adjust_currency(udid, mileage=mile_bonus)

    # 3) grant reward (currency and/or items)
    cur_after_reward, reward_items = _grant_reward(udid, row)

    if market is not None:
        # The packet transaction commits payment, reward and stock together.
        # Keep the full draw so an empty shop never triggers an early reroll.
        market["sold"] = sold + [index]

    # 4) record purchase count with proper scope
    scope = row.get("scope") or "none"
    new_count, last_buy_ts = db.record_shop_buy(udid, index, scope=scope)

    if row["daily_reward_amount"]:
        db.get_player(udid).setdefault("subscriptions", {})[str(index)] = {
            "start": last_buy_ts // 86400, "last_delivery": last_buy_ts // 86400}
        db._save()

    # 5) build get_data reflecting new state
    if timer:
        last_free = last_buy_ts if free else last_free
        db.get_player(udid).setdefault("shop_free_draws", {})[str(index)] = last_free
        db._save()
    get_data = _product_entry(row, new_count, last_free if timer else last_buy_ts)

    # 6) final response (fresh currency snapshot)
    cur = db.get_currency(udid)
    return {
        "error_code": 0, "result": 0, "success": True, "status": 0,
        "index": int(index),
        "remain_gem": cur.get("gem", 0),
        "remain_mileage": cur.get("mileage", 0),
        "remain_gold": cur.get("gold", 0),
        "remain_bone": cur.get("bone", 0),
        "del_item": del_item,
        "reward_items": reward_items,
        "get_data": get_data,
    }

# Backwards-compatible aliases (so bmnet_handler can import any naming)
myshop_info_response = build_myshop_info
execute_purchase     = buy_shop_item_response


def _market_pool():
    return sorted(idx for idx, row in shop.by_index.items()
                  if row["category"] == "BlackMarket" and shop.is_active_and_sold(row))


def _market_expiry(market):
    try:
        return int(market.get("expire_at", 0))
    except (TypeError, ValueError, OverflowError):
        return 0


def _market_sold(udid, market, now):
    if isinstance(market.get("sold"), list):
        return market["sold"]
    # Pre-64 saves only recorded the last purchase time of each product.
    # Import sales inside this hour once. Fresh rotations always store their
    # own list, even when a paid refresh occurs in the same second as a buy.
    start = _market_expiry(market) - BLACKMARKET_SECONDS
    history = db.get_shop_purchases(udid)
    return [i for i in market["indices"]
            if (purchase := history.get(str(i))) and purchase["count"] > 0
            and start <= purchase["last_buy"] <= now]


def _market_offers(udid, now, *, paid=False):
    """Read a saved rotation or replace it on expiry or confirmed payment."""
    player = db.get_player(udid)
    market = player.get("blackmarket")
    if not isinstance(market, dict):
        market = {}
    previous = market.get("indices")
    if not isinstance(previous, list) or not all(type(i) is int for i in previous):
        previous = []
    pool = _market_pool()
    if not pool:
        return None
    count = min(BLACKMARKET_COUNT, len(set(pool).difference(black_market.HERO_OFFERS)))
    expires = _market_expiry(market)
    # Edition 61 saved six slots. Keep their order and remaining time, even
    # if the player paid for that rotation just before installing the update.
    seen = set(previous)
    valid = (len(previous) in (6, count) and len(previous) == len(seen)
             and seen.issubset(pool) and len(seen.intersection(black_market.HERO_OFFERS)) <= 1)
    if not paid and valid and now < expires:
        migrate = not isinstance(market.get("sold"), list)
        if migrate:
            market["sold"] = _market_sold(udid, market, now)
        expanded = len(previous) < count
        if expanded:
            rng = random.Random(f"{udid}:expand:{expires}:{market.get('salt', 0)}")
            regular = [i for i in pool if i not in seen and i not in black_market.HERO_OFFERS]
            extra = rng.sample(regular, count - len(previous))
            market["indices"] = previous + extra
        # Older markets expired at UTC midnight. Clamp those to one hour.
        if expanded or migrate or expires > now + BLACKMARKET_SECONDS:
            market["expire_at"] = min(expires, now + BLACKMARKET_SECONDS)
            db._save()
        return market

    # Persist a new salt per rotation, including multiple refreshes in one second.
    rng = random.Random(f"{udid}:{now}:{market.get('salt', 0)}")
    indices = black_market.draw(pool, count, previous, rng)
    player["blackmarket"] = {
        "indices": indices, "sold": [], "expire_at": now + BLACKMARKET_SECONDS,
        "salt": rng.getrandbits(32),
    }
    db._save()
    return player["blackmarket"]


def blackmarket_list_response(udid: str, refresh: bool = False) -> Dict[str, Any]:
    # BlackMarketSection opens, polls and reopens with 82301. Its legacy
    # is_refresh_market_list flag never authorizes an early reroll.
    with db.lock:
        now = shop_clock.now()
        market = _market_offers(udid, now)
        if not market:
            return {"error_code": 820}
        return {"error_code": 0, "result": 0, "success": True, "status": 0,
                "data": [{"Index": idx} for idx in market["indices"] if idx not in market["sold"]],
                "remaind_sec": _market_expiry(market) - now}


def blackmarket_refresh_response(udid: str) -> Dict[str, Any]:
    # 82303 is the only paid refresh. REFRESHBLACKMARKET promises a full hour.
    with db.lock:
        if db.get_currency(udid)["gem"] < BLACKMARKET_REFRESH_GEM:
            return {"error_code": 302}
        if not _market_offers(udid, shop_clock.now(), paid=True):
            return {"error_code": 820}
        cur = db.adjust_currency(udid, gem=-BLACKMARKET_REFRESH_GEM)
        return {"error_code": 0, "result": 0, "success": True, "status": 0,
                "remaind_gem": cur["gem"]}


def deliver_subscriptions(udid):
    """One set of attachments per login day, for days 1–29 after activation."""
    from WorldUtilities.postfriend_handler import _seed_posts_if_empty
    p = db.get_player(udid)
    now = shop_clock.now()
    today = now // 86400
    for product, grant in p.get("subscriptions", {}).items():
        index = int(product)
        if not 1 <= today - grant["start"] < 30 or grant["last_delivery"] >= today:
            continue
        row = shop.get(index)
        if not row or not row["daily_reward_amount"]:
            continue
        _seed_posts_if_empty(udid)
        rewards = [{"gem": row["daily_reward_amount"]}]
        if index == 125101:
            rewards += [{"items": [{"item_index": item, "item_count": count}]}
                        for item, count in [(97400, 2), (97200, 10)]]
        elif index == 125102:
            rewards += [{"bone": 600}, {"gold": 100000}]
        posts = p["posts"]
        sn = max((m["post_sn"] for m in posts), default=0)
        for offset, attachment in enumerate(rewards, 1):
            # BMNet.PostSendType and PostBox.cs display "Day N out of 29".
            posts.append(dict(attachment, title="Daily subscription", post_sn=sn + offset,
                              post_type={125100: 9, 125101: 15, 125102: 16}[index],
                              day_count=today - grant["start"],
                              is_attach_received=False, created_at=now, expire_at=0))
        grant["last_delivery"] = today
        db._save()
