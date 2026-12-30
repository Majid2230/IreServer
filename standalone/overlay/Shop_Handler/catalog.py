# Shop_Handler/catalog.py
# Reads DB_Data/SystemData_PremiumShop.csv and exposes normalized shop metadata + period helpers

import csv, os
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional
from .budget import price_cents
from expansion.shop_clock import now as _now
from expansion.shop100 import RETIRED

# Resolve DB_Data relative to this folder; can override with env IRE_DB_DATA_DIR
SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR",
                         os.path.join(SCRIPT_DIR, "..", "DB_Data")))
CSV_PATH   = os.path.join(DB_DIR, "SystemData_PremiumShop.csv")

def _parse_int(v, default=0) -> int:
    try:
        if v is None or v == "": return default
        f = float(v)
        i = int(f)
        return i if abs(f - i) < 1e-6 else int(round(f))
    except Exception:
        return default

def _parse_float(v, default=0.0) -> float:
    try:
        if v is None or v == "": return default
        return float(v)
    except Exception:
        return default

def _parse_dt(s: Optional[str]) -> Optional[datetime]:
    """
    Returns None for sentinel like '1899-12-31 00:00:00' or invalid strings.
    """
    try:
        if not s or s.startswith("1899-12-31"):
            return None
        return datetime.strptime(s.strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except Exception:
        return None

def _parse_preview(s: Optional[str]) -> List[int]:
    """
    Parse the 'Preview' column: comma-separated item indices.
    """
    if not s: return []
    out: List[int] = []
    for tok in s.replace(" ", "").split(","):
        if not tok: continue
        n = _parse_int(tok, 0)
        if n:
            out.append(n)
    return out

def _scope_from_row(subcat: str, limit_buy_count: int) -> str:
    sub = (subcat or "").lower()
    if "daily"   in sub: return "daily"
    if "weekly"  in sub: return "two_day"
    if "monthly" in sub: return "weekly"
    if int(limit_buy_count) > 0: return "once"
    return "none"

def _utc_now():
    return datetime.fromtimestamp(_now(), timezone.utc)


def _today_start():
    now = _utc_now()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)

def _week_start():
    now = _utc_now()
    start = now - timedelta(days=now.weekday())
    return start.replace(hour=0, minute=0, second=0, microsecond=0)

def _month_start():
    now = _utc_now()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

def period_end_epoch(scope: str) -> int:
    if scope == "two_day":
        return (_now() // 172800 + 1) * 172800
    if scope == "daily":
        t = _today_start() + timedelta(days=1)
    elif scope == "weekly":
        t = _week_start() + timedelta(days=7)
    elif scope == "monthly":
        now = _utc_now()
        if now.month == 12:
            t = now.replace(year=now.year + 1, month=1, day=1,
                            hour=0, minute=0, second=0, microsecond=0)
        else:
            t = now.replace(month=now.month + 1, day=1,
                            hour=0, minute=0, second=0, microsecond=0)
    else:
        return 0
    return int(t.timestamp())

def seconds_until_period_end(scope: str) -> int:
    end = period_end_epoch(scope)
    return max(0, end - _now()) if end else 0

def is_reset_due(scope: str, last_buy_ts: int) -> bool:
    if not last_buy_ts: return False
    if scope == "two_day": return _now() // 172800 > last_buy_ts // 172800
    if scope == "subscription": return _now() >= last_buy_ts + 30 * 86400
    dt = datetime.fromtimestamp(int(last_buy_ts), timezone.utc)
    if scope == "daily":   return dt < _today_start()
    if scope == "weekly":  return dt < _week_start()
    if scope == "monthly": return dt < _month_start()
    return False

class ShopCatalog:
    """
    Normalizes each row to:
      {
        index, name,
        currency: 'gem'|'gold'|'mileage'|'pay'|'free'|None,
        price, final_price,
        discount_active: bool,
        limited: bool, limit_count: int, scope: 'none'|'once'|'daily'|'two_day'|'weekly'|'monthly'|'subscription',
        sell: bool,
        sale_window: (start_dt|None, end_dt|None),
        reward_type: 'Gem'|'Gold'|'Mileage'|'Bone'|'Package'|'Box'|'None',
        reward_amount: int,
        daily_reward_amount: int,
        reward_index: int,         # package or direct item
        box_drop_index: int,       # when RewardType == 'Box'
        box_drop_count: int,       # when RewardType == 'Box'
        mileage_bonus: int,
        preview: [int, ...],       # parsed Preview list
      }
    """
    def __init__(self, path: str = CSV_PATH):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}
            self._mtime = 0.0
            return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return

        by: Dict[int, Dict[str, Any]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx   = _parse_int(row.get("Index"))
                    if not idx: continue
                    name  = (row.get("Name") or "").strip()

                    # currency used to pay
                    buy_t = (row.get("BuyType") or "").strip()   # Gold/Gem/Mileage/Pay/Free
                    cur_map = {"Gem":"gem", "Gold":"gold", "Mileage":"mileage",
                               "Pay":"pay", "Free":"free", "Item":"item"}
                    currency = cur_map.get(buy_t, None)

                    # pricing (final price includes event/discount where applicable)
                    buy_price   = _parse_float(row.get("BuyPrice"), 0.0)
                    event_price = _parse_float(row.get("EventBuyPrice"), 0.0)
                    disc_type   = (row.get("DiscountType") or "").upper()
                    disc        = _parse_int(row.get("Discount"), 0)
                    sale_start  = _parse_dt(row.get("SaleStartDate"))
                    sale_end    = _parse_dt(row.get("SaleEndDate"))
                    sale_active = bool(sale_start and sale_end and sale_start <= _utc_now() <= sale_end)

                    if currency in ("gem", "gold", "mileage"):
                        base_price = int(round(buy_price))
                        if sale_active and event_price > 0:
                            final_price = int(round(event_price))
                        elif sale_active and disc_type == "DISCOUNTPRODUCT" and disc > 0:
                            final_price = int(round(base_price * (100 - disc) / 100.0))
                        else:
                            final_price = base_price
                    else:
                        # non in-game currencies keep decimal
                        base_price = round(buy_price, 2)
                        if sale_active and event_price > 0:
                            final_price = round(event_price, 2)
                        elif sale_active and disc_type == "DISCOUNTPRODUCT" and disc > 0:
                            final_price = round(base_price * (100 - disc) / 100.0, 2)
                        else:
                            final_price = base_price

                    # limit window
                    subc  = (row.get("SubCategory") or "").strip()
                    limit = _parse_int(row.get("LimitBuyCount"), 0)
                    # Shop.IsBought checks a future re_buy_date to open the next step.
                    if subc in ("MonthlyStep", "MonthlyGuild") and not limit:
                        limit = 1
                    scope = _scope_from_row(subc, limit)
                    limited = (scope != "none")

                    # sell toggle
                    sell  = _parse_int(row.get("Sell"), 1) == 1

                    # rewards
                    r_type  = (row.get("RewardType") or "").strip()   # Gem/Gold/Mileage/Bone/Package/Box/None
                    r_amt   = _parse_int(row.get("RewardAmount"), 0)
                    r_idx   = _parse_int(row.get("RewardIndex"), 0)
                    r_daily = _parse_int(row.get("DailyRewardAmount"), 0)
                    box_idx = _parse_int(row.get("BoxDropIndex"), 0)
                    box_cnt = _parse_int(row.get("BoxDropCount"), 0)
                    mileage_bonus = _parse_int(row.get("Mileage"), 0)
                    preview = _parse_preview(row.get("Preview"))

                    free_timer = _parse_int(row.get("FreeTimer"), 0)
                    must_buy   = _parse_int(row.get("MustBuyIndex"), 0)
                    start_exp  = _parse_int(row.get("StartBuyExp"), -1)
                    end_exp    = _parse_int(row.get("EndBuyExp"), 0)

                    # Local restoration catalog. Include the retired offers and
                    # their original rewards. A subscription runs for 30 days.
                    virtual_cents = 0
                    if currency == "pay":
                        virtual_cents = price_cents(row["BuyPrice"])
                        base_price = final_price = 0
                        sell = idx not in RETIRED
                        sale_start = sale_end = None
                        sale_active = False
                        if r_daily:
                            limit, limited, scope = 1, True, "subscription"

                    by[idx] = {
                        "index": idx,
                        "name": name,
                        "category": (row.get("Category") or "").strip(),
                        "currency": currency,
                        "buy_index": _parse_int(row.get("BuyIndex")),
                        "price": base_price,
                        "final_price": final_price,
                        "virtual_cents": virtual_cents,
                        "discount_active": sale_active,
                        "limited": limited,
                        "limit_count": int(limit),
                        "scope": scope,
                        "sell": bool(sell),
                        "sale_window": (sale_start, sale_end),
                        "reward_type": r_type,
                        "reward_amount": int(r_amt),
                        "daily_reward_amount": int(r_daily),
                        "reward_index": int(r_idx),
                        "box_drop_index": int(box_idx),
                        "box_drop_count": int(box_cnt),
                        "mileage_bonus": int(mileage_bonus),
                        "preview": preview,
                        "free_timer": int(free_timer),
                        "must_buy_index": int(must_buy),
                        "start_buy_exp": int(start_exp),
                        "end_buy_exp": int(end_exp),
                    }
                except Exception:
                    # swallow bad rows but keep going
                    pass

        self.by_index = by
        self._mtime = m

    def get(self, index: int) -> Optional[Dict[str, Any]]:
        self._load()
        return self.by_index.get(int(index))

    def is_active_and_sold(self, meta: Dict[str, Any]) -> bool:
        if not meta or not meta.get("sell", True):
            return False
        start, end = meta.get("sale_window", (None, None))
        now = _utc_now()
        return (not start or start <= now) and (not end or now <= end)

# Singleton + re‑exports for convenience
shop = ShopCatalog()
next_reset_epoch   = period_end_epoch
reset_due          = is_reset_due
seconds_to_reset   = seconds_until_period_end
