# world_handler.py — Complete World (82501 -> 82502) handler
# Data sources:
#   - Expedition: DB_Data/SystemData_Expedition.csv  (+ per-player expedition state)
#   - WorldBoss : DB_Data/SystemData_WorldBoss.csv    (+ per-player worldboss state)
#   - EventFlow : DB_Data/SystemData_EventFlow.csv    (story/tutorial hints; OPTIONAL)
#   - Schedule  : DB_Data/SystemData_WorldSchedule.json (BloodyDay windows, Salvation season end; OPTIONAL)
#
# Notes:
#   - Response envelope matches the rest of the server: {error_code, result, success, status}
#   - Clients ignore unknown keys safely; we add 'eventflow_hint' for tools / QA without breaking builds.

from __future__ import annotations
from typing import Dict, Any, List, Optional, Tuple
import os, csv, json, time

# Persistent player DB
from player_db import db  # get_player(), lock, etc.

# Catalogs / helpers from existing modules
#   - Expedition state + buffs + minimal catalog access (exped.get(type, grade))
#   - BloodMemory state (bm)
from .otherquests_handler import (
    exped,                      # numeric (type, grade) -> row (may be partial)
    _ensure_exped_state,        # per-player expedition state
    _ensure_bm_state,           # per-player blood memory state
    get_character_buffs,        # small list of active character buffs
)

#   - WorldBoss catalog/state
from .quests_handler import worldboss as WB, _ensure_worldboss_state

# ---------- Paths ----------
SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # Go up one level from QuestsHandlers
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
EXP_CSV    = os.path.join(DB_DIR, "SystemData_Expedition.csv")
EVF_CSV    = os.path.join(DB_DIR, "SystemData_EventFlow.csv")
SCHEDULE_JSON = os.path.join(DB_DIR, "SystemData_WorldSchedule.json")

# ---------- envelope ----------
def _ok() -> Dict[str, Any]:
    # Your server uses this envelope across handlers; keep it identical.
    return {"error_code": 0, "result": 0, "success": True, "status": 0}

def _now() -> int:
    return int(time.time())

def _i(v, d=0) -> int:
    try: return int(v)
    except Exception: return int(d)

# ---------- Optional world schedule (BloodyDay + Salvation) ----------
class _WorldSchedule:
    def __init__(self, path: str = SCHEDULE_JSON):
        self.path = path
        self._mtime = 0.0
        self.data: Dict[str, Any] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.data = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self.data = json.load(f) or {}
        except Exception:
            self.data = {}
        self._mtime = m

    def bloodyday_window(self, now_ts: Optional[int] = None) -> Dict[str, int]:
        self._load()
        now_ts = _now() if now_ts is None else int(now_ts)
        wins = (self.data.get("bloodyday") or {}).get("windows") or []
        if not wins: return {"total_sec": 0, "remain_sec": 0}
        tm = time.gmtime(now_ts)
        dow = tm.tm_wday + 1  # 1..7 Mon..Sun
        day_start = now_ts - (tm.tm_hour*3600 + tm.tm_min*60 + tm.tm_sec)
        for w in wins:
            try:
                dows = [int(x) for x in (w.get("dow") or [])]
                if dows and dow not in dows: continue
                hh, mm = (w.get("start") or "00:00").split(":")
                start = day_start + int(hh)*3600 + int(mm)*60
                dur   = _i(w.get("duration_sec"), 0)
                if dur <= 0: continue
                end = start + dur
                if start <= now_ts <= end:
                    return {"total_sec": int(dur), "remain_sec": max(0, end - now_ts)}
            except Exception:
                continue
        return {"total_sec": 0, "remain_sec": 0}

    def salvation_season_end(self, now_ts: Optional[int] = None) -> bool:
        self._load()
        now_ts = _now() if now_ts is None else int(now_ts)
        season_end = _i(((self.data.get("salvation") or {}).get("season_end_ts")), 0)
        return (season_end > 0) and (now_ts >= season_end)

SCHED = _WorldSchedule()

# ---------- Expedition textual fallback ----------
# In case SystemData_Expedition.csv uses 'Type' text (Mine/Catacomb/Refinery)
_TEXT_TYPE_TO_ID = {
    "mine": 1, "catacomb": 2, "refinery": 3,
    "eco": 1, "temple": 2, "gate": 3, "refinery1": 3,
}
def _type_id_from_text(s: str) -> Optional[int]:
    if not s: return None
    return _TEXT_TYPE_TO_ID.get(str(s).strip().lower())

def _expedition_csv_row_by_text(t_id: int, grade: int) -> Optional[Dict[str, Any]]:
    if not os.path.isfile(EXP_CSV):
        return None
    try:
        with open(EXP_CSV, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                mapped = _type_id_from_text(row.get("Type", ""))
                if mapped is None or mapped != int(t_id): continue
                if _i(row.get("Grade"), 0) != int(grade): continue
                return {
                    "index": _i(row.get("Index"), t_id),
                    "name": (row.get("Name") or "").strip(),
                    "npc":  (row.get("NPC") or "").strip(),
                    "play_time": _i(row.get("PlayTime"), 0),
                    "plunder_gold": _i(row.get("Plunder_Gold"), 0),
                    "plunder_bone": _i(row.get("Plunder_Bone"), 0),
                }
    except Exception:
        return None
    return None

def _expedition_row(t_id: int, grade: int) -> Optional[Dict[str, Any]]:
    row = exped.get(int(t_id), int(grade))  # from otherquests_handler (numeric)
    if row: return row
    return _expedition_csv_row_by_text(int(t_id), int(grade))

# ---------- EventFlow (optional) ----------
class _EventFlow:
    def __init__(self, path: str = EVF_CSV):
        self.path = path
        self._mtime = 0.0
        self.rows: Dict[int, Dict[str, Any]] = {}
        self.by_type: Dict[str, List[int]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.rows = {}; self.by_type = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return
        self.rows = {}; self.by_type = {}
        try:
            with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    try:
                        idx = _i(row.get("Index"), 0)
                        if idx <= 0: continue
                        r = {
                            "index": idx,
                            "name": (row.get("Name") or "").strip(),
                            "type": (row.get("Type") or "").strip(),  # e.g., InGameStory, InGameTutorial
                            "contents": row.get("Contents") or "",
                            "next": _i(row.get("NextFlowIndex"), 0),
                            "localize1": (row.get("Localize1") or "").strip(),
                            "npc": (row.get("NPC") or "").strip(),
                            "background": (row.get("Background") or "").strip(),
                        }
                        self.rows[idx] = r
                        t = r["type"]
                        self.by_type.setdefault(t, []).append(idx)
                    except Exception:
                        continue
            for t, arr in list(self.by_type.items()):
                arr.sort()
        except Exception:
            self.rows = {}; self.by_type = {}
        self._mtime = m

    def get(self, idx: int) -> Optional[Dict[str, Any]]:
        self._load()
        return self.rows.get(int(idx))

    def first_of_type(self, type_name: str) -> Optional[int]:
        self._load()
        arr = self.by_type.get(type_name) or []
        return arr[0] if arr else None

    def next_index(self, idx: int) -> int:
        r = self.get(idx)
        return _i(r.get("next"), 0) if r else 0

EVF = _EventFlow()

def _eventflow_hint_for_player(udid: str) -> Dict[str, Any]:
    """
    Non-breaking hint for tools/UI overlays. Clients ignore unknown keys safely.
    Strategy:
      - If tutorial not completed, suggest the first 'InGameStory' (narration) or 'InGameTutorial' index (if present).
      - Do NOT change your 'tutorial_index' semantics (DB uses 20000+ quest index).
    """
    p = db.get_player(udid)
    tut = p.get("tutorial") or {}
    if bool(tut.get("completed", False)):
        return {"index": 0}
    # Prefer a story beat; otherwise a tutorial beat
    idx = EVF.first_of_type("InGameStory") or EVF.first_of_type("InGameTutorial") or 0
    if idx:
        row = EVF.get(idx) or {}
        return {
            "index": idx,
            "type": row.get("type", ""),
            "name": row.get("name", ""),
            "npc": row.get("npc", ""),
            "background": row.get("background", ""),
            "next_index": EVF.next_index(idx),
        }
    return {"index": 0}

# ---------- Builders ----------
def _expedition_tiles(udid: str) -> List[Dict[str, Any]]:
    now = _now()
    st = _ensure_exped_state(udid)
    levels = st.get("levels", {})
    last   = st.get("last_collect", {})
    temple_rem = max(0, _i(st.get("buffs", {}).get("temple_end_ts", 0)) - now)

    tiles: List[Dict[str, Any]] = []
    # 3 main expedition types used across builds: 1..3
    for t in (1, 2, 3):
        g = _i(levels.get(str(int(t)), 1), 1)
        row = _expedition_row(t, g) or {}
        total = _i(row.get("play_time"), 0)
        last_ts = _i(last.get(str(int(t)), 0), 0)
        remain  = max(0, total - max(0, now - last_ts)) if (total > 0 and last_ts > 0) else 0
        status  = 1 if remain > 0 else 0
        plname  = (row.get("name") or row.get("npc") or "")
        tiles.append({
            "expedition_index": _i(row.get("index"), t),
            "expedition_level": int(g),
            "total_sec": int(total),
            "remain_sec": int(remain),
            "shield_remain_sec": int(temple_rem),
            "expedition_status": int(status),
            "plunder_name": plname[:32],
        })
    return tiles

def _worldboss_tile(udid: str) -> List[Dict[str, Any]]:
    st = _ensure_worldboss_state(udid)
    row = WB.get(int(st.get("index", WB.first_index())))
    now = _now()
    retry = _i((row or {}).get("retry_wait"), 0)
    last_open = _i(st.get("last_open", 0), 0)
    remain = max(0, (last_open + retry) - now)
    return [{
        "index": int(st.get("index", WB.first_index())),
        "total_sec": int(retry),
        "remain_sec": int(remain),
    }]

def _bloodmemory_info(udid: str) -> Dict[str, Any]:
    bm = _ensure_bm_state(udid)
    return {
        "status": 1 if bool(bm.get("active", False)) else 0,
        "bm_index": _i(bm.get("index"), 0),
        "remain_sec": 0,  # no server-side timer defined
    }

def _bloodyday_proc() -> Dict[str, int]:
    return SCHED.bloodyday_window()

def _plunder_flags(udid: str) -> Dict[str, bool]:
    st = _ensure_exped_state(udid)
    lv = st.get("levels", {})
    def has_plunder(t: int) -> bool:
        g = _i(lv.get(str(int(t)), 1), 1)
        row = _expedition_row(t, g) or {}
        return _i(row.get("plunder_gold"), 0) > 0 or _i(row.get("plunder_bone"), 0) > 0
    return {"Mine": has_plunder(1), "Catacomb": has_plunder(2), "Refinery": has_plunder(3)}

def _eco_flag(udid: str) -> int:
    st = _ensure_exped_state(udid)
    return 1 if _i(st.get("buffs", {}).get("eco_end_ts", 0), 0) > _now() else 0

def _is_salvation_season_end() -> bool:
    return bool(SCHED.salvation_season_end())

# ---------- Main entries ----------
def handle_worldzone_world(udid: str) -> Dict[str, Any]:
    """
    Build Res_Worldzone (82502) for a given player UDID.
    Compatible with existing builds and adds 'eventflow_hint' non-destructively.
    """
    p = db.get_player(udid)
    out = _ok()
    out.update({
        # Expedition / Boss / Events
        "expedition": _expedition_tiles(udid),
        "boss": _worldboss_tile(udid),
        "bloodmemory": _bloodmemory_info(udid),
        "bloodyday": _bloodyday_proc(),
        **_plunder_flags(udid),
        "eco_expedition": _eco_flag(udid),
        "issalvationsseasonend": _is_salvation_season_end(),

        # QoL additions used by your builds
        "is_new_post": bool(p.get("posts")),     # red-dot for mailbox
        "is_new_friend_request": False,
        "freebuy_remind_sec": 0,

        # World events (kept as before for compatibility with 82507 style)
        "event_type": 0,
        "event_status": 0,
        "event_remind_sec": 0,

        # Tutorial index (keep your DB semantics: 20000+ for new players)
        "tutorial_index": int((p.get("tutorial") or {}).get("index", 20000) or 20000),

        # Live character buff list
        "character_buff": get_character_buffs(udid),
    })

    # Optional non-breaking hint if EventFlow CSV exists
    ev_hint = _eventflow_hint_for_player(udid)
    if ev_hint.get("index", 0) > 0:
        out["eventflow_hint"] = ev_hint  # clients ignore if unknown

    return out

# Backward-compatible alias if older imports expect 'handle_worldzone'
def handle_worldzone(udid: str) -> Dict[str, Any]:
    return handle_worldzone_world(udid)
