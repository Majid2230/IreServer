from typing import Dict, Any, Optional, List, Tuple
import os, csv, time

from player_db import db  # JSON DB with RLock and atomic save

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
EXP_CSV    = os.path.join(DB_DIR, "SystemData_Expedition.csv")

# Optional guide tip provider
try:
    from guide_Handler import guides
except Exception:
    guides = None

# ===== helpers =====
def _ok() -> Dict[str, Any]:
    return {"error_code": 0, "result": 0, "success": True, "status": 0}

def _as_int(v, default=0) -> int:
    try:
        if v is None: return int(default)
        if isinstance(v, bool): return int(v)
        if isinstance(v, (int,)): return int(v)
        if isinstance(v, float): return int(round(v))
        s = str(v).strip()
        if s == "": return int(default)
        f = float(s); i = int(f)
        return i if abs(f - i) < 1e-6 else int(round(f))
    except Exception:
        return int(default)

def _now() -> int: return int(time.time())

# Large horizon for "infinite" buffs (≈ 50 years)
INFINITE_BUFF_SEC = int(os.environ.get("IRE_INF_BUFF_SEC", 50*365*24*3600))

# =============================================================================
# Expedition catalog
# =============================================================================

class ExpeditionCatalog:
    """
    Row → {
      index,name,type,grade,require_level,upgrade_gold,upgrade_gem,
      play_time,reward_type,buff_type,reward_index,reward_amount,
      npc,npc_comment,plunder_gold,plunder_bone
    }
    """
    def __init__(self, path: str = EXP_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_type_grade: Dict[Tuple[int,int], Dict[str,Any]] = {}
        self.types: List[int] = []
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_type_grade = {}
            self.types = []
            self._mtime = 0.0
            return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return

        self.by_type_grade = {}
        seen = set()
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    t = _as_int(row.get("Type"), 0)
                    g = _as_int(row.get("Grade"), 1)
                    meta = {
                        "index": _as_int(row.get("Index"), 0),
                        "name": (row.get("Name") or "").strip(),
                        "type": t, "grade": g,
                        "require_level": _as_int(row.get("RequireLevel"), 0),
                        "upgrade_gold": _as_int(row.get("UpgradeGold"), 0),
                        "upgrade_gem":  _as_int(row.get("UpgradeGem"), 0),
                        "play_time":    _as_int(row.get("PlayTime"), 0),
                        "reward_type":  (row.get("RewardType") or "").strip(),
                        "buff_type":    _as_int(row.get("BuffType"), 0),
                        "reward_index": _as_int(row.get("RewardIndex"), 0),
                        "reward_amount":_as_int(row.get("RewardAmount"), 0),
                        "npc":          (row.get("NPC") or "").strip(),
                        "npc_comment":  (row.get("NPC_Comment") or "").strip(),
                        "plunder_gold": _as_int(row.get("Plunder_Gold"), 0),
                        "plunder_bone": _as_int(row.get("Plunder_Bone"), 0),
                    }
                    self.by_type_grade[(t,g)] = meta
                    if t: seen.add(t)
                except Exception:
                    pass
        self.types = sorted(list(seen))
        self._mtime = m

    def get(self, t: int, g: int) -> Optional[Dict[str, Any]]:
        self._load(); return self.by_type_grade.get((int(t), int(g)))

    def max_grade(self, t: int) -> int:
        self._load()
        mg = 1
        for (tt, gg) in self.by_type_grade.keys():
            if tt == int(t) and gg > mg: mg = gg
        return mg

    def all_types(self) -> List[int]:
        self._load()
        return self.types if self.types else [1,2,3]

exped = ExpeditionCatalog()

# =============================================================================
# Expedition player state (server-only)  — uses p['exped_state'], not p['expedition']
# =============================================================================
def _ensure_exped_state(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        st = p.get("exped_state")
        if not isinstance(st, dict):
            st = {"levels": {}, "buffs": {}, "last_collect": {}}
            p["exped_state"] = st
        # If a legacy dict was left in p['expedition'] by an older build, ignore it:
        # player_db now migrates it automatically, but this keeps us safe.
        for t in exped.all_types():
            st.setdefault("levels", {}).setdefault(str(int(t)), 1)
        st.setdefault("buffs", {}).setdefault("eco_end_ts", 0)
        st["buffs"].setdefault("temple_end_ts", 0)
        st.setdefault("last_collect", {})
        db._save()
        return st

def _active_buffs_payload(st: Dict[str, Any]) -> List[Dict[str, Any]]:
    now = _now()
    buffs = []
    eco_end = int(st.get("buffs", {}).get("eco_end_ts", 0))
    if eco_end > now:
        buffs.append({"type": 1, "remain_sec": max(0, eco_end - now)})
    temple_end = int(st.get("buffs", {}).get("temple_end_ts", 0))
    if temple_end > now:
        buffs.append({"type": 2, "remain_sec": max(0, temple_end - now)})
    return buffs

def get_character_buffs(udid: str) -> List[Dict[str, Any]]:
    """Convenience for other modules to fetch the visible buff list."""
    st = _ensure_exped_state(udid)
    return _active_buffs_payload(st)

def force_infinite_buffs(udid: str, eco: bool = True, temple: bool = True) -> List[Dict[str, Any]]:
    """Set both buff timers far in the future and persist in player JSON (server-only state)."""
    st = _ensure_exped_state(udid)
    with db.lock:
        horizon = _now() + INFINITE_BUFF_SEC
        if eco:
            st["buffs"]["eco_end_ts"] = horizon
        if temple:
            st["buffs"]["temple_end_ts"] = horizon
        st["buffs"]["infinite"] = True
        db._save()
    return _active_buffs_payload(st)

# =============================================================================
# Rewards helpers
# =============================================================================
def _grant_expedition_reward(udid: str, row: Optional[Dict[str, Any]]):
    if not row: return db.get_currency(udid), []
    rtype = (row.get("reward_type") or "").lower()
    amt   = int(row.get("reward_amount") or 0)
    ridx  = int(row.get("reward_index") or 0)
    items: List[Dict[str, Any]] = []

    if rtype == "gem" and amt > 0:     return db.adjust_currency(udid, gem=amt), items
    if rtype == "gold" and amt > 0:    return db.adjust_currency(udid, gold=amt), items
    if rtype == "mileage" and amt > 0: return db.adjust_currency(udid, mileage=amt), items
    if rtype == "bone" and amt > 0:    return db.adjust_currency(udid, bone=amt), items

    if rtype in ("package","box") and ridx > 0 and amt != 0:
        items.append(db.add_item(udid, ridx, max(1, amt), equipped=False))
        return db.get_currency(udid), items

    pg = int(row.get("plunder_gold") or 0)
    pb = int(row.get("plunder_bone") or 0)
    cur = db.adjust_currency(udid, gold=pg, bone=pb) if (pg or pb) else db.get_currency(udid)
    return cur, items

def _can_pay(udid: str, kind: str, amount: int) -> bool:
    if amount <= 0: return True
    c = db.get_currency(udid); return int(c.get(kind, 0)) >= int(amount)

# =============================================================================
# Expedition handlers (server-only state in p['exped_state'])
# =============================================================================
def handle_expedition_end(udid: str, exp_type: Optional[int] = None) -> Dict[str, Any]:
    st = _ensure_exped_state(udid)
    types = exped.all_types()
    t = int(exp_type or (types[0] if types else 1))
    g = int(st["levels"].get(str(t), 1))
    row = exped.get(t, g)
    cur, items = _grant_expedition_reward(udid, row)
    with db.lock:
        st = _ensure_exped_state(udid)
        st["last_collect"][str(t)] = _now()
        db._save()
    out = _ok()
    out.update({
        "type": t, "grade": g,
        "reward_items": items if items else None,
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "remain_mileage": int(cur.get("mileage", 0)),
        "character_buff": _active_buffs_payload(st),
    })
    return out

def handle_expedition_upgrade(udid: str, exp_type: int, pay_type: int = 0) -> Dict[str, Any]:
    st = _ensure_exped_state(udid)
    t = int(exp_type or 1)
    cur_g = int(st["levels"].get(str(t), 1))
    max_g = exped.max_grade(t)
    if cur_g >= max_g:
        cur = db.get_currency(udid)
        out = _ok(); out.update({"type": t, "grade": cur_g, "can_upgrade": False})
        out["remain_gem"] = cur["gem"]; out["remain_gold"] = cur["gold"]
        out["remain_bone"] = cur["bone"]; out["remain_mileage"] = cur["mileage"]
        return out

    next_row = exped.get(t, cur_g + 1) or exped.get(t, cur_g)
    cost_gold = int(next_row.get("upgrade_gold", 0))
    cost_gem  = int(next_row.get("upgrade_gem",  0))
    use_gem   = (int(pay_type) == 1)

    if use_gem:
        if not _can_pay(udid, "gem", cost_gem):
            cur = db.get_currency(udid)
            out = _ok(); out.update({"type": t, "grade": cur_g, "can_upgrade": False, "reason": "not-enough-gem"})
            out["remain_gem"] = cur["gem"]; out["remain_gold"] = cur["gold"]
            out["remain_bone"] = cur["bone"]; out["remain_mileage"] = cur["mileage"]
            return out
        db.adjust_currency(udid, gem=-cost_gem)
    else:
        if not _can_pay(udid, "gold", cost_gold):
            cur = db.get_currency(udid)
            out = _ok(); out.update({"type": t, "grade": cur_g, "can_upgrade": False, "reason": "not-enough-gold"})
            out["remain_gem"] = cur["gem"]; out["remain_gold"] = cur["gold"]
            out["remain_bone"] = cur["bone"]; out["remain_mileage"] = cur["mileage"]
            return out
        db.adjust_currency(udid, gold=-cost_gold)

    with db.lock:
        st = _ensure_exped_state(udid)
        st["levels"][str(t)] = min(max_g, cur_g + 1)
        db._save()
        new_g = int(st["levels"][str(t)])

    cur = db.get_currency(udid)
    out = _ok()
    out.update({
        "type": t, "grade": new_g, "can_upgrade": (new_g < max_g),
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "remain_mileage": int(cur.get("mileage", 0)),
    })
    return out

def handle_expedition_complete_all(udid: str) -> Dict[str, Any]:
    st = _ensure_exped_state(udid)
    total_items: List[Dict[str, Any]] = []
    for t_s, g in list(st["levels"].items()):
        t = int(t_s); row = exped.get(t, int(g)) or None
        _, items = _grant_expedition_reward(udid, row)
        if items: total_items.extend(items)
        st["last_collect"][t_s] = _now()
    with db.lock:
        p = db.get_player(udid); p["exped_state"] = st; db._save()
    cur = db.get_currency(udid)
    out = _ok()
    out.update({
        "completed_types": [int(k) for k in st["levels"].keys() ],
        "reward_items": total_items if total_items else None,
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "remain_mileage": int(cur.get("mileage", 0)),
        "character_buff": _active_buffs_payload(st),
    })
    return out

# =============================================================================
# Eco / Temple buffs  — infinite by default (server-only state)
# =============================================================================
def handle_ecobuff_buy(udid: str) -> Dict[str, Any]:
    st = _ensure_exped_state(udid)
    with db.lock:
        st["buffs"]["eco_end_ts"] = _now() + INFINITE_BUFF_SEC
        st["buffs"]["infinite"] = True
        db._save()
    cur = db.get_currency(udid)
    out = _ok()
    out.update({
        "buff_type": 1,
        "remain_sec": INFINITE_BUFF_SEC,
        "character_buff": _active_buffs_payload(st),
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "remain_mileage": int(cur.get("mileage", 0)),
    })
    return out

def handle_templebuff_ad(udid: str) -> Dict[str, Any]:
    st = _ensure_exped_state(udid)
    with db.lock:
        st["buffs"]["temple_end_ts"] = _now() + INFINITE_BUFF_SEC
        st["buffs"]["infinite"] = True
        db._save()
    cur = db.get_currency(udid)
    out = _ok()
    out.update({
        "buff_type": 2,
        "remain_sec": INFINITE_BUFF_SEC,
        "character_buff": _active_buffs_payload(st),
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "remain_mileage": int(cur.get("mileage", 0)),
    })
    return out

# =============================================================================
# Bloodmemory (mocked)
# =============================================================================
def _ensure_bm_state(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        st = p.get("bloodmemory")
        if not isinstance(st, dict):
            st = {"active": False, "index": 0, "level": 1, "clear_count": 0, "open_ts": 0, "uid": ""}
            p["bloodmemory"] = st
            db._save()
        return st

def _new_bm_uid(ch_sn: int, index: int) -> str:
    return f"bm-{int(ch_sn)}-{_now()}-{int(index)}"

def handle_create_bloodmemory(udid: str, index: int = 0, use_bone: int = 0, use_gem: int = 0) -> Dict[str, Any]:
    if int(use_bone) > 0: _ = db.adjust_currency(udid, bone=-int(use_bone))
    if int(use_gem)  > 0: _ = db.adjust_currency(udid, gem=-int(use_gem))
    with db.lock:
        p  = db.get_player(udid)
        st = _ensure_bm_state(udid)
        st["index"] = int(index or 1)
        st["level"] = int(st.get("level", 1) or 1)
        st["open_ts"] = _now()
        st["active"] = True
        st["uid"] = _new_bm_uid(int(p.get("character_sn", 0) or 1), st["index"])
        db._save()
    cur = db.get_currency(udid)
    out = _ok(); out.update({
        "bloodmemory_uid": st["uid"], "index": int(st["index"]), "level": int(st["level"]),
        "open_ts": int(st["open_ts"]),
        "remain_gem": int(cur.get("gem", 0)), "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)), "remain_mileage": int(cur.get("mileage", 0)),
        "character_buff": _active_buffs_payload(_ensure_exped_state(udid)),
    })
    return out

def handle_fail_bloodmemory(udid: str) -> Dict[str, Any]:
    with db.lock:
        st = _ensure_bm_state(udid)
        st["active"] = False
        db._save()
    out = _ok(); out.update({"index": int(st["index"]), "is_open": False, "retry_remain_sec": 0})
    return out

def handle_success_bloodmemory(udid: str, reward_gem: int = 50, reward_gold: int = 0) -> Dict[str, Any]:
    if reward_gem:  _ = db.adjust_currency(udid, gem=max(0, int(reward_gem)))
    if reward_gold: _ = db.adjust_currency(udid, gold=max(0, int(reward_gold)))
    with db.lock:
        st = _ensure_bm_state(udid)
        st["clear_count"] = int(st.get("clear_count", 0)) + 1
        st["active"] = False
        db._save()
    cur = db.get_currency(udid)
    out = _ok(); out.update({
        "index": int(st["index"]), "get_gem": int(max(0, reward_gem)), "get_gold": int(max(0, reward_gold)),
        "clear_count": int(st["clear_count"]), "is_open": False,
        "remain_gem": int(cur.get("gem", 0)), "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)), "remain_mileage": int(cur.get("mileage", 0)),
    })
    return out

def handle_bloodmemory_rank_list(udid: str) -> Dict[str, Any]:
    p = db.get_player(udid)
    base_sn = int(p.get("character_sn", 0)) or 100000
    ranks: List[Dict[str, Any]] = []
    for i in range(1, 11):
        ranks.append({
            "rank": i,
            "character_sn": base_sn + i,
            "character_name": "Hero" if i == 1 else f"User{i}",
            "total_point": max(0, 200 - i * 5),
            "loop_count": 0,
            "guild_emblem": int(p.get("guild_emblem", 0) if i == 1 else 0),
            "guild_name": p.get("guild_name", "") if i == 1 else "",
        })
    out = _ok(); out.update({"rank_list": ranks})
    return out

def handle_bloodmemory(udid: str) -> Dict[str, Any]:
    st = _ensure_bm_state(udid)
    out = _ok(); out.update({
        "index": int(st["index"]), "level": int(st["level"]),
        "clear_count": int(st["clear_count"]), "is_open": bool(st["active"]),
        "open_ts": int(st["open_ts"]), "retry_remain_sec": 0,
    })
    return out

# =============================================================================
# Worldzone
# =============================================================================
def handle_worldzone(udid: str) -> Dict[str, Any]:
    p = db.get_player(udid)
    tip = guides.tip_payload("EN") if guides else None
    out = _ok(); out.update({
        "is_new_post": bool(p.get("posts")),
        "is_new_friend_request": False,
        "event_type": 1, "event_status": 1, "event_remind_sec": 101110,
        "tutorial_index": 187010,
        "character_buff": _active_buffs_payload(_ensure_exped_state(udid)),
        "guide_tip": tip,
    })
    return out
