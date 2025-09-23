# quests_bosscrack_handler.py
# WorldBoss + Crack logic extracted from quests_handler, exported with the same names.
from typing import Dict, Any, List, Optional, Tuple
import os, csv, time

from player_db import db  # persistent DB with thread lock
from WorldUtilities.item_handler import build_inventorydata, item_type_num_for_index

# ---------- Paths ----------
SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # Go up one level from QuestsHandlers
DB_DIR = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
WORLD_BOSS_CSV = os.path.join(DB_DIR, "SystemData_WorldBoss.csv")
CRACK_CSV      = os.path.join(DB_DIR, "SystemData_Crack.csv")
QUEST_CSV      = os.path.join(DB_DIR, "SystemData_Quest.csv")
MONSTER_CSV    = os.path.join(DB_DIR, "SystemData_Monster.csv")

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


def _parse_list_uids(s: Optional[str]) -> List[str]:
    """Parse Quest CSV 'Monsters' tokens while preserving legacy formatting."""

    if not s:
        return []
    out: List[str] = []
    for chunk in str(s).replace("|", ",").split(","):
        token = (chunk or "").strip()
        if not token or token == "0":
            continue
        out.append(token)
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

def _worldboss_quest_row(boss_index: int, desired_level: int) -> Tuple[int, int, Optional[Dict[str, Any]]]:
    quest_module = _quests_module()
    idx = int(boss_index)
    level = max(1, int(desired_level or 1))

    try:
        row = quest_module._quest_row(idx, level)  # type: ignore[attr-defined]
    except Exception:
        row = None
    if row:
        return idx, level, row

    levels: List[Tuple[int, Dict[str, Any]]] = []
    try:
        catalog = getattr(quest_module, "quests", None)
        by_key = getattr(catalog, "by_key", {}) if catalog is not None else {}
        if isinstance(by_key, dict):
            for (q_idx, q_lv), q_row in by_key.items():
                if int(q_idx) == idx:
                    levels.append((int(q_lv), q_row))
    except Exception:
        levels = []

    if not levels:
        return idx, level, None

    levels.sort(key=lambda item: item[0])
    for lv, q_row in levels:
        if lv == level:
            return idx, lv, q_row

    lower = [item for item in levels if item[0] <= level]
    if lower:
        lv, q_row = lower[-1]
        return idx, lv, q_row

    lv, q_row = levels[0]
    return idx, lv, q_row

def handle_create_worldboss(udid: str, boss_index: int = 0) -> Dict[str, Any]:
    st = _ensure_worldboss_state(udid)
    idx = int(boss_index or st.get("index", 0) or worldboss.first_index())
    row = worldboss.get(idx)
    price = 0
    if row:
        price = int(row.get("event_start_price") or row.get("start_price") or 0)
    level_hint = _as_int(st.get("level"), 0)
    if level_hint <= 0:
        level_hint = _as_int(row.get("boss_level"), 0) if row else 1
    if level_hint <= 0:
        level_hint = 1
    quest_index, quest_level, quest_row = _worldboss_quest_row(idx, level_hint)
    if price > 0:
        _ = db.adjust_currency(udid, gem=-price)
    now = int(time.time())
    with db.lock:
        st = _ensure_worldboss_state(udid)
        st["index"] = idx
        st["last_open"] = now
        st["active"] = True
        st["level"] = int(quest_level)
        db._save()
    cur = db.get_currency(udid)
    boss_data = _build_boss_spawn_data(quest_row, quest_index, quest_level)
    out = _ok_base()
    out.update({
        "boss_index": idx,
        "boss_level": int(quest_level),
        "remain_gem": int(cur.get("gem", 0)),
        "open_ts": now,
        "boss_data": boss_data,
        "comrade_data": [],
        "character_buff": [],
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
                        "quest_scene": (row.get("QuestScene") or "").strip(),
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


class TimeSpaceQuestCatalog:
    def __init__(self, path: str = QUEST_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[int, Dict[str, Any]]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}
            self._mtime = 0.0
            return

        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return

        by: Dict[int, Dict[int, Dict[str, Any]]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    lvl = _as_int(row.get("QuestLevel"), 0)
                    if not idx or lvl <= 0:
                        continue
                    qtype = (row.get("QuestType") or "").strip().lower()
                    if "crack" not in qtype:
                        continue

                    monsters_raw = (row.get("Monsters") or "")
                    meta = {
                        "index": idx,
                        "level": lvl,
                        "name": (row.get("Name") or "").strip(),
                        "quest_type": (row.get("QuestType") or "").strip(),
                        "play_level": _as_int(row.get("PlayLevel"), 0),
                        "prev_index": _as_int(row.get("PrevIndex"), 0),
                        "prev_level": _as_int(row.get("PrevLevel"), 0),
                        "limit_time": _as_int(row.get("LimitTime"), 0),
                        "exp": _as_int(row.get("EXP"), 0),
                        "gold": _as_int(row.get("Gold"), 0),
                        "event_exp": _as_int(row.get("EventExp"), 0),
                        "event_gold": _as_int(row.get("EventGold"), 0),
                        "reward_item_index": _as_int(row.get("RewardItemTable"), 0),
                        "reward_item_count": _as_int(row.get("RewardItemCount"), 0),
                        "event_reward_item_index": _as_int(row.get("EventRewardItemTable"), 0),
                        "event_reward_item_count": _as_int(row.get("EventRewardItemCount"), 0),
                        "recovery_potion": _as_int(row.get("RecoveryPotion"), 0),
                        "revive_potion": _as_int(row.get("RevivePotion"), 0),
                        "revive_limit": _as_int(row.get("ReviveLimit"), 0),
                        "scene": (row.get("Scene") or "").strip(),
                        "act": _as_int(row.get("Act"), 0),
                        "add_friend": _as_int(row.get("AddFriend"), 0),
                        "expedition": _as_int(row.get("Expedition"), 0),
                        "event_flow": (row.get("EventFlow") or "").strip(),
                        "monsters": _parse_list_uids(monsters_raw),
                        "monsters_raw": monsters_raw,
                        "recommend_level": _as_int(row.get("RecommendLevel"), 0),
                        "recommend_attack": _as_int(row.get("RecommendAttack"), 0),
                        "recommend_defense": _as_int(row.get("RecommendDefense"), 0),
                        "subquests": [
                            _as_int(row.get("SubQuest1"), 0),
                            _as_int(row.get("SubQuest2"), 0),
                            _as_int(row.get("SubQuest3"), 0),
                        ],
                        "drop_items": _parse_list_ints(row.get("DropItems")),
                        "corrupt_buff": (row.get("CorruptBuff") or "").strip(),
                        "companion_buff": (row.get("CompanionBuff") or "").strip(),
                        "first_clear_reward": _as_int(row.get("FirstClearReward"), 0),
                        "enable_auto_fight": _as_int(row.get("EnableAutoFight"), 0),
                        "earn_guild_fame": _as_int(row.get("Earn_GuildFame"), 0),
                    }
                    by.setdefault(idx, {})[lvl] = meta
                except Exception:
                    pass

        self.by_index = by
        self._mtime = m

    def levels(self, index: int) -> Dict[int, Dict[str, Any]]:
        self._load()
        return self.by_index.get(int(index), {})

    def get(self, index: int, level: int) -> Optional[Dict[str, Any]]:
        return self.levels(index).get(int(level))


timespace_quests = TimeSpaceQuestCatalog()


class MonsterPartsCatalog:
    def __init__(self, path: str = MONSTER_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Tuple[Tuple[int, int], Tuple[int, int], Tuple[int, int]]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}
            self._mtime = 0.0
            return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return

        parts_map: Dict[int, Tuple[Tuple[int, int], Tuple[int, int], Tuple[int, int]]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx:
                        continue
                    parts: List[Tuple[int, int]] = []
                    for slot in (1, 2, 3):
                        drop_idx = _as_int(row.get(f"Parts{slot}DropIndex"), 0)
                        loop_cnt = _as_int(row.get(f"Parts{slot}DropLoopCount"), 0)
                        parts.append((drop_idx, loop_cnt))
                    parts_map[idx] = (parts[0], parts[1], parts[2])
                except Exception:
                    continue

        self.by_index = parts_map
        self._mtime = m

    def get(self, monster_index: int) -> Tuple[Tuple[int, int], Tuple[int, int], Tuple[int, int]]:
        self._load()
        default = ((0, 0), (0, 0), (0, 0))
        return self.by_index.get(int(monster_index), default)


monster_parts = MonsterPartsCatalog()


def _empty_itemdata() -> Dict[str, Any]:
    return {"inven_sn": 0, "item_index": 0, "item_type": 0, "item_count": 0}


# Client enum from BMNet.CrackStatusType
CRACK_STATUS_STANDBY = 0
CRACK_STATUS_SHARE = 1
CRACK_STATUS_IN_RIFT = 2


def _quests_module():
    import sys
    import importlib

    mod = sys.modules.get("QuestsHandlers.quests_handler")
    if mod is None:
        mod = importlib.import_module("QuestsHandlers.quests_handler")
    return mod


def _itemdata_entry(item_index: int, count: int = 1) -> Dict[str, Any]:
    idx = int(item_index)
    cnt = int(count)
    if idx <= 0 or cnt <= 0:
        return _empty_itemdata()
    return {
        "inven_sn": 0,
        "item_index": idx,
        "item_type": int(item_type_num_for_index(idx)),
        "item_count": cnt,
    }


def _monster_part_itemdatas(
    monster_index: int,
    drop_indices: Optional[List[int]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    last_drop = 0
    if drop_indices:
        for raw_idx in reversed(drop_indices):
            idx = _as_int(raw_idx, 0)
            if idx > 0:
                last_drop = idx
                break
    if last_drop > 0:
        return _itemdata_entry(last_drop, 1), _empty_itemdata(), _empty_itemdata()

    parts = monster_parts.get(monster_index)
    out: List[Dict[str, Any]] = []
    for drop_idx, loop_cnt in parts:
        if int(drop_idx) > 0 and int(loop_cnt) > 0:
            out.append(_itemdata_entry(int(drop_idx), int(loop_cnt)))
        else:
            out.append(_empty_itemdata())
    while len(out) < 3:
        out.append(_empty_itemdata())
    return out[0], out[1], out[2]


def _build_boss_spawn_data(quest_row: Optional[Dict[str, Any]], quest_index: int, quest_level: int) -> List[Dict[str, Any]]:
    if not quest_row:
        return []

    qh = _quests_module()
    boss_entries: List[Dict[str, Any]] = []
    quest_drop_indices: List[int] = []
    raw_drop_indices = quest_row.get("drop_items") if quest_row else None
    if isinstance(raw_drop_indices, list):
        quest_drop_indices = [
            _as_int(v, 0)
            for v in raw_drop_indices
            if _as_int(v, 0) > 0
        ]
    try:
        base_spawns = qh._build_spawn_monsters_from_spawner_index(quest_row)  # type: ignore[attr-defined]
    except Exception:
        base_spawns = []

    if not base_spawns:
        drop_preview: List[Dict[str, Any]] = []
        try:
            drop_preview = qh._drop_items_for_row(quest_row)  # type: ignore[attr-defined]
        except Exception:
            drop_preview = []

        boss_spawns: List[Dict[str, Any]] = []
        try:
            raw_spawners = qh.spawner_index.find_spawners_for_quest(  # type: ignore[attr-defined]
                quest_index,
                include_types=("Boss", "Monster"),
            )
        except Exception:
            raw_spawners = []

        if raw_spawners:
            try:
                slots = qh._monster_slots_for_row(quest_row)  # type: ignore[attr-defined]
            except Exception:
                slots = [0, 0, 0, 0, 0]
            try:
                default_idx = qh._default_monster_index(slots, quest_level)  # type: ignore[attr-defined]
            except Exception:
                default_idx = _as_int((quest_row or {}).get("default_monster"), 0)

            filtered: List[Dict[str, Any]] = []
            for sp in raw_spawners:
                sp_type = str(sp.get("type", "")).strip().lower()
                if sp_type == "boss":
                    filtered.append(sp)
            if not filtered:
                filtered = list(raw_spawners)

            for i, sp in enumerate(filtered, start=1):
                chosen = int(default_idx or 0)
                if 1 <= i <= len(slots):
                    slot_val = _as_int(slots[i - 1], 0)
                    if slot_val > 0:
                        chosen = slot_val
                if chosen <= 0:
                    continue
                guid = str(sp.get("guid") or sp.get("uid") or "").strip()
                p1, p2, p3 = _monster_part_itemdatas(int(chosen), quest_drop_indices)
                boss_spawns.append({
                    "uid": guid or f"auto-{quest_index}-{quest_level}-{i}",
                    "spawner_type": 2,
                    "index": int(chosen),
                    "drop_items": list(drop_preview),
                    "parts1_item": p1,
                    "parts2_item": p2,
                    "parts3_item": p3,
                })

        if boss_spawns:
            return boss_spawns

        monsters_raw = quest_row.get("monsters_raw") if quest_row else None
        indices = _parse_list_ints(monsters_raw) if monsters_raw else []
        if not indices:
            default_idx = _as_int(quest_row.get("default_monster"), 0) if quest_row else 0
            if default_idx > 0:
                indices = [default_idx]
        for i, idx in enumerate(indices or [], start=1):
            if idx <= 0:
                continue
            p1, p2, p3 = _monster_part_itemdatas(int(idx), quest_drop_indices)
            boss_entries.append({
                "uid": f"auto-{quest_index}-{quest_level}-{i}",
                "spawner_type": 2,
                "index": int(idx),
                "drop_items": list(drop_preview),
                "parts1_item": p1,
                "parts2_item": p2,
                "parts3_item": p3,
            })
        return boss_entries

    for entry in base_spawns:
        idx = _as_int(entry.get("index"), 0)
        if idx <= 0:
            continue
        guid = str(entry.get("uid", "")).strip()
        p1, p2, p3 = _monster_part_itemdatas(idx, quest_drop_indices)
        boss_entries.append({
            "uid": guid or f"auto-{quest_index}-{quest_level}-{len(boss_entries) + 1}",
            "spawner_type": 2,
            "index": idx,
            "drop_items": list(entry.get("drop_items", [])),
            "parts1_item": p1,
            "parts2_item": p2,
            "parts3_item": p3,
        })
    return boss_entries
def _resolve_crack_quest(
    catalog_index: int,
    *,
    quest_level_hint: int = 0,
    request_level: Optional[int] = None,
    catalog_row: Optional[Dict[str, Any]] = None,
) -> Tuple[int, int, Optional[Dict[str, Any]]]:
    """Resolve the quest index/level for a crack entry.

    Prefer the catalog index itself (TimeSpace crack quests reuse the same
    identifier in SystemData_Quest). Fall back to the legacy QuestIndex column
    when the dedicated quest row is missing.
    """

    idx = _as_int(catalog_index, 0)
    level_candidates: List[int] = []
    for lv in (request_level, quest_level_hint, _as_int((catalog_row or {}).get("quest_level"), 0), 1):
        lv_int = _as_int(lv, 0)
        if lv_int > 0 and lv_int not in level_candidates:
            level_candidates.append(lv_int)
    if not level_candidates:
        level_candidates.append(1)

    index_candidates: List[int] = []
    for cand in (idx, _as_int((catalog_row or {}).get("quest_index"), 0)):
        cand_int = _as_int(cand, 0)
        if cand_int > 0 and cand_int not in index_candidates:
            index_candidates.append(cand_int)
    if not index_candidates:
        index_candidates.append(idx)


    # First try the dedicated TimeSpace quest catalog – it keeps only crack quests
    # so an exact index/level match guarantees the client receives the correct map.
    level_map = timespace_quests.levels(idx)
    if level_map:
        for cand_level in level_candidates:
            row = level_map.get(int(cand_level))
            if row:
                return int(idx), int(cand_level), row
        first_level = min(level_map.keys())
        return int(idx), int(first_level), level_map[first_level]

    quest_module = _quests_module()
    resolved_row: Optional[Dict[str, Any]] = None
    resolved_index = index_candidates[0]
    resolved_level = level_candidates[0]

    candidate: Optional[Tuple[int, int, Dict[str, Any]]] = None
    for cand_idx in index_candidates:
        for cand_level in level_candidates:
            try:
                row = quest_module._quest_row(cand_idx, cand_level)  # type: ignore[attr-defined]
            except Exception:
                row = None
            if not row:
                continue
            qtype = (row.get("quest_type") or "").strip().lower()
            if "crack" not in qtype:
                continue
            if int(row.get("index", cand_idx)) == idx:
                return int(idx), int(cand_level), row
            if candidate is None:
                candidate = (int(cand_idx), int(cand_level), row)

    if candidate:
        resolved_index, resolved_level, resolved_row = candidate
        # If we eventually discovered a matching TimeSpace quest row while
        # walking the legacy catalog, prefer it over the fallback quest index.
        # Some deployments ship trimmed SystemData_Quest tables that only keep
        # the crack entries, so re-check here to avoid leaking the Normal quest
        # identifiers back to the client.
        ts_map = timespace_quests.levels(idx)
        if ts_map:
            row = ts_map.get(int(resolved_level))
            if not row:
                first_level = min(ts_map.keys())
                resolved_level = int(first_level)
                row = ts_map[first_level]
            return int(idx), int(resolved_level), row
        return int(resolved_index), max(1, int(resolved_level)), resolved_row

    ts_map = timespace_quests.levels(idx)
    if ts_map:
        first_level = min(ts_map.keys())
        return int(idx), int(first_level), ts_map[first_level]

    return int(idx), max(1, int(level_candidates[0])), None

def _new_crack_sn(owner_sn: int, index: int) -> int:
    stamp = int(time.time() * 1000)
    base = max(1, int(owner_sn or 1))
    return base * 1_000_000 + (int(index) % 1_000_000) * 1000 + (stamp % 1000)


def _ensure_crack_state(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        player_sn = _as_int(p.get("character_sn"), 0)
        st = p.get("cracks")
        changed = False
        if not isinstance(st, dict):
            st = {"open": [], "joined": []}
            p["cracks"] = st
            changed = True
        open_list = st.get("open")
        if not isinstance(open_list, list):
            open_list = []
            st["open"] = open_list
            changed = True
        if not isinstance(st.get("joined"), list):
            st["joined"] = []
            changed = True
        now = int(time.time())
        converted: List[Dict[str, Any]] = []
        for entry in open_list:
            if not isinstance(entry, dict):
                changed = True
                continue
            idx = _as_int(entry.get("crack_index"), 0)
            if idx <= 0:
                idx = _as_int(entry.get("index"), 0)
            if idx <= 0:
                changed = True
                continue
            row = cracks.get(idx) or {}
            quest_index, quest_level, _ = _resolve_crack_quest(
                idx,
                quest_level_hint=_as_int(entry.get("quest_level"), 0) or _as_int(row.get("quest_level"), 0),
                catalog_row=row,
            )
            limit = _as_int(entry.get("limit_player"), _as_int(row.get("limit_player"), 0))
            joined = max(0, _as_int(entry.get("joined_count"), 0))
            end_ts = _as_int(entry.get("end_ts"), 0)
            if end_ts <= 0:
                open_ts = _as_int(entry.get("open_ts"), now)
                open_time = max(0, _as_int(row.get("open_time"), 0))
                end_ts = open_ts + open_time
            owner_sn = _as_int(entry.get("owner_sn"), _as_int(entry.get("owner"), player_sn))
            sn = entry.get("crack_sn")
            if not sn:
                uid_text = entry.get("uid")
                try:
                    sn = int(str(uid_text).replace("-", "")) if uid_text else None
                except Exception:
                    sn = None
            if not sn:
                sn = _new_crack_sn(owner_sn or 1, idx)
            name = entry.get("master_character_name") or p.get("character_name", "") or ""
            status = _as_int(entry.get("status_type"), 0)
            if owner_sn and owner_sn == player_sn:
                if status != CRACK_STATUS_IN_RIFT and joined >= 1:
                    status = CRACK_STATUS_IN_RIFT
                    entry["status_type"] = status
                    changed = True
            else:
                if status == CRACK_STATUS_STANDBY and joined > 0:
                    status = CRACK_STATUS_SHARE
                    entry["status_type"] = status
                    changed = True
                elif status not in (CRACK_STATUS_STANDBY, CRACK_STATUS_SHARE, CRACK_STATUS_IN_RIFT):
                    status = CRACK_STATUS_SHARE if joined > 0 else CRACK_STATUS_STANDBY
                    entry["status_type"] = status
                    changed = True
            if _as_int(entry.get("quest_index"), 0) != quest_index:
                entry["quest_index"] = quest_index
                changed = True
            if _as_int(entry.get("quest_level"), 0) != quest_level:
                entry["quest_level"] = quest_level
                changed = True
            converted.append({
                "crack_sn": int(sn),
                "crack_index": idx,
                "master_character_name": str(name),
                "status_type": status,
                "limit_player": max(0, limit),
                "joined_count": joined,
                "end_ts": max(now, int(end_ts)),
                "owner_sn": int(owner_sn or 0),
                "uid": str(entry.get("uid") or sn),
            })
        if converted != open_list:
            st["open"] = converted
            changed = True
        if changed:
            db._save()
        return st


def _cracks_data(state: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], bool]:
    now = int(time.time())
    out: List[Dict[str, Any]] = []
    changed = False
    keep: List[Dict[str, Any]] = []
    for entry in state.get("open", []):
        if not isinstance(entry, dict):
            changed = True
            continue
        idx = _as_int(entry.get("crack_index"), 0)
        if idx <= 0:
            changed = True
            continue
        row = cracks.get(idx) or {}
        limit = entry.get("limit_player")
        if limit is None:
            limit = _as_int(row.get("limit_player"), 0)
            entry["limit_player"] = max(0, int(limit))
            changed = True
        limit_int = max(0, int(limit))
        joined = max(0, _as_int(entry.get("joined_count"), 0))
        remain = max(0, limit_int - joined) if limit_int else 0
        open_time = max(0, _as_int(row.get("open_time"), 0))
        end_ts = _as_int(entry.get("end_ts"), 0)
        if end_ts <= 0:
            end_ts = now + open_time
            entry["end_ts"] = end_ts
            changed = True
        play_end_sec = max(0, end_ts - now)
        sn = entry.get("crack_sn")
        if not sn:
            sn = _new_crack_sn(entry.get("owner_sn") or 1, idx)
            entry["crack_sn"] = int(sn)
            changed = True
        name = entry.get("master_character_name")
        if name is None:
            name = ""
            entry["master_character_name"] = name
            changed = True
        out.append({
            "crack_sn": int(sn),
            "crack_index": idx,
            "play_end_sec": play_end_sec,
            "master_character_name": str(name),
            "add_member_count": remain,
            "status_type": _as_int(entry.get("status_type"), 0),
        })
        keep.append(entry)
    if len(keep) != len(state.get("open", [])):
        state["open"] = keep
        changed = True
    return out, changed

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

def handle_crack_share_del(udid: str, crack_ref: Optional[str]) -> Dict[str, Any]:
    st = _ensure_crack_state(udid)
    uid = str(crack_ref) if crack_ref is not None else None
    idx = _as_int(crack_ref, 0)
    with db.lock:
        filtered: List[Dict[str, Any]] = []
        for entry in st.get("open", []):
            if uid and str(entry.get("uid")) == uid:
                continue
            if idx > 0 and _as_int(entry.get("crack_index"), 0) == idx:
                continue
            filtered.append(entry)
        removed = len(filtered) != len(st.get("open", []))
        st["open"] = filtered
        cracks_data, changed = _cracks_data(st)
        if removed or changed:
            db._save()
    out = _ok_base()
    out["cracks_data"] = cracks_data
    return out


def handle_crack_list(udid: str) -> Dict[str, Any]:
    st = _ensure_crack_state(udid)
    with db.lock:
        cracks_data, changed = _cracks_data(st)
        if changed:
            db._save()
    out = _ok_base()
    out["cracks_data"] = cracks_data
    return out


def handle_crack_open(udid: str, index: int, *, is_gem: bool = False) -> Dict[str, Any]:
    idx = _as_int(index, 0)
    if idx <= 0:
        idx = cracks.first_index()
    row = cracks.get(idx) or {}
    quest_index, quest_level, _ = _resolve_crack_quest(
        idx,
        quest_level_hint=_as_int(row.get("quest_level"), 0),
        catalog_row=row,
    )
    off_idx = _as_int(row.get("offering_index"), 0)
    off_cnt = max(0, _as_int(row.get("offering_amount"), 0))
    price = _as_int(row.get("summon_gem"), 0)

    used_gem = bool(is_gem)
    consumed_slot = None
    if off_idx > 0 and off_cnt > 0 and not used_gem:
        consumed_slot = db.consume_item(udid, off_idx, off_cnt)
        if not consumed_slot:
            used_gem = True  # fallback to gem if the player has no offerings left

    cur_before = db.get_currency(udid)
    if used_gem and price > 0 and cur_before.get("gem", 0) < price:
        st = _ensure_crack_state(udid)
        cracks_data, _ = _cracks_data(st)
        out = _ok_base()
        out.update({
            "error_code": 1,
            "result": 1,
            "status": 1,
            "success": False,
            "remain_gem": int(cur_before.get("gem", 0)),
            "item_data": _empty_itemdata(),
            "cracks_data": cracks_data,
            "server_note": "crack-open-not-enough-gem",
        })
        return out

    if used_gem and price > 0:
        cur = db.adjust_currency(udid, gem=-price)
    else:
        cur = cur_before

    now = int(time.time())
    with db.lock:
        st = _ensure_crack_state(udid)
        p = db.get_player(udid)
        owner_sn = _as_int(p.get("character_sn"), 0) or 1
        owner_name = (p.get("character_name") or "").strip()
        limit = max(0, _as_int(row.get("limit_player"), 0))
        open_time = max(0, _as_int(row.get("open_time"), 0))
        crack_sn = _new_crack_sn(owner_sn, idx)
        entry = {
            "crack_sn": crack_sn,
            "crack_index": idx,
            "master_character_name": owner_name,
            "status_type": CRACK_STATUS_IN_RIFT,
            "limit_player": limit,
            "joined_count": 1,
            "end_ts": now + open_time,
            "owner_sn": owner_sn,
            "uid": str(crack_sn),
            "quest_index": quest_index,
            "quest_level": quest_level,
            "open_ts": now,
        }
        st["open"] = [e for e in st["open"] if _as_int(e.get("crack_index"), 0) != idx]
        st["open"].append(entry)
        cracks_data, changed = _cracks_data(st)
        if changed or True:
            db._save()

    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "item_data": consumed_slot if consumed_slot else _empty_itemdata(),
        "cracks_data": cracks_data,
    })
    return out


def handle_crack_join(udid: str, index: int = 0) -> Dict[str, Any]:
    idx = _as_int(index, 0)
    if idx <= 0:
        idx = cracks.first_index()
    row = cracks.get(idx) or {}
    cost = _as_int(row.get("join_bone"), 0)
    cur = db.adjust_currency(udid, bone=-cost) if cost > 0 else db.get_currency(udid)
    with db.lock:
        st = _ensure_crack_state(udid)
        updated = False
        for entry in st.get("open", []):
            if _as_int(entry.get("crack_index"), 0) != idx:
                continue
            entry["joined_count"] = max(0, _as_int(entry.get("joined_count"), 0)) + 1
            limit = max(0, _as_int(entry.get("limit_player"), 0))
            if limit > 0 and entry["joined_count"] > limit:
                entry["joined_count"] = limit
            if _as_int(entry.get("status_type"), 0) == CRACK_STATUS_STANDBY:
                entry["status_type"] = CRACK_STATUS_SHARE
            updated = True
            break
        cracks_data, changed = _cracks_data(st)
        if updated or changed:
            db._save()
    out = _ok_base()
    out.update({
        "remain_bone": int(cur.get("bone", 0)),
        "cracks_data": cracks_data,
    })
    return out


def handle_create_crack(
    udid: str,
    index: int,
    *,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    requested_idx = _as_int(index, 0)
    idx = requested_idx if requested_idx > 0 else cracks.first_index()

    row = cracks.get(idx)
    catalog_idx = idx
    if not row:
        for cand_idx, cand_row in list(cracks.by_index.items()):
            if _as_int(cand_row.get("quest_index"), 0) == requested_idx:
                row = cand_row
                catalog_idx = _as_int(cand_row.get("index"), cand_idx)
                break
            if _as_int(cand_idx, 0) == requested_idx and cand_row:
                row = cand_row
                catalog_idx = _as_int(cand_row.get("index"), cand_idx)
                break
    if not row:
        row = {}

    quest_index, quest_level, quest_row = _resolve_crack_quest(
        catalog_idx,
        quest_level_hint=_as_int(row.get("quest_level"), 0),
        request_level=_as_int((extra or {}).get("crack_level"), 0),
        catalog_row=row,
    )

    boss_data = _build_boss_spawn_data(quest_row, quest_index, quest_level)
    comrade_data: List[Dict[str, Any]] = []

    now = int(time.time())
    with db.lock:
        st = _ensure_crack_state(udid)
        updated = False
        for entry in st.get("open", []):
            entry_idx = _as_int(entry.get("crack_index"), 0)
            if entry_idx not in (idx, catalog_idx, requested_idx):
                continue
            entry["status_type"] = CRACK_STATUS_IN_RIFT
            entry["joined_count"] = max(1, _as_int(entry.get("joined_count"), 0))
            entry["quest_index"] = quest_index
            entry["quest_level"] = quest_level
            if _as_int(entry.get("end_ts"), 0) <= now:
                open_time = _as_int(row.get("open_time"), 0)
                if open_time > 0:
                    entry["end_ts"] = now + open_time
            updated = True
            break
        if updated:
            _ = _cracks_data(st)
            db._save()

    out = _ok_base()
    out.update({
        # The client expects `crack_index` in the response to match the quest
        # identifier it should load, not the catalog index that was supplied in
        # the request. See CrackSection.OnCreateCrack where the value is fed
        # directly into `QuestMgr.Find(index, level)`.
        "crack_index": int(quest_index),
        "crack_level": int(quest_level),
        "boss_data": boss_data,
        "comrade_data": comrade_data,
        "character_buff": [],
    })
    # Preserve the actual crack catalog entry for callers that inspect the
    # extended payload (e.g. admin tooling or telemetry dumps).
    out["catalog_crack_index"] = int(catalog_idx or idx)
    return out

    out = _ok_base()
    out.update({
        # The client expects `crack_index` in the response to match the quest
        # identifier it should load, not the catalog index that was supplied in
        # the request. See CrackSection.OnCreateCrack where the value is fed
        # directly into `QuestMgr.Find(index, level)`.
        "crack_index": int(quest_index),
        "crack_level": int(quest_level),
        "boss_data": boss_data,
        "comrade_data": comrade_data,
        "character_buff": [],
    })
    # Preserve the actual crack catalog entry for callers that inspect the
    # extended payload (e.g. admin tooling or telemetry dumps).
    out["catalog_crack_index"] = int(catalog_idx or idx)
    return out

def handle_fail_crack(
    udid: str,
    crack_ref: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    st = _ensure_crack_state(udid)
    uid = str(crack_ref) if crack_ref is not None else None
    idx = _as_int(crack_ref, 0)
    with db.lock:
        filtered: List[Dict[str, Any]] = []
        for entry in st.get("open", []):
            if uid and str(entry.get("uid")) == uid:
                continue
            if idx > 0 and _as_int(entry.get("crack_index"), 0) == idx:
                continue
            filtered.append(entry)
        if len(filtered) != len(st.get("open", [])):
            st["open"] = filtered
            db._save()
    out = _ok_base()
    out["achieve_update_datas"] = list((extra or {}).get("achieve_update_datas", []))
    return out


def _add_character_exp(udid: str, exp_gain: int) -> int:
    with db.lock:
        p = db.get_player(udid)
        p["character_exp"] = int(p.get("character_exp", 0)) + max(0, int(exp_gain))
        db._save()
        return int(p["character_exp"])

def _grant_item_to_inventory(udid: str, item_index: int, count: int) -> Dict[str, Any]:
    slot = db.add_item(udid, int(item_index), int(count), equipped=False)
    return build_inventorydata(slot)


  
def _grant_item_to_inventory(udid: str, item_index: int, count: int) -> Dict[str, Any]:
    slot = db.add_item(udid, int(item_index), int(count), equipped=False)
    return build_inventorydata(slot)

def handle_success_crack(
    udid: str,
    crack_ref: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    uid = str(crack_ref) if crack_ref is not None else None
    idx_hint = _as_int(crack_ref, 0)
    row = None
    used_entry: Optional[Dict[str, Any]] = None
    target_idx = 0
    with db.lock:
        st = _ensure_crack_state(udid)
        for entry in list(st.get("open", [])):
            entry_idx = _as_int(entry.get("crack_index"), 0)
            entry_uid = str(entry.get("uid")) if entry.get("uid") is not None else None
            if uid and entry_uid == uid:
                target_idx = entry_idx
            elif idx_hint and entry_idx == idx_hint:
                target_idx = entry_idx
            if target_idx:
                used_entry = dict(entry)
                st["open"].remove(entry)
                row = cracks.get(target_idx)
                db._save()
                break
        else:
            if st.get("open"):
                entry = st["open"].pop(0)
                target_idx = _as_int(entry.get("crack_index"), 0)
                used_entry = dict(entry)
                row = cracks.get(target_idx)
                db._save()

    reward = _grant_crack_reward(udid, row)
    _ = reward["currency"]

    total_remain_items: List[Dict[str, Any]] = []
    for slot in reward.get("items", []):
        try:
            total_remain_items.append(build_inventorydata(slot))
        except Exception:
            continue

    quest_index_hint = _as_int((used_entry or {}).get("quest_index"), 0)
    quest_level_hint = _as_int((used_entry or {}).get("quest_level"), 0)
    quest_index, quest_level, q_row = _resolve_crack_quest(
        target_idx or quest_index_hint or _as_int((row or {}).get("index"), 0),
        quest_level_hint=quest_level_hint or _as_int((row or {}).get("quest_level"), 0),
        request_level=quest_level_hint,
        catalog_row=row,
    )

    req = extra or {}
    add_reward_gold = _as_int(req.get("add_reward_gold"), 0)
    add_reward_exp = _as_int(req.get("add_reward_exp"), 0)
    items_drop_in = req.get("items_drop") or []
    ach_updates = req.get("achieve_update_datas") or []
    quest_flags = req.get("quest") or []

    if q_row:
        reward_gold = _as_int(q_row.get("event_gold"), 0) or _as_int(q_row.get("gold"), 0)
        reward_exp = _as_int(q_row.get("event_exp"), 0) or _as_int(q_row.get("exp"), 0)
    else:
        reward_gold = 0
        reward_exp = 0

    stars = 0
    try:
        stars = sum(1 for v in quest_flags if bool(v))
    except Exception:
        stars = 0
    if stars <= 0:
        stars = 3
    if stars >= 3:
        clear_rank = 2
    elif stars == 2:
        clear_rank = 3
    elif stars == 1:
        clear_rank = 4
    else:
        clear_rank = 5

    get_items_drop: List[Dict[str, Any]] = []
    for rec in items_drop_in:
        idx = _as_int(rec.get("item_index"), 0)
        cnt = _as_int(rec.get("item_count"), 0)
        if idx <= 0 or cnt <= 0:
            continue
        get_items_drop.append(_itemdata_entry(idx, cnt))
        total_remain_items.append(_grant_item_to_inventory(udid, idx, cnt))

    remain_currency = db.adjust_currency(udid, gold=int(reward_gold + add_reward_gold))
    remain_exp = _add_character_exp(udid, int(reward_exp + add_reward_exp))

    get_quest_items: List[Dict[str, Any]] = []

    out = _ok_base()
    crack_index_out = quest_index or target_idx or _as_int((row or {}).get("index"), 0) or idx_hint
    out.update({
        "crack_index": int(crack_index_out),
        "crack_level": int(quest_level),
        "clear_rank": int(clear_rank),
        "get_exp": int(add_reward_exp),
        "reward_exp": int(reward_exp),
        "remain_exp": int(remain_exp),
        "get_gold": int(add_reward_gold),
        "reward_gold": int(reward_gold),
        "remain_gold": int(remain_currency.get("gold", 0)),
        "get_items_drop": get_items_drop,
        "get_quest_Items": get_quest_items,
        "total_remain_items": total_remain_items,
        "achieve_update_datas": ach_updates,
        "shop_index": 0,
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
