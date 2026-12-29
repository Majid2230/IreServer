"""Campaign progression and UID-bound encounter data for the supplied Android scenes."""
from . import scene_index, encounters, reward_skills, discovery, campaign_roles, scavenging
from expansion import vanilla_world, world_rules
from .objectives import quest_rank, subquest_exp
import re
from typing import Dict, Any, List, Optional, Tuple, Iterable
from collections import OrderedDict, defaultdict
import os, csv, time, json, random

from player_db import db  # JSON DB with RLock and atomic save
from WorldUtilities.items_handler import (
    build_inventorydata,
    item_type_num_for_index as util_item_type_num_for_index,
)


# --------------------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------------------
SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # Go up one level from QuestsHandlers
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))

WORLD_BOSS_CSV = os.path.join(DB_DIR, "SystemData_WorldBoss.csv")
CRACK_CSV      = os.path.join(DB_DIR, "SystemData_Crack.csv")
QUEST_CSV      = os.path.join(DB_DIR, "SystemData_Quest.csv")
MONSTER_CSV    = os.path.join(DB_DIR, "SystemData_Monster.csv")
ITEM_CSV       = os.path.join(DB_DIR, "SystemData_Item.csv")
PACKAGE_CSV    = os.path.join(DB_DIR, "SystemData_Package.csv")
SPAWNER_JSON   = os.path.join(DB_DIR, "QuestIndex_Spawners.json")

# SpawnerType enum values (client): Item=0, Monster=1, Boss=2, Corrupt=3, Companion=4, Object=5
SPAWNER_MONSTER = 1

# Conservative fallback monster index
DEFAULT_MONSTER_INDEX = 1


def _rank_to_star(rank: int) -> int:
    # Your success handler stores "rank": 2 for 3★, 3 for 2★, 4 for 1★ (0 if none).
    if rank and rank <= 2:
        return 3
    if rank == 3:
        return 2
    if rank == 4:
        return 1
    return 0

def _is_main_quest(qtype: str) -> bool:
    # Only mainline categories
    t = (qtype or "").strip().upper()
    return t in ("PROLOGUE", "NORMAL", "STORYQUEST")

# --------------------------------------------------------------------------------------
# BMNet.ItemType name → number map (from your Ire_dll / BMNet enum)
# --------------------------------------------------------------------------------------
BMNET_ITEMTYPE_BY_NAME: Dict[str, int] = {
    "None": -1,
    "Gauntlet": 0, "Blade": 1, "Lance": 2, "Dual": 3, "Hammer": 4, "Tachi": 5, "OneHand": 6,
    "Head": 100, "Upper": 101, "Lower": 102, "Gloves": 103, "Boots": 104, "Cape": 105,
    "Necklace": 200, "Ring": 201, "Bracelet": 202,
    "Material": 300, "WeaponUpgrade": 301, "ArmorUpgrade": 302, "Buff": 303, "Recovery": 304, "Revive": 305,
    "Shard": 306, "Summon": 307, "Hide": 308, "AddCrackSlot": 309, "ChargeEco": 310, "Rescue": 311,
    "Box": 312, "Exp": 313,
    "Shootable": 350, "BloodMemory": 351, "Salvation": 352,
    "ShardOffensive": 400, "ShardDefensive": 401, "ShardAssisted": 402,
}

def _norm_name(s: str) -> str:
    # Robust normalization: ignore case, spaces, underscores, hyphens.
    return (s or "").replace(" ", "").replace("_", "").replace("-", "").upper()

_BMNET_NORM: Dict[str, int] = { _norm_name(k): v for k, v in BMNET_ITEMTYPE_BY_NAME.items() }


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------
def _ok_base() -> Dict[str, Any]:
    return {"error_code": 0, "result": 0, "success": True, "status": 0}

def _as_int(v, default=0) -> int:
    try:
        if v is None: return int(default)
        if isinstance(v, bool): return int(v)
        if isinstance(v, int): return v
        if isinstance(v, float): return int(round(v))
        s = str(v).strip()
        if s == "": return int(default)
        f = float(s); i = int(f)
        return i if abs(f - i) < 1e-6 else int(round(f))
    except Exception:
        return int(default)

def _parse_list_ints(s: Optional[str]) -> List[int]:
    if not s: return []
    s = str(s).replace(" ", "")
    out: List[int] = []
    for chunk in s.replace("|", ",").split(","):
        if not chunk or chunk == "0": continue
        try:
            n = int(float(chunk))
            if n != 0: out.append(n)
        except Exception:
            pass
    return out

def _parse_list_uids(s: Optional[str]) -> List[str]:
    """
    Legacy parser for Quest CSV 'Monsters' column when used as UID tokens.
    Retained for compatibility (not used by the new spawn logic).
    """
    if not s: return []
    out: List[str] = []
    for chunk in str(s).replace("|", ",").split(","):
        t = (chunk or "").strip()
        if not t or t == "0":
            continue
        out.append(t)
    return out

def _monsters5_from_raw(s: Optional[str]) -> List[int]:
    """
    Parse the CSV 'Monsters' field into EXACTLY 5 integer slots.
    Zeros are kept to preserve positions.
    """
    parts = [p.strip() for p in str(s or "").replace("|", ",").split(",")]
    vals: List[int] = []
    for p in parts[:5]:
        try:
            vals.append(int(float(p)) if p else 0)
        except Exception:
            vals.append(0)
    while len(vals) < 5:
        vals.append(0)
    return vals[:5]

def _now() -> int:
    return int(time.time())


# --------------------------------------------------------------------------------------
# Item type resolver (Index → BMNet.ItemType)
# --------------------------------------------------------------------------------------
class _ItemTypeResolver:
    """
    Resolve item_index → BMNet.ItemType number using SystemData_Item.csv.
    Strategy:
      1) Try row['Type'] (e.g., Gauntlet, Dual, Necklace, Box, Shootable, …)
      2) Fallback to row['Category'] (e.g., Material, Recovery, Exp)
      3) Else 0
    """
    def __init__(self, path: str = ITEM_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, int] = {}
        self._load(force=True)

    def _code_for_row(self, row: Dict[str, str]) -> int:
        t = _norm_name(row.get("Type", ""))
        c = _norm_name(row.get("Category", ""))
        if t and t in _BMNET_NORM:
            return int(_BMNET_NORM[t])
        if c and c in _BMNET_NORM:
            return int(_BMNET_NORM[c])
        return 0

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return

        mp: Dict[int, int] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx: continue
                    mp[idx] = self._code_for_row(row)
                except Exception:
                    pass
        self.by_index = mp
        self._mtime = m

    def item_type_num_for_index(self, index: int) -> int:
        self._load()
        code = int(self.by_index.get(int(index), 0))
        if code == 0:
            code = int(util_item_type_num_for_index(index))
        return code

itemtype_resolver = _ItemTypeResolver()


# --------------------------------------------------------------------------------------
# Lightweight item index set for existence checks (items + packages)
# --------------------------------------------------------------------------------------
_EQUIP_CATEGORY_NAMES = {"weapon", "armor", "accessory"}
_EQUIP_TYPE_NAMES = {
    "gauntlet",
    "blade",
    "lance",
    "dual",
    "hammer",
    "tachi",
    "onehand",
    "shootable",
    "head",
    "upper",
    "lower",
    "gloves",
    "boots",
    "cape",
    "necklace",
    "ring",
    "bracelet",
}


class ItemIndexSet:
    def __init__(self, item_csv: str = ITEM_CSV, package_csv: str = PACKAGE_CSV):
        self.item_csv = item_csv
        self.package_csv = package_csv
        self._mtime_items = 0.0
        self._mtime_pkg   = 0.0
        self._set: set[int] = set()
        self._item_ids: set[int] = set()
        self._pkg_ids: set[int] = set()
        self._item_info: Dict[int, Dict[str, Any]] = {}
        self._pkg_info: Dict[int, Dict[str, Any]] = {}
        self._pkg_entries: Dict[int, List[Dict[str, Any]]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        updated = False
        if os.path.isfile(self.item_csv):
            m = os.path.getmtime(self.item_csv)
            if force or m > self._mtime_items:
                s: set[int] = set()
                info: Dict[int, Dict[str, Any]] = {}
                with open(self.item_csv, "r", encoding="utf-8-sig", newline="") as f:
                    for row in csv.DictReader(f):
                        try:
                            idx = _as_int(row.get("Index"), 0)
                        except Exception:
                            idx = 0
                        if not idx:
                            continue
                        s.add(idx)
                        info[idx] = {
                            "category": (row.get("Category") or ""),
                            "type": (row.get("Type") or ""),
                            "subgroup": (row.get("SubGroup") or ""),
                            "grade": (row.get("Grade") or ""),
                            "localize": row.get("Localize"),
                            "rarity": row.get("Rarity"),
                        }
                self._mtime_items = m
                self._item_ids = s
                self._item_info = info
                updated = True
        if os.path.isfile(self.package_csv):
            m = os.path.getmtime(self.package_csv)
            if force or m > self._mtime_pkg:
                s: set[int] = set()
                info: Dict[int, Dict[str, Any]] = {}
                entries: Dict[int, List[Dict[str, Any]]] = {}
                with open(self.package_csv, "r", encoding="utf-8-sig", newline="") as f:
                    for row in csv.DictReader(f):
                        try:
                            idx = _as_int(row.get("Index"), 0)
                        except Exception:
                            idx = 0
                        if not idx:
                            continue
                        s.add(idx)
                        info[idx] = {
                            "category": (row.get("RewardType") or ""),
                            "type": (row.get("RewardType") or ""),
                            "subgroup": "Package",
                            "grade": "0",
                        }
                        entry = {
                            "reward_type": (row.get("RewardType") or "").strip(),
                            "reward_amount": _as_int(row.get("RewardAmount"), 0),
                            "item_index": _as_int(row.get("ItemIndex"), 0),
                            "level_up": _as_int(row.get("LevelUp"), 0),
                        }
                        entries.setdefault(idx, []).append(entry)
                self._mtime_pkg = m
                self._pkg_ids = s
                self._pkg_info = info
                self._pkg_entries = entries
                updated = True
        if updated:
            combined: set[int] = set(self._item_ids)
            combined.update(self._pkg_ids)
            self._set = combined

    def exists(self, idx: int) -> bool:
        self._load(); return int(idx) in self._set

    def exists_in_items(self, idx: int) -> bool:
        self._load(); return int(idx) in self._item_ids

    def exists_in_packages(self, idx: int) -> bool:
        self._load(); return int(idx) in self._pkg_ids

    def info(self, idx: int) -> Optional[Dict[str, Any]]:
        self._load()
        i = int(idx)
        if i in self._item_info:
            return self._item_info[i]
        if i in self._pkg_info:
            return self._pkg_info[i]
        return None

    def package_entries(self, idx: int) -> List[Dict[str, Any]]:
        self._load()
        return list(self._pkg_entries.get(int(idx), []))

    def equipment_ranks(self, offers):
        """Group only the ranks actually offered for each weapon or armor piece."""
        self._load()
        lines = defaultdict(list)
        for i in dict.fromkeys(offers):
            item = self._item_info.get(i)
            if not item or item["category"] not in ("Weapon", "Armor"):
                continue
            if not item["localize"] or not item["rarity"]:
                continue
            key = item["category"], item["type"], item["localize"], item["rarity"]
            lines[key].append((int(item["grade"]), i))
        return [tuple(i for grade, i in sorted(line)) for line in lines.values() if len(line) > 1]

_items_index = ItemIndexSet()


def _resolve_reward_item_index(idx):
    # The missing 155xxx reward tables are not item IDs. Numeric offsets
    # would grant unrelated equipment and can leave invalid inventory rows.
    return idx if _items_index.exists_in_items(idx) else 0


def _expand_reward_entries(
    idx: int,
    count: int = 1,
    visited: Optional[set[int]] = None,
) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    """
    Expand a reward entry (item/package/currency) into concrete item drops and currency.

    Returns (items, currency) where items is a list of (item_index, count).
    Currency keys follow DB currency names: gem, gold, bone, mileage.
    """
    item_idx = int(idx or 0)
    qty = int(count or 0)
    if item_idx <= 0 or qty <= 0:
        return [], {}

    if visited is None:
        visited = set()

    if item_idx in visited:
        return [], {}

    if _items_index.exists_in_packages(item_idx):
        visited.add(item_idx)
        items: List[Tuple[int, int]] = []
        currency: defaultdict[str, int] = defaultdict(int)
        for entry in _items_index.package_entries(item_idx):
            rtype = (entry.get("reward_type") or "").strip().lower()
            amount = _as_int(entry.get("reward_amount"), 0) * qty
            target = _as_int(entry.get("item_index"), 0)

            if rtype in ("item", "box", "package", ""):
                if target <= 0 or amount <= 0:
                    continue
                sub_items, sub_currency = _expand_reward_entries(target, amount, visited)
                items.extend(sub_items)
                for cur, val in sub_currency.items():
                    currency[cur] += int(val)
            elif rtype in ("gem", "gold", "bone", "mileage"):
                if amount > 0:
                    currency[rtype] += int(amount)
            else:
                if target <= 0 or amount <= 0:
                    continue
                sub_items, sub_currency = _expand_reward_entries(target, amount, visited)
                items.extend(sub_items)
                for cur, val in sub_currency.items():
                    currency[cur] += int(val)

        visited.remove(item_idx)
        return items, dict(currency)

    resolved = _resolve_reward_item_index(item_idx)
    if resolved <= 0:
        return [], {}
    return [(resolved, qty)], {}


# --------------------------------------------------------------------------------------
# Monster CSV catalog (with Localize→UID mapping)
# --------------------------------------------------------------------------------------
class MonsterCatalog:
    """
    by_index[idx]    = { index, level, localize }
    by_localize[uid] = [ rec, rec, ... ] sorted by level
    """
    def __init__(self, path: str = MONSTER_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self.by_localize: Dict[int, List[Dict[str, Any]]] = {}
        self._ordered: List[Dict[str, Any]] = []
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}; self.by_localize = {}; self._ordered = []; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return

        by: Dict[int, Dict[str, Any]] = {}
        by_loc: Dict[int, List[Dict[str, Any]]] = {}
        ordered: List[Dict[str, Any]] = []

        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx: continue
                    rec = {
                        "index": idx,
                        "level": _as_int(row.get("Level"), 1),
                        "name": (row.get("Name") or "").strip(),
                        "resource": (row.get("Resource") or "").strip(),
                        "group": (row.get("Group") or "").strip(),
                        "localize": _as_int(row.get("Localize"), 0),
                    }
                    by[idx] = rec
                    ordered.append(rec)
                    loc = int(rec["localize"])
                    if loc:
                        by_loc.setdefault(loc, []).append(rec)
                except Exception:
                    pass

        ordered.sort(key=lambda r: (int(r.get("level", 0)), int(r.get("index", 0))))
        for loc, arr in by_loc.items():
            arr.sort(key=lambda r: (int(r.get("level", 0)), int(r.get("index", 0))))

        self.by_index = by
        self.by_localize = by_loc
        self._ordered = ordered
        self._mtime = m

    def get(self, index: int) -> Optional[Dict[str, Any]]:
        self._load(); return self.by_index.get(int(index))

    def first_index(self) -> int:
        self._load(); return min(self.by_index.keys()) if self.by_index else DEFAULT_MONSTER_INDEX

    def pick_for_level(self, target_level: int) -> int:
        self._load()
        if not self._ordered:
            return DEFAULT_MONSTER_INDEX
        t = int(target_level or 1)
        for rec in self._ordered:
            if int(rec.get("level", 0)) >= t:
                return int(rec["index"])
        return int(self._ordered[-1]["index"])

monsters = MonsterCatalog()


# --------------------------------------------------------------------------------------
# QuestType name <-> number map (best-effort verification only)
# --------------------------------------------------------------------------------------
_QUESTTYPE_NAME_TO_NUM: Dict[str, int] = {
    "NORMAL": 0,
    "EPISODE": 1,
    "PROLOGUE": 2,
    "DESPAIR": 10,
    "DUNGEON": 8,
    "STORYQUEST": 7,
    "FRIENDLYMATCH": 9,
    "GUILDRAID": 11,
    "SALVATION": 6,
}
def _questtype_num_from_text(txt: str) -> Optional[int]:
    t = (txt or "").strip()
    if t == "": return None
    if t.isdigit() or (t.startswith("-") and t[1:].isdigit()):
        return int(t)
    return _QUESTTYPE_NAME_TO_NUM.get(t.upper())


# --------------------------------------------------------------------------------------
# Quest catalog — EXACT row by (Index, QuestLevel)
# --------------------------------------------------------------------------------------
class QuestCatalog:
    """
    by_key[(index,level)] = normalized dict with the columns we need.
    - Keeps both a parsed token list and the raw Monsters string so we can derive 5 slots.
    """
    def __init__(self, path: str = QUEST_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_key: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_key = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return

        by: Dict[Tuple[int, int], Dict[str, Any]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    lv  = _as_int(row.get("QuestLevel"), 0)
                    if not idx or lv <= 0:
                        continue
                    monsters_raw = (row.get("Monsters") or "")
                    meta = {
                        "index": idx,
                        "level": lv,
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
                        "add_friend": (row.get("AddFriend") or "").strip(),
                        "expedition": _as_int(row.get("Expedition"), 0),
                        "event_flow": (row.get("EventFlow") or "").strip(),
                        "monsters": _parse_list_uids(monsters_raw),   # kept for compatibility
                        "monsters_raw": monsters_raw,                 # used by new spawn logic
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
                    by[(idx, lv)] = meta
                except Exception:
                    pass

        self.by_key = by
        self._mtime = m

    def get_exact(self, index: int, level: int) -> Optional[Dict[str, Any]]:
        self._load()
        return self.by_key.get((int(index), int(level)))

quests = QuestCatalog()


# --------------------------------------------------------------------------------------
# Rewards & previews (WITH item_type)
# --------------------------------------------------------------------------------------
def _drop_items_for_row(row: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Build a boss or chest roll. Includes correct 'item_type'.
    """
    items: List[Dict[str, Any]] = []
    if not row: return items
    kept = [di for di in (row.get("drop_items") or []) if _items_index.exists(di)]
    if not kept:
        return items

    picks = list(kept)
    random.shuffle(picks)
    featured = row.get("featured_ids")
    if featured:
        # Draw one signature from the shuffled list without replacement.
        # Leave the distribution of all remaining items intact.
        first = next((j for j in picks if j in featured), None)
        if first is None:
            raise ValueError("Boss has no valid signature item")
        picks.remove(first)
        picks.insert(0,first)

    for di in picks[:3]:
        items.append({
            "inven_sn": 0,
            "item_index": int(di),
            "item_type": itemtype_resolver.item_type_num_for_index(di),
            "item_count": 1
        })
    return items

# --------------------------------------------------------------------------------------
# Spawner index (QuestIndex_Spawners.json)
# --------------------------------------------------------------------------------------
_LOG_SPAWN = str(os.environ.get("IRE_LOG_SPAWNS", "0")).lower() in ("1", "true", "yes", "y", "on")
def _log_spawn(*args):
    if _LOG_SPAWN:
        try:
            print("[CreateQuest]", *args)
        except Exception:
            pass


class _SpawnerIndex:
    """
    Loads and caches QuestIndex_Spawners.json with mtime-based reload.

    Expected shape:
    {
      "level12_export": {
        "20001": [
          {"type":"Monster","guid":"...","spawner_file":"..."},
          ...
        ],
        ...
      },
      "level100_export": { ... }
    }
    """
    def __init__(self, path: str = SPAWNER_JSON):
        self.path = path
        self._mtime = 0.0
        self.scenes = scene_index.levels(os.path.join(os.path.dirname(path), scene_index.DEFAULT.name))
        self._data: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self._data = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
        self._data = data
        self._mtime = m

    def _refresh(self):
        try:
            self._load(force=False)
        except Exception:
            pass

    def find_spawners_for_quest(
        self,
        quest_index: int,
        include_types: Optional[Iterable[str]] = ("Monster",),
    ) -> List[Dict[str, Any]]:
        self._refresh()
        qkey = str(world_rules.scene_id(int(quest_index)))
        include_norm = tuple(t.lower() for t in include_types) if include_types is not None else None
        # Supplement the older dump with script and active-hierarchy metadata.
        if qkey in self.scenes:
            return [s for s in self.scenes[qkey] if include_norm is None or s["type"].lower() in include_norm]
        results: List[Dict[str, Any]] = []

        for bucket, mapping in self._data.items():
            if not isinstance(mapping, dict):
                continue
            arr = mapping.get(qkey)
            if not arr:
                continue
            if include_norm is None:
                return list(arr)
            filtered = []
            for s in arr:
                st = str(s.get("type", "")).lower()
                if st in include_norm:
                    filtered.append(s)
            if filtered:
                return filtered
            # else: fall-through to possibly find in another bucket
        return results

spawner_index = _SpawnerIndex()


def _monster_slots_for_row(row: Optional[Dict[str, Any]]) -> List[int]:
    """
    Returns 5 monster indices (integers) from the quest row, preserving zero slots.
    """
    if not row:
        return [0, 0, 0, 0, 0]
    return _monsters5_from_raw(row.get("monsters_raw"))


def _default_monster_index(slots: List[int], quest_level: int) -> int:
    """
    Choose the default monster index for all spawners:
    - Prefer slot1 if > 0,
    - else the first non-zero among slots,
    - else a generic pick by level (fallback to catalog), finally DEFAULT_MONSTER_INDEX.
    """
    for v in slots:
        if int(v) > 0:
            return int(v)
    # very defensive fallback
    try:
        return int(monsters.pick_for_level(int(quest_level or 1)))
    except Exception:
        return DEFAULT_MONSTER_INDEX


# StoryQuestMgr matches by UID. PrologueMgr suspends input while waiting
# for Drako's two *_For_Prologue skills and later Kerr_Boss_002_Attack_02.
# These bindings in index20000.txt match the two KeyMother scene objects.
_PROLOGUE_BOSSES = {
    "84552f42-04e5-47c9-b715-ab6eebb8df92": 179110,  # Drako
    "7b067634-378b-4cb2-b07b-ba7c79ba474b": 19680,   # Kerr
}


def _scene_monster(row, spawner, slots, position):
    """Use scene role and species names where the catalog has matching entries."""
    positive = [idx for idx in slots if idx and monsters.get(idx)]
    if not positive:
        return 0
    if row["index"] == 20000:
        return _PROLOGUE_BOSSES.get(spawner["guid"], positive[0])
    if "name" not in spawner:
        return slots[position] if position < len(slots) and slots[position] else positive[0]
    override = campaign_roles.binding(row["index"], row["level"], spawner, slots)
    if override is not None:
        return override
    name = spawner["name"]
    role = spawner["parent"]
    boss = (name.startswith("[Boss]") or role.startswith("KeyMother") or
            (row["quest_type"] == "Despair" and role.startswith("SealStone")))
    species = re.sub(r"(?i)^\[boss\]\s*|[ _]*(?:\(\d+\)|\d+)$", "", name).casefold()
    if row["quest_type"] == "Despair" and species == "dust":
        species = "bridgedust"
    matches = [i for i in positive if monsters.by_index[i]["name"].casefold() == species]
    candidates = matches or positive
    if boss:
        return candidates[-1]
    ordinary = [i for i in candidates if monsters.by_index[i]["resource"].startswith("Normal/")]
    pool = ordinary or candidates
    return pool[position % len(pool)]


def _build_spawn_monsters_from_spawner_index(row):
    if not row:
        return []
    actors = spawner_index.find_spawners_for_quest(row["index"], ("Monster",))
    slots = _monster_slots_for_row(row)
    result = []
    roles = world_rules.roster(row["index"], row["level"], actors, slots)
    variants = (campaign_roles.FIRST_CYCLE_VARIANTS.get(row["index"], {})
                if row["level"] == 1 and row["quest_type"] == "Normal" else {})
    for position, sp in enumerate(actors):
        chosen = roles[sp["guid"]] if roles is not None else _scene_monster(row, sp, slots, position)
        if not chosen:
            continue
        chosen = variants.get(chosen, chosen)
        # A quest's DropItems is a pool, never a per-kill entitlement.
        result.append(dict(uid=sp["guid"], spawner_type=SPAWNER_MONSTER, index=chosen, drop_items=[]))
    return result


def _scene_objects(row, points):
    stones = [s for s in points if s.get("script") == "SealStoneSpawner"]
    if not stones:
        return []
    index, level = row["index"], row["level"]
    if row["quest_type"] == "Despair":
        # Each of the five level groups includes five dedicated stone definitions.
        base = {4: 300040, 14: 300140, 24: 300240, 34: 300340, 44: 300443}.get(index - 270000)
        stone = base + (level - 1) * 10000 if base else 0
    elif level == 6 and index in world_rules.SEALS:
        stone = world_rules.campaign_id(index, 9)
    else:
        # The first eight groups match all 40 RecommendedLevel values.
        # The final group uses level-1 placeholders in the supplied data.
        base = {20012: 19800, 20016: 19805, 20023: 19810, 20028: 19815, 20033: 19820,
                20038: 19825, 20045: 19830, 20052: 19835, 20059: 19840}.get(index)
        stone = base + level - 1 if base else 0
    if (monsters.get(stone) or {}).get("group") != "SealStone":
        return []
    return [dict(uid=sp["guid"], spawner_type=5, index=stone) for sp in stones]


def _campaign_loot(row, monster_data, points):
    """Return chest spawns and the saved victory roll, if any."""
    candidates = list(dict.fromkeys(i for i in row["drop_items"] if _items_index.exists_in_items(i)))
    if not candidates:
        return [], None
    boxes = [dict(uid=sp["guid"], spawner_type=0, drop_items=[])
             for sp in points if sp["type"] == "Item"]
    nodes = boxes + monster_data
    if not nodes:
        return [], None
    from .quests_bosscrack_handler import _itemdata_entry
    if encounters.solo():
        if row["quest_type"] != "Normal":
            return boxes, None
        for box in boxes:
            box["drop_items"].append(_itemdata_entry(scavenging.ore(row["level"])))
        # Seal guardians can respawn indefinitely and can be bypassed.
        # Only breaking the seals wins. Leave every guard's pickup list empty.
        if row["index"] in world_rules.SEALS:
            return boxes, scavenging.campaign_prize(row["level"], candidates, _items_index)
        scavenging.campaign_materials(monster_data, points, row, _items_index, _itemdata_entry)
        # The first actor on 5-11 (Aker) must survive.
        leaders = [sp for sp in points if sp["type"] == "Monster"
                   and sp.get("name", "").startswith("[Boss]")]
        boss_ids = {sp["guid"] for sp in leaders if sp.get("parent", "").startswith("KeyMother")}
        if not boss_ids:
            boss_ids = {sp["guid"] for sp in leaders}
        bosses = [actor for actor in monster_data if actor["uid"] in boss_ids]
        if bosses:
            drop = scavenging.campaign_prize(row["level"], candidates, _items_index)
            if drop is not None:
                for item in (drop if isinstance(drop, list) else [drop]):
                    random.choice(bosses)["drop_items"].append(_itemdata_entry(item))
            return boxes, drop
    else:
        # Archived session replays keep their original distribution.
        random.shuffle(candidates)
        count = len(candidates)
        for i in range(((len(nodes) + count - 1) // count) * count):
            nodes[i % len(nodes)]["drop_items"].append(_itemdata_entry(candidates[i % count]))
    return boxes, None


# --------------------------------------------------------------------------------------
# DB helpers for success/fail
# --------------------------------------------------------------------------------------
def _add_character_exp(udid: str, exp_gain: int) -> int:
    with db.lock:
        p = db.get_player(udid)
        p["character_exp"] = int(p.get("character_exp", 0)) + max(0, int(exp_gain))
        db._save()
        return int(p["character_exp"])

def _normalize_best_rank(best_rank_raw) -> Dict[str, Dict[str, int]]:
    """
    Normalize best_rank into: { "<index>": { "<level>": <rank:int>, ... }, ... }
    Supports legacy entries like {"20000:1": 1}.
    """
    out: Dict[str, Dict[str, int]] = {}
    if not isinstance(best_rank_raw, dict):
        return out
    for k, v in best_rank_raw.items():
        # New shape: "20001": {"1": 2}
        if isinstance(v, dict):
            try:
                idx_s = str(int(k))
            except Exception:
                continue
            out[idx_s] = {str(int(lv)): int(rv) for lv, rv in v.items() if str(lv).strip() != ""}
            continue
        # Legacy shape: "20000:1": 1
        if isinstance(v, (int, float, str)) and ":" in str(k):
            try:
                idx_s, lv_s = str(k).split(":", 1)
                idx_s = str(int(idx_s))
                lv_s  = str(int(lv_s))
                out.setdefault(idx_s, {})[lv_s] = int(v)
            except Exception:
                pass
    return out


def _collect_cleared_map(qobj) -> Dict[str, bool]:
    """
    Collapse your various cleared shapes into a single {"index:level": True} map.
    """
    if not isinstance(qobj, dict):
        return {}
    cleared_map = qobj.get("cleared_map")
    if isinstance(cleared_map, dict) and cleared_map:
        # Normalize keys to "index:level"
        return {str(k): bool(v) for k, v in cleared_map.items()}
    # Legacy: "cleared": [ { "20000:1": 1, ... } ]
    cleared_list = qobj.get("cleared")
    out: Dict[str, bool] = {}
    if isinstance(cleared_list, list):
        for entry in cleared_list:
            if isinstance(entry, dict):
                for k, v in entry.items():
                    ks = str(k).strip()
                    if ks:
                        out[ks] = bool(v)
    return out

# --------------------------------------------------------------------------------------
# Quest handlers
# --------------------------------------------------------------------------------------
def _quest_row(index: int, level: int) -> Optional[Dict[str, Any]]:
    return quests.get_exact(int(index), int(level))


def handle_get_my_quest_list(udid: str) -> Dict[str, Any]:
    """Return cleared stages only. Android caches the highest returned level as completed."""
    state = db.get_player(udid).get("quests") or {}
    cleared = _collect_cleared_map(state)
    best = _normalize_best_rank(state.get("best_rank", {}))
    groups = {}
    window = vanilla_world.installed(worldboss)
    alternate = vanilla_world.alternate(worldboss)
    for (index, level), row in quests.by_key.items():
        if not _is_main_quest(row["quest_type"]) or not cleared.get(f"{index}:{level}"):
            continue
        # A legacy save can lack a rank for a completed stage. The client uses
        # 5 for a zero-star clear and 0 for an unplayed stage.
        rank = best.get(str(index), {}).get(str(level)) or 5
        if window and level == (5 if alternate else 6):
            continue
        visible = 5 if alternate and level == 6 else level
        groups.setdefault(index, []).append({
            "quest_level": visible, "clear_Rank": rank, "clear_rank": rank,
        })
    quest_list = [
        {"quest_index": index, "clear_rank_info": sorted(levels, key=lambda item: item["quest_level"])}
        for index, levels in sorted(groups.items())
    ]
    return dict(_ok_base(), quest_info=quest_list, quest_list=quest_list)


def handle_create_quest(udid: str, quest_index: int, quest_level: int = 1, quest_type: Any = None) -> Dict[str, Any]:
    """Start a playable campaign stage after checking its saved prerequisite."""
    visible = quest_level
    if 20001 <= quest_index <= 20063 and vanilla_world.installed(worldboss):
        if visible > 5:
            return {"error_code": 401}
        if visible == 5 and vanilla_world.alternate(worldboss):
            quest_level = 6
    row = _quest_row(quest_index, quest_level)
    if row is None or not _is_main_quest(row["quest_type"]):
        return {"error_code": 401}

    with db.lock:
        player = db.get_player(udid)
        q = player["quests"]
        prev, level = row["prev_index"], row["prev_level"]
        if prev:
            # Like Util.IsClearedQuest, accept a higher completed difficulty too.
            cleared = _collect_cleared_map(q)
            if not any(cleared.get(f"{prev}:{lv}") for lv in range(level, 7)):
                return {"error_code": 403}
        elif player["character_level"] < row["play_level"]:
            return {"error_code": 403}
        key = f"{quest_index}:{quest_level}"
        attempts = q.setdefault("try_count", {})
        active = q.get("active") or {}
        actual = active.get("campaign_level", active.get("quest_level"))
        if (active.get("quest_index"), actual) == (quest_index, quest_level) and active.get("start"):
            # The fresh Android scene has a new recorder and potion menu.
            # A retransmitted start in that scene must retain its revive count.
            battle = player.get("battle", {})
            if encounters.solo() and battle.get("mode") == "campaign" and battle.pop("android_resume", False):
                # Pricing restarts per scene. S+ eligibility lasts for the
                # whole attempt, including any number of later reconnects.
                if active.pop("revives_used", 0):
                    battle["revived_before_resume"] = True
                active.pop("revive_potions", None)
            if quest_index == 20000:
                # Repair old cached starts without resetting the attempt.
                for actor in active["start"]["monster_data"]:
                    if actor["uid"] in _PROLOGUE_BOSSES:
                        actor["index"] = _PROLOGUE_BOSSES[actor["uid"]]
            elif (quest_index,quest_level)==(20050,6) and any(
                    a["index"]==182594 for a in active["start"]["monster_data"]):
                # Never mix the new Aker with an existing Lyrius rescue in progress.
                pass
            elif campaign_roles.affected(quest_index, quest_level):
                # A resumed scene can still hold the old boss IDs. Only update
                # changed bindings in place. Do not regenerate pickups or rolls.
                slots = _monster_slots_for_row(row)
                points = spawner_index.find_spawners_for_quest(quest_index, ("Monster",))
                fixes = {sp["guid"]: campaign_roles.binding(quest_index, quest_level, sp, slots)
                         for sp in points if "name" in sp}
                changed = False
                for actor in active["start"]["monster_data"]:
                    index = fixes.get(actor["uid"])
                    if index is not None and actor["index"] != index:
                        actor["index"] = index
                        changed = True
                if changed:
                    db._save()
            elif quest_index == 20063:
                # Only repair role bindings on older, cached finale starts.
                # Preserve the original pickups, room, and clear eligibility.
                points = spawner_index.find_spawners_for_quest(quest_index, ("Monster",))
                roles = world_rules.roster(quest_index, quest_level, points, [])
                for actor in active["start"]["monster_data"]:
                    if actor["uid"] in roles:
                        actor["index"] = roles[actor["uid"]]
            return active["start"]
        points = spawner_index.find_spawners_for_quest(quest_index, None)
        monster_data = _build_spawn_monsters_from_spawner_index(row)
        if not monster_data:
            return {"error_code": 9995}
        boxes, boss_drop = _campaign_loot(row, monster_data, points)
        allies = encounters.allies(udid, points)
        atone = 0
        if row["quest_type"] == "Normal":
            # A failed attempt, or a clear at another difficulty, is not a replay.
            if encounters.solo() and _collect_cleared_map(q).get(key):
                atone = encounters.atone_points(player)
            allies += encounters.corrupts(udid, points, row["recommend_level"], atone=bool(atone))
        from .otherquests_handler import get_character_buffs
        out = dict(_ok_base(), monster_data=monster_data, item_data=boxes, comrade_data=allies,
                   object_data=_scene_objects(row, points), is_first_try=not attempts.get(key),
                   character_buff=get_character_buffs(udid), subquest_index=[s for s in row["subquests"] if s],
                   event_flow_index=_as_int(row["event_flow"]))
        # CampMgr follows NextFlowIndex locally. Entering battle is our
        # acknowledgement of the preceding camp sequence, including a
        # skipped guide. A failed battle must not reopen its old overlay.
        encounters.begin(player, "campaign", row)
        player["tutorial"]["index"] = 0
        attempts[key] = int(attempts.get(key, 0)) + 1
        # The dispatcher validates the wire slot. The canonical cycle remains
        # separate so it cannot share attempts, ranks, loot or clears.
        q["active"] = dict(quest_index=quest_index, quest_level=visible, start_ts=_now(),
                           attempt=attempts[key], start=out, loot=encounters.loot_budget(monster_data, boxes))
        if boss_drop is not None:
            # Also covers finite bosses when QuestRecorder misses the last
            # pickup. Never add a victory-only item to the pickup budget.
            q["active"]["boss_drop"] = boss_drop
        if visible != quest_level:
            q["active"]["campaign_level"] = quest_level
        if atone:
            q["active"]["atone_points"] = atone
        db._save()
        return out


def _replay_material(idx):
    # Forge shards are WeaponUpgrade and ArmorUpgrade. Only the Rift Shard
    # and actual Amber tiers qualify among the many other Material items.
    return idx == 96200 or 97200 <= idx <= 97203 or util_item_type_num_for_index(idx) in (301, 302)


def handle_success_quest(udid: str,
                         quest_index: int,
                         clear_star: int = 0,
                         quest_level: int = 1,
                         extra: Optional[Dict[str, Any]] = None, *,
                         echo_replay: bool = False) -> Dict[str, Any]:
    # --- Resolve context, falling back to active quest if index omitted ---
    qi = int(quest_index or 0)
    ql = int(quest_level or 1)
    if qi <= 0:
        with db.lock:
            p = db.get_player(udid)
            act = (p.get("quests") or {}).get("active") or {}
            qi = int(act.get("quest_index") or 0)
            ql = int(act.get("quest_level") or ql or 1)
    player = db.get_player(udid)
    active = player["quests"].get("active") or {}
    if (active.get("quest_index"), active.get("quest_level")) != (qi, ql):
        return {"error_code": 9997}
    visible = ql
    ql = int(active.get("campaign_level", visible))
    quest_index, quest_level = qi, ql
    row = quests.get_exact(quest_index, quest_level)
    if not row:
        return {"error_code": 9997}
    # Match QuestGuide's preview before applying the client's separate
    # objective bonuses or increasing the player's level for this clear.
    reward_exp, reward_gold = encounters.level_rewards(player, row)
    reward_bone = 0

    ex = extra or {}
    # Native campaign reports have at most five objective flags. Challenge
    # results have their own dispatcher. Reject stale multi-stage requests.
    if isinstance(ex.get("quest"), list) and len(ex["quest"]) > 5:
        return {"error_code": 403}
    if not encounters.valid_summons(active, ex):
        return {"error_code": 1010}
    items_drop_in = ex.get("items_drop") or []
    if not encounters.valid_pickups(active.get("loot", {}), items_drop_in):
        return {"error_code": 306}
    boss_drop = active.get("boss_drop")
    # Legacy in-flight campaigns store a scalar. A new NG+5 pair contains
    # two distinct IDs and is paid once even on a seal clear with no pickups.
    boss_drops = boss_drop if isinstance(boss_drop,list) else ([boss_drop] if boss_drop else [])
    for won in boss_drops:
        if not any(int(item["item_index"]) == won for item in items_drop_in):
            items_drop_in = [*items_drop_in, dict(item_index=won, item_count=1)]
    if encounters.solo():
        # 80407 omits the temporary preset. Respect lower reported points
        # and cap new replay rolls at the equipment stored on entry.
        reported = ex.get("add_reward_bone")
        if "atone_points" in active and type(reported) is int and 0 <= reported <= 100:
            ex = dict(ex, add_reward_bone=min(reported, active["atone_points"]))
        bonuses = reward_skills.bonuses(ex, reward_exp, reward_gold, active=active)
    else:
        # Historical captures treat the three values as flat amounts.
        bonuses = reward_skills.Bonuses(_as_int(ex.get("add_reward_exp"), 0),
                                        _as_int(ex.get("add_reward_gold"), 0),
                                        _as_int(ex.get("add_reward_bone"), 0))
    if bonuses is None or min(bonuses) < 0:
        return {"error_code": 9999}
    get_exp = bonuses.exp + subquest_exp(row, ex, reward_exp)
    reward_exp, get_exp, reward_gold, get_gold = reward_skills.payout(
        row, reward_exp, get_exp, reward_gold, bonuses.gold, encounters.solo())
    get_bone = bonuses.bone
    ach_updates_in = ex.get("achieve_update_datas") or []
    revived = active.get("revives_used") or player.get("battle", {}).get("revived_before_resume")
    clear_rank = quest_rank(row, ex, revived, clear_star)

    # --- First clear detection ---
    with db.lock:
        p = db.get_player(udid)
        q = p.get("quests") or {}
        key = f"{int(quest_index)}:{int(quest_level)}"
        first_clear_before = not bool((q.get("cleared_map") or {}).get(key))

    event_flow_idx = _as_int(row.get("event_flow"), 0) if (first_clear_before and row) else 0

    # --- Build UI lists (ItemData) ---
    def _itemdatas(idx: int, cnt: int = 1) -> List[Dict[str, Any]]:
        datas: List[Dict[str, Any]] = []
        pairs, _ = _expand_reward_entries(idx, cnt)
        if not pairs:
            resolved = _resolve_reward_item_index(idx)
            if resolved > 0:
                pairs = [(resolved, cnt)]
            else:
                pairs = []
        aggregated: OrderedDict[int, int] = OrderedDict()
        for item_idx, amount in pairs:
            if int(item_idx) <= 0 or int(amount) <= 0:
                continue
            if item_idx in aggregated:
                aggregated[item_idx] += int(amount)
            else:
                aggregated[item_idx] = int(amount)
        for item_idx, amount in aggregated.items():
            datas.append({
                "inven_sn": 0,
                "item_index": int(item_idx),
                "item_type": util_item_type_num_for_index(int(item_idx)),
                "item_count": int(amount),
            })
        return datas

    get_first_clear_item: List[Dict[str, Any]] = []
    get_quest_Items: List[Dict[str, Any]] = []
    if first_clear_before and row:
        fcr = int(row.get("first_clear_reward", 0))
        if fcr > 0:
            get_first_clear_item.extend(_itemdatas(fcr, 1))
        if (qi, ql) == (20063, 6):
            # Each icon represents a pair of distinct, individually equipped items.
            previews = {163075: world_rules.RIFT_WEAPONS, 163175: world_rules.RIFT_ARMOR}
            actual = []
            for item in get_first_clear_item:
                pool = previews.get(item["item_index"])
                if pool:
                    for code in random.sample(pool, item["item_count"]):
                        actual.append(dict(item,item_index=code,item_type=util_item_type_num_for_index(code),item_count=1))
                else:
                    actual.append(item)
            get_first_clear_item = actual
    if row:
        ridx = _as_int(row.get("reward_item_index"), 0)
        rcnt = _as_int(row.get("reward_item_count"), 0)
        if ridx > 0 and rcnt > 0:
            get_quest_Items.extend(_itemdatas(ridx, rcnt))
    # The first Expansion guide after 6-1 promises a complimentary key.
    # QuestSuccess adds total_remain_items to inventory before the guide opens.
    if encounters.solo() and event_flow_idx == 187405:
        get_quest_Items.extend(_itemdatas(97400))
    get_items_drop: List[Dict[str, Any]] = []
    for rec in (items_drop_in or []):
        idx = _as_int(rec.get("item_index"), 0)
        cnt = _as_int(rec.get("item_count"), 0)
        if idx > 0 and cnt > 0:
            # QuestRecorder groups equal IDs. The results UI hides
            # quantities on weapons, so display each earned copy separately.
            for item in _itemdatas(idx, cnt):
                if (0 <= item["item_type"] <= 6 and item["item_count"] == 2
                        and item["item_index"] in boss_drops and active.get("loot", {}).get(str(item["item_index"])) == 2):
                    get_items_drop.extend([dict(item, item_count=1), dict(item, item_count=1)])
                else:
                    get_items_drop.append(item)

    # Discovery samples distinct offered IDs, including victory-only rolls.
    # Keep this separate from the client's validated pickup allowance.
    offered = dict(active.get("loot") or {})
    for won in boss_drops:
        offered.setdefault(str(won), 1)
    if echo_replay:
        # Only the internal Replay service can opt in. Apply this after boss
        # recovery and guaranteed rewards, before touching the inventory.
        if first_clear_before or get_first_clear_item:
            return {"error_code": 9997}
        get_items_drop = [x for x in get_items_drop if _replay_material(x["item_index"])]
        get_quest_Items = [x for x in get_quest_Items if _replay_material(x["item_index"])]
        offered = {i:n for i,n in offered.items() if _replay_material(int(i))}
        get_bone = 0
    get_quest_Items.extend(discovery.rewards(bonuses.discovery_bp, offered))
    # Reuse the exact validated roll supplied to the results screen.
    total_remain_items = encounters.grant(udid, get_items_drop + get_first_clear_item + get_quest_Items)

    # --- Apply currencies/exp ---
    cur = db.adjust_currency(udid, gold=int(reward_gold + get_gold), bone=int(get_bone))
    remain_gold = int(cur.get("gold", 0))
    remain_bone = int(cur.get("bone", 0))
    remain_exp  = _add_character_exp(udid, int(reward_exp + get_exp))

    # --- Save progress/rank under the REAL quest keys ---
    with db.lock:
        p = db.get_player(udid)
        q = p.get("quests")
        if not isinstance(q, dict):
            q = {"active": None, "cleared_map": {}, "best_rank": {}, "try_count": {}, "clear_count": {}, "fail_count": {}}
            p["quests"] = q
        key = f"{int(quest_index)}:{int(quest_level)}"
        q.setdefault("cleared_map", {})[key] = True
        lvl_map = q.setdefault("best_rank", {}).setdefault(str(int(quest_index)), {})
        prev = _as_int(lvl_map.get(str(int(quest_level)), 0), 0)
        if prev == 0 or int(clear_rank) < int(prev):
            lvl_map[str(int(quest_level))] = int(clear_rank)
        q.setdefault("clear_count", {})
        q["clear_count"][key] = int(q["clear_count"].get(key, 0)) + 1
        encounters.end(p)
        q["active"] = None
        # A nonzero index disables both retry and next on QuestSuccess.
        # Only first clears that actually launch an event should set it.
        p["tutorial"]["index"] = event_flow_idx
        db._save()

    # --- Echo achievements as MyAchievementData[] ---
    def _to_my_ach(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            idx = _as_int(rec.get("index"), 0)
            grd = _as_int(rec.get("grade"), 0)
            cnt = _as_int(rec.get("count"), 0)
            return {"index": idx, "grade": grd, "current_complete_count": cnt, "state": 0, "completed": bool(cnt > 0)}
        except Exception:
            return None
    ach_list = [x for x in (_to_my_ach(r) for r in ach_updates_in) if x is not None]

    # --- Modern Res_SuccessQuest (80404) ---
    out = _ok_base()
    out.update({
        "quest_index": int(quest_index),
        "quest_level": visible,
        "clear_rank": int(clear_rank),

        "get_exp": int(get_exp),
        "reward_exp": int(reward_exp),
        "remain_exp": int(remain_exp),

        "get_gold": int(get_gold),
        "reward_gold": int(reward_gold),
        "remain_gold": int(remain_gold),

        "get_bone": int(get_bone),
        "reward_bone": int(reward_bone),
        "remain_bone": int(remain_bone),

        "get_first_clear_item": get_first_clear_item,
        "get_items_drop": get_items_drop,
        "get_quest_Items": get_quest_Items,
        "total_remain_items": total_remain_items,

        "achieve_update_datas": ach_list,
        "is_new_clear": bool(first_clear_before),
        "tutorial_index": event_flow_idx,
        "shop_index": 0,
    })
    return out





def handle_fail_quest(udid: str, quest_index: int, quest_level: int = 1) -> Dict[str, Any]:
    qi = int(quest_index or 0)
    ql = int(quest_level or 1)
    if qi <= 0:
        with db.lock:
            p = db.get_player(udid)
            act = (p.get("quests") or {}).get("active") or {}
            qi = int(act.get("quest_index") or 0)
            ql = int(act.get("quest_level") or ql or 1)
    quest_index, quest_level = qi, ql

    with db.lock:
        p = db.get_player(udid)
        q = p.get("quests")
        if not isinstance(q, dict):
            q = {"active": None, "cleared_map": {}, "best_rank": {}, "try_count": {}, "clear_count": {}, "fail_count": {}}
            p["quests"] = q
        key = f"{int(quest_index)}:{int(quest_level)}"
        active = q.get("active") or {}
        if active.get("campaign_level"):
            key = f"{int(quest_index)}:{active['campaign_level']}"
        q.setdefault("fail_count", {})
        q["fail_count"][key] = int(q["fail_count"].get(key, 0)) + 1
        encounters.end(p)
        q["active"] = None
        db._save()
    out = _ok_base()
    out.update({"quest_index": int(quest_index), "quest_level": int(quest_level), "dead_count": 0, "try_again_sec": 0, "achieve_update_datas": []})
    return out




# --------------------------------------------------------------------------------------
# Compatibility exports for WorldBoss / Crack (so world_handler and others keep working)
# --------------------------------------------------------------------------------------
from .quests_bosscrack_handler import (
    worldboss, _ensure_worldboss_state,
    handle_get_worldboss, handle_worldboss_level_down,
    handle_create_worldboss, handle_fail_worldboss, handle_success_worldboss,
    cracks, _ensure_crack_state,
    handle_crack_share_del, handle_crack_list, handle_crack_open,
    handle_crack_join, handle_create_crack, handle_fail_crack, handle_success_crack,
)
