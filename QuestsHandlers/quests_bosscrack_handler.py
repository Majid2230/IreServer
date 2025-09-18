# quests_bosscrack_handler.py
# WorldBoss + Crack logic extracted from quests_handler, exported with the same names.
from typing import Dict, Any, List, Optional
import os, csv, time

from player_db import db  # persistent DB with thread lock

# ---------- Paths ----------
SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # Go up one level from QuestsHandlers
DB_DIR = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
WORLD_BOSS_CSV = os.path.join(DB_DIR, "SystemData_WorldBoss.csv")
CRACK_CSV      = os.path.join(DB_DIR, "SystemData_Crack.csv")

# ---------- tiny helpers (duplicated locally to avoid circular imports) ----------
def _ok_base() -> Dict[str, Any]:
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

def _parse_list_ints(s: Optional[str]) -> List[int]:
    if not s: return []
    s = s.replace(" ", "")
    out: List[int] = []
    for chunk in s.replace("|", ",").split(","):
        if not chunk or chunk == "0": continue
        try:
            n = int(float(chunk))
        except Exception:
            continue
        if n != 0: out.append(n)
    return out

# ====================================================================================
# WorldBoss CSV loader and handlers (names kept identical to original)
# ====================================================================================
class WorldBossCatalog:
    def __init__(self, path: str = WORLD_BOSS_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return

        by: Dict[int, Dict[str, Any]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx: continue
                    by[idx] = {
                        "index": idx,
                        "boss_grade": _as_int(row.get("BossGrade"), 0),
                        "name": (row.get("Name") or "").strip(),
                        "retry_wait": _as_int(row.get("RetryWaitingTime"), 0),
                        "levelup_clear_count": _as_int(row.get("LevelUpClearCount"), 0),
                        "start_price": _as_int(row.get("StartPrice"), 0),
                        "event_start_price": _as_int(row.get("EventStartPrice"), 0),
                        "leveldown_price": _as_int(row.get("LevelDownPrice"), 0),
                        "levelup_reward_gem": _as_int(row.get("LevelupRewardGem"), 0),
                        "boss_level": _as_int(row.get("BossLevel"), 1),
                        "bonus_drop_items": _parse_list_ints(row.get("BonusDropItems")),
                        "bonus_days": _parse_list_ints(row.get("BonusDays")),
                    }
                except Exception:
                    pass
        self.by_index = by
        self._mtime = m

    def get(self, index: int) -> Optional[Dict[str, Any]]:
        self._load(); return self.by_index.get(int(index))

    def first_index(self) -> int:
        self._load(); return min(self.by_index.keys()) if self.by_index else 1

worldboss = WorldBossCatalog()

def _ensure_worldboss_state(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        st = p.get("worldboss")
        if not isinstance(st, dict):
            idx = worldboss.first_index()
            row = worldboss.get(idx)
            st = {
                "index": idx,
                "level": int(row["boss_level"] if row else 1),
                "clear_count": 0,
                "last_open": 0,
                "active": False
            }
            p["worldboss"] = st
            db._save()
        return st

def handle_get_worldboss(udid: str) -> Dict[str, Any]:
    st = _ensure_worldboss_state(udid)
    row = worldboss.get(int(st["index"]))
    now = int(time.time())
    retry = int(row.get("retry_wait", 0) if row else 0)
    remain = max(0, (int(st.get("last_open", 0)) + retry) - now)

    out = _ok_base()
    out.update({
        "boss_index": int(st["index"]),
        "boss_name": (row.get("name") if row else ""),
        "boss_grade": int(row.get("boss_grade", 0) if row else 0),
        "boss_level": int(st.get("level", 1)),
        "clear_count": int(st.get("clear_count", 0)),
        "levelup_clear_count": int(row.get("levelup_clear_count", 0) if row else 0),
        "retry_remain_sec": int(remain),
        "start_price": int((row.get("event_start_price") or row.get("start_price") or 0) if row else 0),
        "leveldown_price": int(row.get("leveldown_price", 0) if row else 0),
        "levelup_reward_gem": int(row.get("levelup_reward_gem", 0) if row else 0),
        "bonus_drop_items": list(row.get("bonus_drop_items", []) if row else []),
        "bonus_days": list(row.get("bonus_days", []) if row else []),
        "is_open": bool(st.get("active", False)),
    })
    return out

def handle_worldboss_level_down(udid: str) -> Dict[str, Any]:
    st = _ensure_worldboss_state(udid)
    row = worldboss.get(int(st["index"]))
    price = int(row.get("leveldown_price", 0) if row else 0)
    if price > 0:
        _ = db.adjust_currency(udid, gem=-price)
    with db.lock:
        st["level"] = max(1, int(st.get("level", 1)) - 1)
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"boss_level": int(st["level"]), "remain_gem": int(cur.get("gem", 0))})
    return out

def handle_create_worldboss(udid: str, boss_index: int = 0) -> Dict[str, Any]:
    st = _ensure_worldboss_state(udid)
    idx = int(boss_index or st.get("index", 0) or worldboss.first_index())
    row = worldboss.get(idx)
    price = 0
    if row:
        price = int(row.get("event_start_price") or row.get("start_price") or 0)
    if price > 0:
        _ = db.adjust_currency(udid, gem=-price)
    now = int(time.time())
    with db.lock:
        st["index"] = idx
        st["last_open"] = now
        st["active"] = True
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "boss_index": idx,
        "boss_level": int(st.get("level", row.get("boss_level", 1) if row else 1)),
        "remain_gem": int(cur.get("gem", 0)),
        "open_ts": now,
    })
    return out

def handle_fail_worldboss(udid: str) -> Dict[str, Any]:
    st = _ensure_worldboss_state(udid)
    row = worldboss.get(int(st["index"]))
    now = int(time.time())
    retry = int(row.get("retry_wait", 0) if row else 0)
    with db.lock:
        st["active"] = False
        db._save()
    out = _ok_base()
    out.update({
        "retry_remain_sec": max(0, (int(st.get("last_open", now)) + retry) - now),
        "boss_level": int(st.get("level", 1)),
        "is_open": False,
    })
    return out

def handle_success_worldboss(udid: str, reward_gem: int = 0) -> Dict[str, Any]:
    st = _ensure_worldboss_state(udid)
    row = worldboss.get(int(st["index"]))
    lvlup_cnt = int(row.get("levelup_clear_count", 0) if row else 0)
    lvlup_bonus = int(row.get("levelup_reward_gem", 0) if row else 0)

    with db.lock:
        st["active"] = False
        st["clear_count"] = int(st.get("clear_count", 0)) + 1
        did_level_up = (lvlup_cnt > 0 and st["clear_count"] >= lvlup_cnt)
        if did_level_up:
            st["level"] = int(st.get("level", 1)) + 1
            st["clear_count"] = 0
        db._save()

    total_reward = int(reward_gem) + (lvlup_bonus if did_level_up else 0)
    if total_reward > 0:
        _ = db.adjust_currency(udid, gem=total_reward)
    cur = db.get_currency(udid)

    out = _ok_base()
    out.update({
        "boss_level": int(st["level"]),
        "clear_count": int(st["clear_count"]),
        "get_gem": int(total_reward),
        "remain_gem": int(cur.get("gem", 0)),
        "did_level_up": bool(did_level_up),
    })
    return out

# ====================================================================================
# Crack CSV loader + handlers (names kept identical to original)
# ====================================================================================
class CrackCatalog:
    def __init__(self, path: str = CRACK_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return

        by: Dict[int, Dict[str, Any]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx: continue
                    by[idx] = {
                        "index": idx,
                        "name": (row.get("Name") or "").strip(),
                        "offering_index": _as_int(row.get("OfferingIndex"), 0),
                        "offering_amount": _as_int(row.get("OfferingAmount"), 0),
                        "limit_player": _as_int(row.get("LimitPlayer"), 0),
                        "open_time": _as_int(row.get("OpenTime"), 0),
                        "join_bone": _as_int(row.get("JoinBone"), 0),
                        "reward_type": (row.get("SummonerRewardType") or "").strip(),
                        "reward_index": _as_int(row.get("SummonerRewardIndex"), 0),
                        "reward_amount": _as_int(row.get("SummonerRewardAmount"), 0),
                        "difficulty": _as_int(row.get("Difficulty"), 0),
                        "quest_index": _as_int(row.get("QuestIndex"), 0),
                        "quest_level": _as_int(row.get("QuestLevel"), 0),
                        "summon_gem": _as_int(row.get("SummonGem"), 0),
                    }
                except Exception:
                    pass
        self.by_index = by
        self._mtime = m

    def get(self, index: int) -> Optional[Dict[str, Any]]:
        self._load(); return self.by_index.get(int(index))

    def first_index(self) -> int:
        self._load(); return min(self.by_index.keys()) if self.by_index else 1

cracks = CrackCatalog()

def _ensure_crack_state(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        st = p.get("cracks")
        if not isinstance(st, dict):
            st = {"open": [], "joined": []}
            p["cracks"] = st
            db._save()
        return st

def _new_crack_uid(owner_sn: int, index: int) -> str:
    return f"{int(owner_sn)}-{int(time.time())}-{int(index)}"

def _grant_crack_reward(udid: str, row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not row:
        return {"currency": db.get_currency(udid), "items": []}
    rtype = (row.get("reward_type") or "").lower()
    amt   = int(row.get("reward_amount") or 0)
    idx   = int(row.get("reward_index") or 0)
    items: List[Dict[str, Any]] = []

    if rtype == "gem" and amt > 0:     cur = db.adjust_currency(udid, gem=amt);     return {"currency": cur, "items": items}
    if rtype == "gold" and amt > 0:    cur = db.adjust_currency(udid, gold=amt);    return {"currency": cur, "items": items}
    if rtype == "mileage" and amt > 0: cur = db.adjust_currency(udid, mileage=amt); return {"currency": cur, "items": items}
    if rtype == "bone" and amt > 0:    cur = db.adjust_currency(udid, bone=amt);    return {"currency": cur, "items": items}
    if rtype in ("package", "box") and idx > 0:
        items.append(db.add_item(udid, idx, max(1, amt or 1), equipped=False))
        return {"currency": db.get_currency(udid), "items": items}
    return {"currency": db.get_currency(udid), "items": items}

def handle_crack_share_del(udid: str, crack_uid: Optional[str]) -> Dict[str, Any]:
    st = _ensure_crack_state(udid)
    with db.lock:
        st["open"] = [c for c in st["open"] if c.get("uid") != crack_uid]
        db._save()
    return _ok_base()

def handle_crack_list(udid: str) -> Dict[str, Any]:
    st = _ensure_crack_state(udid)
    with db.lock:
        _ = db.get_player(udid)     # keep player warm; not needed otherwise
        my_open = list(st.get("open", []))
    demo: List[Dict[str, Any]] = []
    for i, idx in enumerate(sorted(cracks.by_index.keys())[:3]):
        row = cracks.get(idx)
        demo.append({
            "uid": f"pub-{idx}-{i}",
            "index": idx,
            "name": row.get("name", ""),
            "limit_player": int(row.get("limit_player", 0)),
            "join_bone": int(row.get("join_bone", 0)),
            "summon_gem": int(row.get("summon_gem", 0)),
            "open_ts": 0,
            "remain_sec": int(row.get("open_time", 0)),
        })
    out = _ok_base()
    out.update({"crack_list": my_open + demo})
    return out

def handle_crack_open(udid: str, index: int) -> Dict[str, Any]:
    row = cracks.get(int(index)) or {}
    off_idx = int(row.get("offering_index", 0))
    off_cnt = int(row.get("offering_amount", 0))
    if off_idx > 0 and off_cnt > 0:
        _ = db.consume_item(udid, off_idx, off_cnt)
    price = int(row.get("summon_gem", 0))
    if price > 0:
        _ = db.adjust_currency(udid, gem=-price)

    with db.lock:
        p = db.get_player(udid)
        uid = _new_crack_uid(int(p.get("character_sn", 0) or 1), int(index))
        entry = {
            "uid": uid,
            "index": int(index),
            "name": row.get("name", ""),
            "owner": int(p.get("character_sn", 0)),
            "open_ts": int(time.time()),
            "limit_player": int(row.get("limit_player", 0)),
        }
        st = _ensure_crack_state(udid)
        st["open"].append(entry)
        db._save()

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "crack_uid": entry["uid"],
        "index": int(index),
        "remain_gem": int(cur.get("gem", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "open_data": entry,
    })
    return out

def handle_crack_join(udid: str, index: int = 0, crack_uid: Optional[str] = None) -> Dict[str, Any]:
    row = cracks.get(int(index) if index else cracks.first_index()) or {}
    cost = int(row.get("join_bone", 0))
    if cost > 0:
        _ = db.adjust_currency(udid, bone=-cost)
    st = _ensure_crack_state(udid)
    with db.lock:
        st["joined"].append({"uid": crack_uid or f"join-{int(index)}", "index": int(index)})
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"remain_bone": int(cur.get("bone", 0)), "index": int(index)})
    return out

def handle_create_crack(udid: str, index: int) -> Dict[str, Any]:
    return handle_crack_open(udid, int(index))

def handle_fail_crack(udid: str, crack_uid: Optional[str] = None) -> Dict[str, Any]:
    st = _ensure_crack_state(udid)
    with db.lock:
        st["open"] = [c for c in st["open"] if c.get("uid") != crack_uid]
        db._save()
    return _ok_base()

def handle_success_crack(udid: str, crack_uid: Optional[str] = None) -> Dict[str, Any]:
    row = None
    st = _ensure_crack_state(udid)
    with db.lock:
        idx = 0
        for c in list(st.get("open", [])):
            if c.get("uid") == crack_uid:
                idx = int(c.get("index", 0))
                st["open"].remove(c)
                break
        db._save()
        row = cracks.get(idx) if idx else None

    reward = _grant_crack_reward(udid, row)
    cur = reward["currency"]
    out = _ok_base()
    out.update({
        "index": int(row.get("index", 0) if row else 0),
        "reward_items": reward["items"] if reward["items"] else None,
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "remain_mileage": int(cur.get("mileage", 0)),
    })
    return out

__all__ = [
    # WorldBoss
    "WorldBossCatalog", "worldboss", "_ensure_worldboss_state",
    "handle_get_worldboss", "handle_worldboss_level_down",
    "handle_create_worldboss", "handle_fail_worldboss", "handle_success_worldboss",
    # Crack
    "CrackCatalog", "cracks", "_ensure_crack_state",
    "handle_crack_share_del", "handle_crack_list", "handle_crack_open",
    "handle_crack_join", "handle_create_crack", "handle_fail_crack", "handle_success_crack",
]
