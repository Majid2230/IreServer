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
from . import encounters
from expansion.world_rules import GATES

# Catalogs / helpers from existing modules
#   - Expedition state + buffs + minimal catalog access (exped.get(type, grade))
#   - BloodMemory state (bm)
from .otherquests_handler import (
    expedition_task,
    eco_purchases,
    exped,                      # numeric (type, grade) -> row (may be partial)
    _ensure_exped_state,        # per-player expedition state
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
# A missing task, rather than a zero timer, makes Android show a sealed tile.
# Four statues have matching first-clear guides. The Dainn guide is unused
# in the supplied CSV, so use his first campaign appearance as the local gate.
_STATUE_GATE = {176000: 20014, 176010: 20025, 176020: 20039, 176030: 20054, 176040: 20060}


def _campaign_checkpoint(player):
    from .quests_handler import _collect_cleared_map
    result = 0
    # Main campaign prerequisites are linear. A later clear proves the
    # earlier ones on old saves that only recorded the highest stage.
    for key, done in _collect_cleared_map(player.get("quests")).items():
        index, _, level = key.partition(":")
        if done and index.isdecimal() and level.isdecimal() and 20000 <= int(index) <= 20063:
            result = max(result, 20063 if int(level) > 1 else int(index))
    return result


def _expedition_tiles(udid, checkpoint):
    from .quests_handler import quests
    state = _ensure_exped_state(udid)
    gates = {r["expedition"]: r["index"] for r in quests.by_key.values() if r.get("expedition")}
    result = []
    for t in exped.all_types():
        grade = state["levels"][str(t)]
        row = exped.get(t, grade)
        if not row:
            continue
        # Old local profiles may have upgraded or collected before unlock
        # checks existed. Preserve access to earned production and buffs.
        used = (grade > 1 or str(t) in state["last_collect"] or
                str(row["index"]) in state.get("held", {}))
        if used or checkpoint >= gates.get(row["index"], 0):
            result.append(expedition_task(udid, row))
    return result


def expansion_unlocked(udid, index):
    """The Hunt opens with the first statue. Additional hunts follow Kerr."""
    from .quests_handler import _collect_cleared_map
    if index not in GATES:
        return True
    player = db.get_player(udid)
    state = player.get("world_bosses", {}).get(str(index), {})
    if state.get("tries") or state.get("clear_count") or state.get("top", 1) > 1:
        return True
    stage, required = GATES[index]
    if required == 1:
        return _campaign_checkpoint(player) >= stage
    cleared = _collect_cleared_map(player.get("quests"))
    # An old highest-stage-only save may omit a previous finale.
    return any(done and 20001 <= int(k) <= 20063 and
               (int(lv) > required or (int(k) == stage and int(lv) == required))
               for key, done in cleared.items() for k, _, lv in (key.partition(":"),)
               if k.isdecimal() and lv.isdecimal())


def _worldboss_tile(udid, checkpoint):
    from .quests_bosscrack_handler import bonus_left
    result = []
    existing = db.get_player(udid).get("world_bosses", {})
    for index in sorted(WB.by_index):
        if not expansion_unlocked(udid, index):
            continue
        prior = existing.get(str(index), {})
        used = prior.get("tries") or prior.get("clear_count") or prior.get("top", 1) > 1
        if not used and checkpoint < _STATUE_GATE.get(index, 0):
            continue
        st = _ensure_worldboss_state(udid, index)
        result.append({"index": index, "total_sec": 86400,
                       "remain_sec": bonus_left(WB.by_grade[index, st["grade"]], _now())})
    return result


def _bloodmemory_info(udid: str) -> Dict[str, Any]:
    from .challenges import blood_event
    return blood_event()


def _bloodyday_proc() -> Dict[str, int]:
    return SCHED.bloodyday_window()

def _plunder_flags(udid: str) -> Dict[str, bool]:
    st = _ensure_exped_state(udid)
    held = st.get("held", {})
    return {name: str(exped.get(t, 1)["index"]) in held for t, name in
            ((2, "Mine"), (3, "Catacomb"), (4, "Refinery"))}

def _eco_flag(udid: str) -> int:
    return eco_purchases(udid)

def _is_salvation_season_end() -> bool:
    return bool(SCHED.salvation_season_end())

# ---------- Main entries ----------
def handle_worldzone_world(udid: str) -> Dict[str, Any]:
    """
    Build Res_Worldzone (82502) for a given player UDID.
    Compatible with existing builds and adds 'eventflow_hint' non-destructively.
    """
    from Shop_Handler.logic import free_draw_remaining
    from WorldUtilities import daily
    from WorldUtilities.postfriend_handler import get_post_list
    p = db.get_player(udid)
    checkpoint = _campaign_checkpoint(p) if encounters.solo() else 20063
    out = _ok()
    out.update({
        # Expedition / Boss / Events
        "expedition": _expedition_tiles(udid, checkpoint),
        "boss": _worldboss_tile(udid, checkpoint),
        "bloodmemory": _bloodmemory_info(udid),
        "bloodyday": _bloodyday_proc(),
        **_plunder_flags(udid),
        "eco_expedition": _eco_flag(udid),
        "issalvationsseasonend": _is_salvation_season_end(),

        # QoL additions used by your builds
        "is_new_post": bool(get_post_list(udid)["post_list"]),     # red-dot for mailbox
        "is_new_friend_request": encounters.friend_alert(p),
        "freebuy_remind_sec": free_draw_remaining(p),

        # World events (kept as before for compatibility with 82507 style)
        "event_type": 0,
        "event_status": 0,
        "event_remind_sec": 0,

        # Share the camp event-flow cursor. Zero means no active tutorial.
        "tutorial_index": daily.camp_tutorial_index(p),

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
