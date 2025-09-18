# achievements_handler.py
from typing import Dict, Any, List, Tuple
import os, csv, time

from player_db import db                 # currency, items, player state helpers
from .items_handler import _ok_base       # match your envelope

SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # Go up one level from WorldUtilities
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
ACHV_CSV   = os.path.join(DB_DIR, "SystemData_Achievement.csv")

# Catalog cache
_catalog_loaded: bool = False
_catalog: Dict[int, Dict[str, Any]] = {}

def _to_int(v, d=0) -> int:
    try:
        if v is None or v == "": return int(d)
        return int(float(v))
    except Exception:
        return int(d)

def _to_str(v) -> str:
    return ("" if v is None else str(v)).strip()

def _load_achievements_csv() -> None:
    global _catalog_loaded, _catalog
    if _catalog_loaded:
        return
    _catalog = {}
    if not os.path.isfile(ACHV_CSV):
        _catalog_loaded = True
        return

    with open(ACHV_CSV, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        use_dict = ("Index" in (reader.fieldnames or []))
        f.seek(0)

        if use_dict:
            # Headered CSV
            for row in csv.DictReader(f):
                idx   = _to_int(row.get("Index", 0), 0)
                name  = _to_str(row.get("Name", ""))
                typ   = _to_str(row.get("Type", ""))                  # Daily / Permanent …
                subj  = _to_str(row.get("Subject", ""))               # ClearQuest / QuestSuccess / …
                grade = _to_int(row.get("Grade", 1), 1)
                subj_type  = _to_str(row.get("SubjectType", ""))      # e.g., SubQuest, None, …
                subj_group = _to_str(row.get("SubjectGroup", ""))     # optional grouping
                subj_idx   = _to_int(row.get("SubjectIndex", 0), 0)   # e.g., QuestIndex
                subj_grade = _to_int(row.get("SubjectGrade", 0), 0)   # e.g., QuestLevel
                need       = _to_int(row.get("SubjectCount", 0), 0)
                rtyp = _to_str(row.get("RewardType", ""))
                ridx = _to_int(row.get("RewardIndex", 0), 0)
                rcnt = _to_int(row.get("RewardAmount", 0), 0)

                slot = _catalog.setdefault(idx, {"name": name, "type": typ, "steps": []})
                slot["steps"].append({
                    "step": grade, "type": typ,
                    "subject": subj,
                    "subject_type": subj_type, "subject_group": subj_group,
                    "subject_index": subj_idx, "subject_grade": subj_grade,
                    "need": need,
                    "reward_type": rtyp, "reward_index": ridx, "reward_count": rcnt
                })
        else:
            # Headerless CSV (Index,Name,Type,Subject,Grade,SubjectType,SubjectGroup,SubjectIndex,SubjectGrade,SubjectCount,RewardType,RewardIndex,RewardAmount,ClientCheck,NeedLevel,ID,NextID)
            for cols in csv.reader(f):
                if not cols or not cols[0] or str(cols[0]).startswith("#"):
                    continue
                idx        = _to_int(cols[0], 0)
                name       = _to_str(cols[1])
                typ        = _to_str(cols[2])
                subj       = _to_str(cols[3])
                grade      = _to_int(cols[4], 1)
                subj_type  = _to_str(cols[5]) if len(cols) > 5 else ""
                subj_group = _to_str(cols[6]) if len(cols) > 6 else ""
                subj_idx   = _to_int(cols[7], 0) if len(cols) > 7 else 0
                subj_grade = _to_int(cols[8], 0) if len(cols) > 8 else 0
                need       = _to_int(cols[9], 0) if len(cols) > 9 else 0
                rtyp       = _to_str(cols[10])  if len(cols) > 10 else ""
                ridx       = _to_int(cols[11], 0) if len(cols) > 11 else 0
                rcnt       = _to_int(cols[12], 0) if len(cols) > 12 else 0

                slot = _catalog.setdefault(idx, {"name": name, "type": typ, "steps": []})
                slot["steps"].append({
                    "step": grade, "type": typ,
                    "subject": subj,
                    "subject_type": subj_type, "subject_group": subj_group,
                    "subject_index": subj_idx, "subject_grade": subj_grade,
                    "need": need,
                    "reward_type": rtyp, "reward_index": ridx, "reward_count": rcnt
                })

    for idx in _catalog:
        _catalog[idx]["steps"].sort(key=lambda s: int(s.get("step", 1)))
    _catalog_loaded = True

# ----------------------- player state helpers -----------------------
def _ensure_state(p: Dict[str, Any]) -> Dict[str, Any]:
    st = p.get("achievements")
    if not isinstance(st, dict):
        st = {"claimed": {}, "progress": {}, "daily_reset_ts": 0}
        p["achievements"] = st
    if not isinstance(st.get("claimed"), dict):  st["claimed"] = {}
    if not isinstance(st.get("progress"), dict): st["progress"] = {}
    if "daily_reset_ts" not in st:               st["daily_reset_ts"] = 0
    return st

def _key(idx: int, step: int) -> str:
    return f"{int(idx)}:{int(step)}"

# ----------------------- progress helpers -----------------------
def _player_quest_cleared(p: Dict[str, Any], quest_idx: int, quest_level: int) -> bool:
    q = p.get("quests") or {}
    cm = q.get("cleared_map")
    if isinstance(cm, dict):
        return bool(cm.get(f"{int(quest_idx)}:{int(quest_level)}", False))
    # legacy fallback (cleared [])
    cleared = q.get("cleared", [])
    return (f"{int(quest_idx)}:{int(quest_level)}" in cleared) if isinstance(cleared, list) else False

def _progress_for(p: Dict[str, Any], stepdef: Dict[str, Any]) -> Tuple[int, int, bool]:
    """
    Returns (cur, need, is_done) for the step.
    Supported:
      - Permanent / ClearQuest  -> done if that quest (index, level) is cleared
      - Permanent / LevelUp     -> (stub) returns 0 progress
      - Daily / *               -> (stub) returns 0 progress
    """
    typ   = _to_str(stepdef.get("type", ""))
    subj  = _to_str(stepdef.get("subject", ""))
    need  = _to_int(stepdef.get("need", 0), 0)

    # Permanent: ClearQuest (exact quest index/level)
    if typ.upper() == "PERMANENT" and subj.upper() == "CLEARQUEST":
        qidx = _to_int(stepdef.get("subject_index", 0), 0)
        qlv  = _to_int(stepdef.get("subject_grade", 0), 0)
        done = _player_quest_cleared(p, qidx, qlv) if (qidx and qlv) else False
        cur  = 1 if done else 0
        goal = need or 1
        return (cur, goal, cur >= goal)

    # Permanent: LevelUp (no level system wired here yet)
    if typ.upper() == "PERMANENT" and subj.upper() == "LEVELUP":
        goal = need or 1
        return (0, goal, False)

    # Daily* (not wired to counters yet)
    if typ.upper() == "DAILY":
        goal = need or 1
        return (0, goal, False)

    # Default
    goal = need or 1
    return (0, goal, False)

# ----------------------- login compact list -----------------------
def build_myachievement_list_for_login(udid: str) -> List[Dict[str, Any]]:
    """
    Build MyAchievementData[] for 80103/80104:
      { index, grade, current_complete_count, state, completed }
    state: 0=in progress, 1=completed (claimable), 2=claimed
    """
    _load_achievements_csv()
    p = db.get_player(udid)
    st = _ensure_state(p)
    claimed = st.get("claimed", {})

    out: List[Dict[str, Any]] = []
    for idx, slot in _catalog.items():
        for step in slot.get("steps", []):
            grade = int(step.get("step", 1))
            cur, need, done = _progress_for(p, step)
            cur = int(max(0, cur))
            key = _key(idx, grade)
            is_claimed = bool(claimed.get(key, False))
            state = 2 if is_claimed else (1 if done else 0)
            out.append({
                "index": int(idx),
                "grade": int(grade),
                "current_complete_count": cur,
                "state": int(state),
                "completed": bool(done),
            })
    return out

# ----------------------- verbose list / claim API -----------------------
def build_achievement_notify_list(udid: str) -> List[int]:
    """
    For 80104 (optional): compact list of INDEXES that are completed (any step) and NOT claimed.
    """
    _load_achievements_csv()
    p = db.get_player(udid)
    st = _ensure_state(p)
    claim = st["claimed"]

    claimable: set[int] = set()
    for idx, slot in _catalog.items():
        for step in slot.get("steps", []):
            cur, need, done = _progress_for(p, step)
            if done and not claim.get(_key(idx, step["step"]), False):
                claimable.add(int(idx))
                break
    return sorted(list(claimable))

def handle_achievement_list(udid: str) -> Dict[str, Any]:
    """
    Res_AchievementList (80901):
      { error_code, achievement_list: [ {index, step, type, subject, cur, need, is_clear, is_claimed} ... ] }
    """
    _load_achievements_csv()
    p = db.get_player(udid)
    st = _ensure_state(p)
    claim = st["claimed"]

    out = _ok_base()
    arr: List[Dict[str, Any]] = []
    for idx, slot in _catalog.items():
        for step in slot.get("steps", []):
            cur, need, done = _progress_for(p, step)
            arr.append({
                "index": int(idx),
                "step": int(step["step"]),
                "type": _to_str(step["type"]),
                "subject": _to_str(step["subject"]),
                "cur": int(cur),
                "need": int(need),
                "is_clear": bool(done),
                "is_claimed": bool(claim.get(_key(idx, step["step"]), False)),
            })
    out["achievement_list"] = arr
    return out

def handle_achievement_update(udid: str) -> Dict[str, Any]:
    out = _ok_base()
    out["claimable_indexes"] = build_achievement_notify_list(udid)
    return out

def _grant_reward(udid: str, stepdef: Dict[str, Any]) -> Dict[str, Any]:
    rtyp = _to_str(stepdef.get("reward_type", ""))
    ridx = _to_int(stepdef.get("reward_index", 0), 0)
    rcnt = _to_int(stepdef.get("reward_count", 0), 0)

    items: List[Dict[str, Any]] = []
    if rtyp.upper() == "GEM":
        cur = db.adjust_currency(udid, gem=rcnt)
    elif rtyp.upper() == "GOLD":
        cur = db.adjust_currency(udid, gold=rcnt)
    elif rtyp.upper() == "BONE":
        cur = db.adjust_currency(udid, bone=rcnt)
    elif rtyp.upper() == "ITEM":
        got = db.add_item(udid, ridx, max(1, rcnt), equipped=False)
        cur = db.get_currency(udid)
        items.append({
            "inven_sn": int(got.get("inven_sn", 0)),
            "item_index": int(got.get("item_index", 0)),
            "item_type": 0,
            "item_count": int(got.get("item_count", 0)),
        })
    else:
        cur = db.get_currency(udid)

    return {
        "remain_gem":  int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "items": items
    }

def handle_achievement_claim(udid: str, index: int, step: int) -> Dict[str, Any]:
    _load_achievements_csv()
    p = db.get_player(udid)
    st = _ensure_state(p)
    key = _key(index, step)

    # find the step definition
    slot = _catalog.get(int(index))
    if not slot:
        out = _ok_base()
        out["error_code"] = 1  # invalid achievement index
        return out

    stepdef = None
    for s in slot.get("steps", []):
        if int(s.get("step", 0)) == int(step):
            stepdef = s
            break
    if not stepdef:
        out = _ok_base()
        out["error_code"] = 2  # invalid step
        return out

    # ensure completed and not already claimed
    cur, need, done = _progress_for(p, stepdef)
    if not done:
        out = _ok_base()
        out["error_code"] = 3  # not completed
        return out
    if bool(st["claimed"].get(key, False)):
        out = _ok_base()
        out["error_code"] = 4  # already claimed
        return out

    # grant reward
    result = _grant_reward(udid, stepdef)

    # mark claimed
    with db.lock:
        p = db.get_player(udid)
        st = _ensure_state(p)
        st["claimed"][key] = True
        db._save()

    out = _ok_base()
    out.update({
        "index": int(index),
        "step": int(step),
        **result
    })
    return out
