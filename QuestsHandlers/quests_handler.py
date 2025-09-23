# quests_handler.py — Quest create/success/fail using DB_Data CSVs
# Spawn logic updated to use DB_Data/QuestIndex_Spawners.json:
#   - Collect GUIDs for the quest index (searching across levelXX_export buckets).
#   - Parse 'Monsters' (5 slots) from SystemData_Quest.csv.
#   - Use slot1 as default for ALL spawners; override spawner #2..#5 with slot2..slot5 if > 0.
#
# Removed:
#   - Special-case override for quest 20000.
#   - Duplicate code in handle_get_my_quest_list.
#
# Notes:
#   - 'uid' in monster_data now carries the GUID from QuestIndex_Spawners.json.
#   - If the spawner index has no entry for a quest, we return an empty monster_data list.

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

_items_index = ItemIndexSet()


def _resolve_reward_item_index(idx: int) -> int:
    """Map quest reward indices (table IDs) to actual item indices if possible."""
    item_idx = int(idx or 0)
    if item_idx <= 0:
        return 0
    if _items_index.exists(item_idx):
        return item_idx

    # Many quest rewards are stored as table ids offset from the real item index.
    # Try common negative offsets (70k for necklaces, 50k for resistance sets, etc.).
    offsets = (
        -70000,
        -50000,
        -100000,
        -60000,
        -40000,
        -30000,
        -20000,
        -120000,
        -80000,
    )
    candidates: list[int] = []
    for off in offsets:
        cand = item_idx + off
        if cand > 0 and _items_index.exists(cand):
            candidates.append(cand)
    if not candidates:
        return item_idx

    def _candidate_priority(cand: int) -> tuple[int, int, int, int, int]:
        info = _items_index.info(cand) or {}
        category = (info.get("category") or "").strip().lower()
        subgroup = (info.get("subgroup") or "").strip().lower()
        type_name = (info.get("type") or "").strip().lower()

        is_item = _items_index.exists_in_items(cand)
        is_quest_item = subgroup == "quest"
        category_rank = 0 if category in _EQUIP_CATEGORY_NAMES else (1 if category else 2)
        type_rank = 0 if type_name in _EQUIP_TYPE_NAMES else 1

        return (
            0 if is_item else 1,
            0 if is_quest_item else 1,
            category_rank,
            type_rank,
            abs(cand - item_idx),
        )

    best = min(candidates, key=_candidate_priority)
    return best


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
                        "add_friend": _as_int(row.get("AddFriend"), 0),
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
    Build per-monster drop preview. Includes correct 'item_type'.
    """
    items: List[Dict[str, Any]] = []
    if not row: return items
    kept = [di for di in (row.get("drop_items") or []) if _items_index.exists(di)]
    if not kept:
        return items

    picks = list(kept)
    random.shuffle(picks)

    for di in picks[:3]:
        items.append({
            "inven_sn": 0,
            "item_index": int(di),
            "item_type": itemtype_resolver.item_type_num_for_index(di),
            "item_count": 1
        })
    return items

def _build_item_preview(row: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Compose 'item_data' for Res_CreateQuest in the order:
      FirstClearReward → RewardItemTable → EventRewardItemTable → DropItems (validated).
    Includes correct 'item_type' for every item.
    """
    out: List[Dict[str, Any]] = []
    if not row:
        return out

    counts: OrderedDict[int, int] = OrderedDict()
    qtype = (row.get("quest_type") or "").strip().lower()
    include_event_reward = qtype not in ("worldboss",)

    def add(idx: int, cnt: int = 1):
        raw_idx = int(idx)
        cnt = max(1, int(cnt))
        if raw_idx <= 0 or cnt <= 0:
            return
        items, _ = _expand_reward_entries(raw_idx, cnt)
        if not items:
            resolved = _resolve_reward_item_index(raw_idx)
            if resolved <= 0:
                return
            items = [(resolved, cnt)]
        for item_idx, amount in items:
            if int(item_idx) <= 0 or int(amount) <= 0:
                continue
            if item_idx in counts:
                counts[item_idx] += int(amount)
            else:
                counts[item_idx] = int(amount)

    # First clear reward
    fcr = int(row.get("first_clear_reward", 0))
    if fcr > 0: add(fcr, 1)

    # Normal reward
    ridx = int(row.get("reward_item_index", 0))
    rcnt = int(row.get("reward_item_count", 0))
    if ridx > 0 and rcnt > 0: add(ridx, rcnt)

    # Event reward
    if include_event_reward:
        eridx = int(row.get("event_reward_item_index", 0))
        ercnt = int(row.get("event_reward_item_count", 0))
        if eridx > 0 and ercnt > 0:
            add(eridx, ercnt)

    # Drop items preview
    for di in (row.get("drop_items") or []):
        add(int(di), 1)

    for item_idx, total in counts.items():
        out.append({
            "inven_sn": 0,
            "item_index": int(item_idx),
            "item_type": itemtype_resolver.item_type_num_for_index(int(item_idx)),
            "item_count": int(total),
        })

    return out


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
        qkey = str(int(quest_index))
        include_norm = tuple(t.lower() for t in include_types) if include_types is not None else None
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


def _build_spawn_monsters_from_spawner_index(row: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Build monster_data using GUIDs from QuestIndex_Spawners.json and the 'Monsters' 5-tuple.
    Mapping rule:
      - slot1 applies to all spawners by default,
      - spawner #2..#5 override with slot2..slot5 if those slots > 0.
    Returns [] if the quest has no entry in the spawner index.
    """
    if not row:
        return []

    quest_index = int(row.get("index", 0))
    quest_level = int(row.get("level", 1))

    spawners = spawner_index.find_spawners_for_quest(quest_index, include_types=("Monster",))
    if not spawners:
        _log_spawn(f"[WARN] No spawners found for quest {quest_index}.")
        return []

    slots = _monster_slots_for_row(row)   # [m1, m2, m3, m4, m5]
    default_idx = _default_monster_index(slots, quest_level)
    drops = _drop_items_for_row(row)

    result: List[Dict[str, Any]] = []
    for i, sp in enumerate(spawners, start=1):
        chosen = int(default_idx)
        if 1 <= i <= 5 and int(slots[i - 1]) > 0:
            chosen = int(slots[i - 1])

        guid = str(sp.get("guid", "")).strip()
        result.append({
            "uid": guid,                         # GUID goes into 'uid'
            "spawner_type": SPAWNER_MONSTER,     # 1
            "index": chosen,                     # Monster index to spawn here
            "drop_items": list(drops),
        })
        _log_spawn(f"Quest {quest_index}/{quest_level} :: spawner #{i} guid={guid or '<no-guid>'} -> monster {chosen}")

    return result


# --------------------------------------------------------------------------------------
# DB helpers for success/fail
# --------------------------------------------------------------------------------------
def _add_character_exp(udid: str, exp_gain: int) -> int:
    with db.lock:
        p = db.get_player(udid)
        p["character_exp"] = int(p.get("character_exp", 0)) + max(0, int(exp_gain))
        db._save()
        return int(p["character_exp"])

def _grant_items_for_row(udid: str, row: Optional[Dict[str, Any]], is_first_clear: bool) -> List[Dict[str, Any]]:
    """
    Grant reward items on SuccessQuest. Returns a list of InventoryData dicts (with item_type resolved by DB layer).
    """
    out_items: List[Dict[str, Any]] = []
    if not row:
        return out_items

    qtype = (row.get("quest_type") or "").strip().lower()
    include_event_reward = qtype not in ("worldboss",)

    counts: OrderedDict[int, int] = OrderedDict()

    def merge_items(pairs: List[Tuple[int, int]]):
        for item_idx, amount in pairs:
            if int(item_idx) <= 0 or int(amount) <= 0:
                continue
            if item_idx in counts:
                counts[item_idx] += int(amount)
            else:
                counts[item_idx] = int(amount)

    def give(idx: int, cnt: int = 1):
        if idx <= 0 or cnt <= 0:
            return
        items_list, _ = _expand_reward_entries(idx, cnt)
        if not items_list:
            resolved = _resolve_reward_item_index(idx)
            if resolved <= 0:
                return
            items_list = [(resolved, cnt)]
        merge_items(items_list)

    if is_first_clear:
        fcr = int(row.get("first_clear_reward", 0))
        if fcr > 0: give(fcr, 1)

    ridx = int(row.get("reward_item_index", 0))
    rcnt = int(row.get("reward_item_count", 0))
    if ridx > 0 and rcnt > 0: give(ridx, rcnt)

    if include_event_reward:
        eridx = int(row.get("event_reward_item_index", 0))
        ercnt = int(row.get("event_reward_item_count", 0))
        if eridx > 0 and ercnt > 0:
            give(eridx, ercnt)

    for item_idx, total in counts.items():
        slot = db.add_item(udid, int(item_idx), int(total), equipped=False)
        out_items.append(build_inventorydata(slot))

    return out_items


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
    """
    Builds the player's main quest list grouped by quest_index with per-level rank info.
    Removed the special gating that required Prologue 20000:1 for NORMAL/STORYQUEST.
    """
    p = db.get_player(udid)
    q = p.get("quests") or {}

    # Normalize progress
    cleared_map = _collect_cleared_map(q)                 # {"index:level": True}
    best_rank   = _normalize_best_rank(q.get("best_rank") or {})  # {"index": {"level": rank}}

    def _cleared(idx: int, lv: int) -> bool:
        return bool(cleared_map.get(f"{int(idx)}:{int(lv)}", False))

    per_index: Dict[int, List[Dict[str, int]]] = {}
    index_act: Dict[int, int] = {}

    # Build grouped shape by index (MAIN quests only)
    for (idx, lv), row in quests.by_key.items():
        qtype = (row.get("quest_type") or "").strip().upper()
        if not _is_main_quest(qtype):
            continue

        # Normal gating on prerequisites
        prev_idx = _as_int(row.get("prev_index"), 0)
        prev_lv  = _as_int(row.get("prev_level"), 0)
        if prev_idx and prev_lv and not _cleared(prev_idx, prev_lv):
            continue

        idx_i = int(idx)
        lv_i  = int(lv)

        # Choose act key for sorting
        act_i = _as_int(row.get("act"), 0)
        index_act[idx_i] = min(index_act.get(idx_i, act_i or 9999), act_i or 9999)

        # Rank direct from best_rank
        br_for_idx = best_rank.get(str(idx_i), {})
        rank_val   = _as_int(br_for_idx.get(str(lv_i), 0), 0)

        per_index.setdefault(idx_i, []).append({
            "quest_level": lv_i,
            "clear_rank": rank_val,   # other client builds
        })

    # Sort: by (Act, QuestIndex), then levels ascending
    quest_list: List[Dict[str, Any]] = []
    for idx_i in sorted(per_index.keys(), key=lambda k: (index_act.get(k, 0), k)):
        levels_sorted = sorted(per_index[idx_i], key=lambda e: e["quest_level"])
        level_entries: List[Dict[str, Any]] = []
        for entry in levels_sorted:
            lvl = int(entry.get("quest_level", 0))
            rk = int(entry.get("clear_rank", 0))
            level_entries.append({
                "quest_level": lvl,
                # Client field is 'clear_Rank' (capital R); keep lowercase alias for compat.
                "clear_Rank": rk,
                "clear_rank": rk,
            })

        quest_list.append({
            "quest_index": idx_i,
            "clear_rank_info": level_entries,
        })

    out = _ok_base()
    # Modern clients expect 'quest_info'; keep legacy 'quest_list' for compatibility.
    out["quest_info"] = quest_list
    out["quest_list"] = quest_list
    return out


def handle_create_quest(udid: str, quest_index: int, quest_level: int = 1, quest_type: Any = None) -> Dict[str, Any]:
    """
    Req_CreateQuest (80407) → Res_CreateQuest (80408)
    Spawn plan: spawner GUIDs from QuestIndex_Spawners.json mapped against 5 'Monsters' slots.
    """
    # Load the exact quest row up front
    row = _quest_row(int(quest_index), int(quest_level))

    # Optional quest_type soft-check (kept from original)
    if row is not None and quest_type is not None:
        _ = _questtype_num_from_text(str(quest_type))  # soft/ignored

    # Try-count + active quest bookkeeping
    with db.lock:
        p = db.get_player(udid)
        q = p.get("quests")
        if not isinstance(q, dict):
            q = {"active": None, "cleared_map": {}, "best_rank": {}, "try_count": {}, "clear_count": {}, "fail_count": {}}
            p["quests"] = q
        key = f"{int(quest_index)}:{int(quest_level)}"
        first_try = int(q["try_count"].get(key, 0)) == 0
        q["active"] = {"quest_index": int(quest_index), "quest_level": int(quest_level), "start_ts": _now()}
        q["try_count"][key] = int(q["try_count"].get(key, 0)) + 1
        db._save()

    # ======== NEW SPAWN PATH (JSON spawner index) ========
    monster_data = _build_spawn_monsters_from_spawner_index(row)
    item_preview = _build_item_preview(row)

    subquests = []
    if row:
        subquests = [int(sq) for sq in (row.get("subquests") or []) if int(sq or 0) > 0]
    out = _ok_base()
    out.update({
        "monster_data": monster_data,   # [] if no spawner mapping for this quest
        "item_data": item_preview,
        "comrade_data": [],
        "object_data": [],
        "is_first_try": bool(first_try),
        "character_buff": [],
        "subquest_index": subquests,
        "event_flow_index": _as_int(row.get("event_flow"), 0) if row else 0,
    })
    return out

def handle_success_quest(udid: str,
                         quest_index: int,
                         clear_star: int = 0,
                         quest_level: int = 1,
                         extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    # --- Resolve context, falling back to active quest if index omitted ---
    qi = int(quest_index or 0)
    ql = int(quest_level or 1)
    if qi <= 0:
        with db.lock:
            p = db.get_player(udid)
            act = (p.get("quests") or {}).get("active") or {}
            qi = int(act.get("quest_index") or 0)
            ql = int(act.get("quest_level") or ql or 1)
    quest_index = qi
    quest_level = ql

    row = quests.get_exact(int(quest_index), int(quest_level))

    # --- Static rewards from table (prefers Event* if present) ---
    reward_gold = int(row["event_gold"]) if (row and row.get("event_gold", 0) > 0) else int(row["gold"]) if row else 0
    reward_exp  = int(row["event_exp"])  if (row and row.get("event_exp", 0)  > 0) else int(row["exp"])  if row else 0
    reward_bone = 0

    # --- Client-provided deltas (optional) ---
    ex = extra or {}
    get_exp  = _as_int(ex.get("add_reward_exp"),  0)
    get_gold = _as_int(ex.get("add_reward_gold"), 0)
    get_bone = _as_int(ex.get("add_reward_bone"), 0)
    items_drop_in = ex.get("items_drop") or []
    ach_updates_in = ex.get("achieve_update_datas") or []
    quest_flags = ex.get("quest") or []

    # --- Rank mapping (stars -> rank enum) ---
    try: stars = sum(1 for v in quest_flags if bool(v))
    except Exception: stars = 0
    if stars <= 0: stars = int(clear_star or 0)
    if stars >= 3:   clear_rank = 2
    elif stars == 2: clear_rank = 3
    elif stars == 1: clear_rank = 4
    else:            clear_rank = 5

    # --- First clear detection ---
    with db.lock:
        p = db.get_player(udid)
        q = p.get("quests") or {}
        key = f"{int(quest_index)}:{int(quest_level)}"
        first_clear_before = not bool((q.get("cleared_map") or {}).get(key))

    event_flow_idx = _as_int(row.get("event_flow"), 0) if (first_clear_before and row) else 0
    tutorial_idx = int(((p.get("tutorial") or {}).get("index", 0)) or 0)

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
                "item_type": itemtype_resolver.item_type_num_for_index(int(item_idx)),
                "item_count": int(amount),
            })
        return datas

    get_first_clear_item: List[Dict[str, Any]] = []
    get_quest_Items: List[Dict[str, Any]] = []
    if first_clear_before and row:
        fcr = int(row.get("first_clear_reward", 0))
        if fcr > 0:
            get_first_clear_item.extend(_itemdatas(fcr, 1))
    if row:
        ridx = _as_int(row.get("reward_item_index"), 0)
        rcnt = _as_int(row.get("reward_item_count"), 0)
        if ridx > 0 and rcnt > 0:
            get_quest_Items.extend(_itemdatas(ridx, rcnt))
        qtype = (row.get("quest_type") or "").strip().lower()
        if qtype not in ("worldboss",):
            eridx = _as_int(row.get("event_reward_item_index"), 0)
            ercnt = _as_int(row.get("event_reward_item_count"), 0)
            if eridx > 0 and ercnt > 0:
                get_quest_Items.extend(_itemdatas(eridx, ercnt))

    get_items_drop: List[Dict[str, Any]] = []
    for rec in (items_drop_in or []):
        idx = _as_int(rec.get("item_index"), 0)
        cnt = _as_int(rec.get("item_count"), 0)
        if idx > 0 and cnt > 0:
            get_items_drop.extend(_itemdatas(idx, cnt))

    # --- Persist items (drops + table rewards) ---
    total_remain_items: List[Dict[str, Any]] = []
    for it in get_items_drop:
        slot = db.add_item(udid, int(it["item_index"]), int(it["item_count"]), equipped=False)
        total_remain_items.append(build_inventorydata(slot))
    reward_items_inv = _grant_items_for_row(udid, row, is_first_clear=first_clear_before)
    total_remain_items.extend(reward_items_inv)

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
        q["active"] = None
        # Refresh tutorial cache for response after quest update
        tut = p.get("tutorial")
        if not isinstance(tut, dict):
            tut = {"skipped": True, "completed": True, "index": 0}
            p["tutorial"] = tut
        if event_flow_idx > 0:
            tut["index"] = int(event_flow_idx)
            tutorial_idx = int(event_flow_idx)
        else:
            tutorial_idx = int((tut.get("index", tutorial_idx) or 0))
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
        "quest_level": int(quest_level),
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
        "tutorial_index": int(tutorial_idx),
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
        q.setdefault("fail_count", {})
        q["fail_count"][key] = int(q["fail_count"].get(key, 0)) + 1
        q["active"] = None
        db._save()
    out = _ok_base()
    out.update({"quest_index": int(quest_index), "quest_level": int(quest_level), "dead_count": 0, "try_again_sec": 0})
    return out




# --------------------------------------------------------------------------------------
# Compatibility exports for WorldBoss / Crack (so world_handler and others keep working)
# --------------------------------------------------------------------------------------
try:
    # Re-export from split file if present:
    from .quests_bosscrack_handler import (
        worldboss, _ensure_worldboss_state,
        handle_get_worldboss, handle_worldboss_level_down,
        handle_create_worldboss, handle_fail_worldboss, handle_success_worldboss,
        cracks, _ensure_crack_state,
        handle_crack_share_del, handle_crack_list, handle_crack_open,
        handle_crack_join, handle_create_crack, handle_fail_crack, handle_success_crack,
    )  # type: ignore
except Exception:
    # Minimal stubs if you haven't split them yet.
    class _WBStub:
        def first_index(self) -> int: return 1
        def get(self, index: int) -> Optional[Dict[str, Any]]: return None
    def _ensure_worldboss_state(udid: str) -> Dict[str, Any]:
        with db.lock:
            p = db.get_player(udid)
            st = p.get("worldboss")
            if not isinstance(st, dict):
                st = {"index": 1, "level": 1, "clear_count": 0, "last_open": 0, "active": False}
                p["worldboss"] = st; db._save()
            return st
    worldboss = _WBStub()
    cracks = None
    def _ensure_crack_state(udid: str) -> Dict[str, Any]: return {"open": [], "joined": []}
    def handle_get_worldboss(*a, **kw):  return _ok_base()
    def handle_worldboss_level_down(*a, **kw): return _ok_base()
    def handle_create_worldboss(*a, **kw): return _ok_base()
    def handle_fail_worldboss(*a, **kw):  return _ok_base()
    def handle_success_worldboss(*a, **kw): return _ok_base()
    def handle_crack_share_del(*a, **kw): return _ok_base()
    def handle_crack_list(*a, **kw):      return {"error_code": 0, "result": 0, "success": True, "status": 0, "crack_list": []}
    def handle_crack_open(*a, **kw):      return _ok_base()
    def handle_crack_join(*a, **kw):      return _ok_base()
    def handle_create_crack(*a, **kw):    return _ok_base()
    def handle_fail_crack(*a, **kw):      return _ok_base()
    def handle_success_crack(*a, **kw):   return _ok_base()
