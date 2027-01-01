# items_handler.py - Items / crafting / sockets / upgrade / collections / presets handlers
# Drop-in rewrite with a local ItemType resolver (fixes empty Hone list when item_type=0)

from typing import Dict, Any, List, Optional, Tuple, Set
from collections import defaultdict
import os
import csv
import json
from functools import lru_cache
import random
from expansion import arsenal, forge_slot, gear


from player_db import (
    db,
    _item_stack_limit,
)

# --------------------------------------------------------------------------------------
# Paths / CSVs
# --------------------------------------------------------------------------------------
# Keep the same fallback directory logic the project uses: DB_Data under the server root.
# (ire_server.py sets IRE_DB_DATA_DIR -> <server>/DB_Data)
SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # up one level from WorldUtilities
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
ITEM_CSV   = os.path.join(DB_DIR, "SystemData_Item.csv")

PACKAGE_CSV = os.path.join(DB_DIR, "SystemData_Package.csv")
INVENTORYDATA_DIR = os.path.join(SCRIPT_DIR, "inventorydata")
ITEM_BONUS_CSV = os.path.join(INVENTORYDATA_DIR, "SystemData_ItemBonus.csv")


INVENTORYDATA_DIR = os.path.join(SCRIPT_DIR, "inventorydata")
ITEM_BONUS_CSV = os.path.join(INVENTORYDATA_DIR, "SystemData_ItemBonus.csv")


TRANSCENDENCE_TABLE_CANDIDATES = (
    os.path.join(INVENTORYDATA_DIR, "SystemData_Transcendence.txt"),
    os.path.join(DB_DIR, "SystemData_Transcendence.txt"),
    os.path.join(DB_DIR, "Getting_inventorydata", "SystemData_Transcendence.txt"),
)

BONUS_UPGRADE_TABLE_CANDIDATES = (
    os.path.join(INVENTORYDATA_DIR, "SystemData_BonusPassiveUpgrade.txt"),
    os.path.join(DB_DIR, "SystemData_BonusPassiveUpgrade.txt"),
    os.path.join(DB_DIR, "Getting_inventorydata", "SystemData_BonusPassiveUpgrade.txt"),
)


RECIPE_CSV_CANDIDATES = (
    os.path.join(INVENTORYDATA_DIR, "SystemData_Recipe.csv"),
    os.path.join(DB_DIR, "SystemData_Recipe.csv"),
    os.path.join(DB_DIR, "Getting_inventorydata", "SystemData_Recipe.csv"),
)

_RNG = random.SystemRandom()

# SkillType enum subset (BMNet.SkillType values)
_SKILL_TYPE_IDS = {
    "AddMaxHP": 0,
    "AddMaxST": 1,
    "AddRecoveryST": 2,
    "DecSpendST": 3,
    "AddAttackPower": 4,
    "AddDefensePower": 5,
    "AddCriticalRate": 6,
    "AddFirePower": 7,
    "AddWindPower": 8,
    "AddElectronicPower": 9,
    "AddDarknessPower": 10,
    "AddFireResist": 11,
    "AddWindResist": 12,
    "AddElectronicResist": 13,
    "AddDarknessResist": 14,
    "AddGroggyPower": 15,
    "AddStunPower": 16,
    "AddWeakPower": 17,
    "AddPoisonPower": 18,
    "AddExplosionPower": 19,
    "AddStunImmune": 20,
    "AddWeakImmune": 21,
    "AddPoisonImmune": 22,
    "AddExplosionImmune": 23,
    "UpgradeEvade": 24,
    "AddGuardLevel": 25,
    "AddRewardExp": 26,
    "AddRewardGold": 27,
    "AddRewardItem": 28,
    "AddRewardTooth": 29,
    "AutoRecovery": 30,
    "Berserker": 31,
    "AddMoveSpeed": 32,
    "DecSpecialAttackCoolTime": 33,
    "AddShootableAttackPower": 34,
    "AddEvadeDistance": 35,
    "Pickup": 36,
    "AddForce": 37,
    "AddStability": 38,
    "AddRecoveryHP": 39,
}

def _skill_ids(*names: str) -> tuple[int, ...]:
    return tuple(_SKILL_TYPE_IDS[n] for n in names if n in _SKILL_TYPE_IDS)


_WEAPON_SKILL_POOL_IDS: tuple[int, ...] = _skill_ids(
    "AddAttackPower",
    "AddCriticalRate",
    "AddGroggyPower",
    "AddStunPower",
    "AddWeakPower",
    "AddPoisonPower",
    "AddExplosionPower",
    "AddMoveSpeed",
    "AddEvadeDistance",
    "AddShootableAttackPower",
    "AddForce",
    "Berserker",
)

_WEAPON_SPECIAL_POOL_IDS: tuple[int, ...] = _skill_ids(
    "AddAttackPower",
    "AddCriticalRate",
    "AddGroggyPower",
    "AddStunPower",
    "AddPoisonPower",
    "AddExplosionPower",
    "AddFirePower",
    "AddWindPower",
    "AddElectronicPower",
    "AddDarknessPower",
    "AddShootableAttackPower",
    "AddForce",
    "Berserker",
)

_WEAPON_FALSEGOD_POOL_IDS: tuple[int, ...] = _skill_ids(
    "AddAttackPower",
    "AddCriticalRate",
    "AddGroggyPower",
    "AddStunPower",
    "AddPoisonPower",
    "AddExplosionPower",
    "AddMoveSpeed",
    "AddEvadeDistance",
    "AddForce",
    "AddStability",
    "AddShootableAttackPower",
    "Berserker",
)

_ARMOR_DEFENSE_POOL = _skill_ids(
    "AddMaxHP",
    "AddDefensePower",
    "AddStability",
    "AddRecoveryHP",
    "AddFireResist",
    "AddWindResist",
    "AddElectronicResist",
    "AddDarknessResist",
    "AddStunImmune",
    "AddWeakImmune",
    "AddPoisonImmune",
    "AddExplosionImmune",
)

_ARMOR_ADVANCED_POOL = _skill_ids(
    "AddMaxHP",
    "AddDefensePower",
    "AddStability",
    "AddRecoveryHP",
    "AddGroggyPower",
    "AddMoveSpeed",
    "AddFireResist",
    "AddWindResist",
    "AddElectronicResist",
    "AddDarknessResist",
)

_ARMOR_RESIST_POOL = _skill_ids(
    "AddMaxHP",
    "AddDefensePower",
    "AddFireResist",
    "AddWindResist",
    "AddElectronicResist",
    "AddDarknessResist",
    "AddStunImmune",
    "AddWeakImmune",
    "AddPoisonImmune",
    "AddExplosionImmune",
    "AddRecoveryHP",
    "AddStability",
)

_OLD_RING_POOL = _skill_ids(
    "AddAttackPower",
    "AddCriticalRate",
    "AddMoveSpeed",
    "AddRewardExp",
    "AddRewardGold",
    "AddRewardItem",
    "AddRewardTooth",
    "AddForce",
    "Berserker",
)

_ACCESSORY_DEFENSE_POOL = _skill_ids(
    "AddMaxHP",
    "AddDefensePower",
    "AddFireResist",
    "AddWindResist",
    "AddElectronicResist",
    "AddDarknessResist",
    "AddStunImmune",
    "AddWeakImmune",
    "AddPoisonImmune",
    "AddExplosionImmune",
    "AutoRecovery",
    "AddRecoveryHP",
    "AddStability",
)

_OLD_ACCESSORY_POOL = _skill_ids(
    "AddRewardExp",
    "AddRewardGold",
    "AddRewardItem",
    "AddRewardTooth",
    "AddMoveSpeed",
    "AddEvadeDistance",
    "Pickup",
    "AutoRecovery",
    "AddRecoveryHP",
    "DecSpendST",
    "AddRecoveryST",
)

_GENERIC_SKILL_POOL = _skill_ids(
    "AddAttackPower",
    "AddDefensePower",
    "AddMaxHP",
    "AddMoveSpeed",
    "AddRewardExp",
    "AddRewardGold",
    "AddStability",
    "AddRecoveryHP",
)

# Every accessory uses its actual slot, even when the old Group is empty.
# Farming remains available through fixed passives and imbued shards.
_CHAOS_UTILITY = _skill_ids("AddMaxST", "AddRecoveryST", "DecSpendST", "AddMoveSpeed",
                           "AddEvadeDistance", "DecSpecialAttackCoolTime")
_ACCESSORIES = {
    "Ring": _skill_ids("AddAttackPower", "AddCriticalRate", "AddGroggyPower", "AddFirePower",
                       "AddWindPower", "AddElectronicPower", "AddDarknessPower", "Berserker", "AddForce"),
    "Necklace": _ACCESSORY_DEFENSE_POOL,
    "Bracelet": _skill_ids("AddCriticalRate", "AddStunPower", "AddWeakPower", "AddPoisonPower",
                           "AddExplosionPower", "AddForce", "AddGroggyPower", "DecSpecialAttackCoolTime"),
    "Cape": _skill_ids("AddMaxST", "AddRecoveryST", "DecSpendST", "AddMoveSpeed",
                       "AddEvadeDistance", "UpgradeEvade", "AddStability", "Pickup"),
}


def _previous_accessory_pool(info):
    """Recover a pre-106 implicit roll only on an existing, unmaterialized item."""
    group = info["SkillGroup"].lower()
    if "ring" in group:
        return _OLD_RING_POOL
    if "necklace" in group:
        return _ACCESSORY_DEFENSE_POOL
    return _OLD_ACCESSORY_POOL


def _weapon_channels(info):
    primary, secondary, first, second = arsenal.profile(info["Index"])
    physical = _skill_ids("AddAttackPower") if primary == -1 or info["Rarity"] == "Chaos" else ()
    return (physical + tuple(7 + i for i in (primary, secondary) if i >= 0)
            + tuple(16 + i for i in (first, second) if i >= 0))


def _skill_pool_for_info(info: Optional[Dict[str, Any]]) -> tuple[int, ...]:
    if not info:
        return _GENERIC_SKILL_POOL
    category = (info.get("Category") or "").strip().lower()
    # A Codex alias must never change a legacy item's reroll pool.
    group = (info.get("SkillGroup", info.get("Group")) or "").strip().lower()
    random_idx = int(info.get("RandomSkillIndex", 0) or 0)
    prefix = random_idx // 10 if random_idx else 0

    if forge_slot.eligible(info):
        if category == "weapon":
            return _weapon_channels(info) + _skill_ids(
                "AddCriticalRate", "AddGroggyPower", "AddForce", "Berserker",
                "AddMoveSpeed", "AddEvadeDistance", "AddStability", "DecSpendST")
    if category == "accessory":
        return _ACCESSORIES[info["TypeName"]]

    if prefix >= 20740 or "falsegod" in group:
        return _WEAPON_FALSEGOD_POOL_IDS if category == "weapon" else _ARMOR_ADVANCED_POOL

    if category == "weapon":
        if "rifthound" in group or "shade" in group or prefix in {20570, 20580, 20590}:
            return _WEAPON_SPECIAL_POOL_IDS
        return _WEAPON_SKILL_POOL_IDS

    if category == "armor":
        if "resist" in group:
            return _ARMOR_RESIST_POOL
        if "shadow" in group or "gatekeeper" in group or prefix in {20520, 20530, 20540, 20550}:
            return _ARMOR_ADVANCED_POOL
        return _ARMOR_DEFENSE_POOL

    return _GENERIC_SKILL_POOL

_ITEMTYPE_MTIME = 0.0
_ITEMTYPE_CACHE: Dict[int, int] = {}

_ITEMTYPE_BY_NAME = {
    "none": -1,
    "gauntlet": 0,
    "blade": 1,
    "lance": 2,
    "dual": 3,
    "hammer": 4,
    "tachi": 5,
    "onehand": 6,
    "head": 100,
    "upper": 101,
    "lower": 102,
    "gloves": 103,
    "boots": 104,
    "cape": 105,
    "necklace": 200,
    "ring": 201,
    "bracelet": 202,
    "material": 300,
    "weaponupgrade": 301,
    "armorupgrade": 302,
    "buff": 303,
    "recovery": 304,
    "revive": 305,
    "shard": 306,
    "summon": 307,
    "hide": 308,
    "addcrackslot": 309,
    "chargeeco": 310,
    "rescue": 311,
    "box": 312,
    "exp": 313,
    "shootable": 350,
    "bloodmemory": 351,
    "salvation": 352,
    "shardoffensive": 400,
    "sharddefensive": 401,
    "shardassisted": 402,
}


def _item_type_from_row(row: Dict[str, Any]) -> int:
    for key in ("Type", "ItemType", "Group", "SubGroup"):
        raw = row.get(key)
        if raw is None:
            continue
        text = str(raw).strip()
        if not text:
            continue
        lower = text.lower()
        if lower in _ITEMTYPE_BY_NAME:
            return int(_ITEMTYPE_BY_NAME[lower])
        try:
            code = int(float(text))
        except Exception:
            code = None
        if code is not None:
            return code
    return 0


def _item_type_guess(index: int) -> int:
    idx = int(index)
    if 20000 <= idx < 30000:
        return 300  # crafting materials
    return 0

_ITEM_MASTER_MTIME = 0.0
_ITEM_MASTER: Dict[int, Dict[str, Any]] = {}

_ITEM_BONUS_MTIME = 0.0
_ITEM_BONUS: Dict[int, Dict[str, int]] = {}

@lru_cache(maxsize=1)
def _recipe_table():
    # This is the same table used to generate the Android inventory patch.
    # The old recipe CSV contains quest/difficulty tuples, not ingredients.
    with open(os.path.join(DB_DIR, "SystemData_Recipe.json"), encoding="utf-8") as f:
        return {row["Index"]: row for row in json.load(f)}


@lru_cache(maxsize=1)
def _collection_table():
    with open(os.path.join(DB_DIR, "SystemData_Collection.json"), encoding="utf-8") as f:
        return {(row["Index"], row["Category"] + 1, row["Grade"]): row for row in json.load(f)}


def item_type_num_for_index(item_index: int) -> int:
    """Resolve numeric ItemType enum for a given Index using SystemData_Item.csv."""
    global _ITEMTYPE_MTIME, _ITEMTYPE_CACHE
    try:
        if not os.path.isfile(ITEM_CSV):
            return 0
        m = os.path.getmtime(ITEM_CSV)
        if not _ITEMTYPE_CACHE or m > _ITEMTYPE_MTIME:
            cache: Dict[int, int] = {}
            with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        idx = int(float(row.get("Index", "0")))
                    except Exception:
                        continue
                    code = _item_type_from_row(row)
                    cache[idx] = int(code)
            _ITEMTYPE_CACHE = cache
            _ITEMTYPE_MTIME = m
        idx = int(item_index)
        cached = _ITEMTYPE_CACHE.get(idx)
        if cached is None:
            guess = _item_type_guess(idx)
            if guess != 0:
                _ITEMTYPE_CACHE[idx] = guess
                cached = guess
        return int(cached or 0)
    except Exception:
        return 0


def _load_item_master() -> None:
    """Cache select columns from SystemData_Item.csv for compose/hone helpers."""
    global _ITEM_MASTER_MTIME, _ITEM_MASTER
    if not os.path.isfile(ITEM_CSV):
        _ITEM_MASTER = {}
        _ITEM_MASTER_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(ITEM_CSV)
        if _ITEM_MASTER and mtime <= _ITEM_MASTER_MTIME:
            return
        _load_item_bonus_table()
        cache: Dict[int, Dict[str, Any]] = {}
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                except Exception:
                    continue
                try:
                    grade = int(float(row.get("Grade", "0") or 0))
                except Exception:
                    grade = 0
                try:
                    compose_index = int(float(row.get("ComposeIndex", "0") or 0))
                except Exception:
                    compose_index = 0
                try:
                    reforging_price = int(float(row.get("ReforgingSkillPrice", "0") or 0))
                except Exception:
                    reforging_price = 0
                try:
                    min_skill = int(float(row.get("MinSkillCount", "0") or 0))
                except Exception:
                    min_skill = 0
                try:
                    max_skill = int(float(row.get("MaxSkillCount", "0") or 0))
                except Exception:
                    max_skill = 0
                try:
                    random_skill_index = int(float(row.get("RandomSkillIndex", "0") or 0))
                except Exception:
                    random_skill_index = 0
                bonus = _ITEM_BONUS.get(idx, {})
                try:
                    transcendence_index = int(float(row.get("TranscendenceIndex", "0") or 0))
                except Exception:
                    transcendence_index = 0
                try:
                    transcendence_exp = int(float(row.get("TranscendenceEXP", "0") or 0))
                except Exception:
                    transcendence_exp = 0
                try:
                    transcendence_gold = int(float(row.get("TranscendenceGold", "0") or 0))
                except Exception:
                    transcendence_gold = 0
                try:
                    min_shard = int(float(row.get("MinShardSlot", "0") or 0))
                except Exception:
                    min_shard = 0
                try:
                    max_shard = int(float(row.get("MaxShardSlot", "0") or 0))
                except Exception:
                    max_shard = 0
                try:
                    limit_shard = int(float(row.get("LimitShardSlot", "0") or 0))
                except Exception:
                    limit_shard = 0
                category = row.get("Category") or ""
                item_type_name = row.get("Type") or ""
                cache[idx] = {
                    "Index": idx,
                    "Name": row.get("Name") or "",
                    "Group": row.get("CodexGroup") or row.get("Group") or "",
                    "SkillGroup": row.get("Group") or "",
                    "Rarity": row.get("Rarity") or "Normal",
                    "SubGroup": row.get("SubGroup") or "",
                    "Category": category,
                    "TypeName": item_type_name,
                    "Grade": grade,
                    "ComposeIndex": compose_index,
                    "Compose": int(row.get("Compose") or 0),
                    "BuyType": row.get("BuyType") or "None",
                    "SellType": row.get("SellType") or "None",
                    "AddShardSlotPrice": int(row.get("AddShardSlotPrice") or 0),
                    "BonusReset": int(row.get("BonusReset") or 0),
                    "ReforgingSkillPrice": reforging_price,
                    "MinSkillCount": max(0, min_skill),
                    "MaxSkillCount": max(0, max_skill),
                    "RandomSkillIndex": max(0, random_skill_index),
                    "MinShardSlot": max(0, min_shard),
                    "MaxShardSlot": max(0, max_shard),
                    "LimitShardSlot": max(0, limit_shard),
                    "BonusAttackPower": int(bonus.get("bonusattack", 0)),
                    "BonusElementPower": int(bonus.get("bonuselement", 0)),
                    "BonusAbnormalPower": int(bonus.get("bonusabnormal", 0)),
                    "TranscendenceIndex": max(0, transcendence_index),
                    "TranscendenceExp": max(0, transcendence_exp),
                    "TranscendenceGold": max(0, transcendence_gold),

                }
        _ITEM_MASTER = cache
        _ITEM_MASTER_MTIME = mtime
    except Exception:
        _ITEM_MASTER = {}
        _ITEM_MASTER_MTIME = 0.0


def _item_master(idx: int) -> Optional[Dict[str, Any]]:
    _load_item_master()
    return _ITEM_MASTER.get(int(idx))


_TRANSCENDENCE_MTIME = 0.0
_TRANSCENDENCE_CACHE: Dict[int, Dict[int, Dict[str, int]]] = {}


_BONUS_UPGRADE_MTIME = 0.0
_BONUS_UPGRADE_CACHE: Dict[int, Dict[str, Any]] = {}


_PACKAGE_MTIME = 0.0
_PACKAGE_CACHE: Dict[int, List[Dict[str, Any]]] = {}



def _transcendence_table_path() -> Optional[str]:
    for cand in TRANSCENDENCE_TABLE_CANDIDATES:
        if cand and os.path.isfile(cand):
            return cand
    return None


def _bonus_upgrade_table_path() -> Optional[str]:
    for cand in BONUS_UPGRADE_TABLE_CANDIDATES:
        if cand and os.path.isfile(cand):
            return cand
    return None


def _load_transcendence_table() -> None:
    global _TRANSCENDENCE_MTIME, _TRANSCENDENCE_CACHE
    path = _transcendence_table_path()
    if not path:
        _TRANSCENDENCE_CACHE = {}
        _TRANSCENDENCE_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(path)
        if _TRANSCENDENCE_CACHE and mtime <= _TRANSCENDENCE_MTIME:
            return
        cache: Dict[int, Dict[int, Dict[str, int]]] = {}
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0") or 0))
                except Exception:
                    continue
                try:
                    level_raw = int(float(row.get("Level", "0") or 0))
                except Exception:
                    level_raw = 0
                level = max(0, level_raw - 1)
                try:
                    exp = int(float(row.get("Exp", "0") or 0))
                except Exception:
                    exp = 0
                try:
                    gem = int(float(row.get("Gem", "0") or 0))
                except Exception:
                    gem = 0
                try:
                    sum_exp = int(float(row.get("SumExp", "0") or 0))
                except Exception:
                    sum_exp = 0
                entry = {
                    "Index": int(idx),
                    "Level": level,
                    "Exp": max(0, int(exp)),
                    "Gem": max(0, int(gem)),
                    "SumExp": max(0, int(sum_exp) - exp),  # earned before this step
                }
                cache.setdefault(int(idx), {})[level] = entry
        _TRANSCENDENCE_CACHE = cache
        _TRANSCENDENCE_MTIME = mtime
    except Exception:
        _TRANSCENDENCE_CACHE = {}
        _TRANSCENDENCE_MTIME = 0.0


def _transcendence_entry(index: int, level: int) -> Optional[Dict[str, int]]:
    _load_transcendence_table()
    if not index:
        return None
    data = _TRANSCENDENCE_CACHE.get(int(index))
    if not data:
        return None
    return data.get(max(0, int(level)))


def _load_bonus_upgrade_table() -> None:
    global _BONUS_UPGRADE_CACHE, _BONUS_UPGRADE_MTIME
    path = _bonus_upgrade_table_path()
    if not path:
        _BONUS_UPGRADE_CACHE = {}
        _BONUS_UPGRADE_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(path)
        if _BONUS_UPGRADE_CACHE and mtime <= _BONUS_UPGRADE_MTIME:
            return
        cache: Dict[int, Dict[str, Any]] = {}
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    point = int(float(row.get("SkillPoint", "0") or 0))
                except Exception:
                    continue
                if point <= 0:
                    continue
                try:
                    gem = int(float(row.get("Gem", "0") or 0))
                except Exception:
                    gem = 0
                try:
                    unlock = int(float(row.get("UnlockPrice", "0") or 0))
                except Exception:
                    unlock = 0
                try:
                    need_level = int(float(row.get("MakeNeedLevel", "0") or 0))
                except Exception:
                    need_level = 0
                # Use the same single stack as the Android confirmation.
                from expansion.workshop import price
                gem, ingredient, amount = price(point)
                mats = [(ingredient, amount)]
                cache[int(point)] = {
                    "SkillPoint": int(point),
                    "Gem": max(0, gem),
                    "UnlockPrice": max(0, unlock),
                    "MakeNeedLevel": max(0, need_level),
                    "Materials": mats,
                }
        _BONUS_UPGRADE_CACHE = cache
        _BONUS_UPGRADE_MTIME = mtime
    except Exception:
        _BONUS_UPGRADE_CACHE = {}
        _BONUS_UPGRADE_MTIME = 0.0


def _bonus_upgrade_entry(skill_point: int) -> Optional[Dict[str, Any]]:
    _load_bonus_upgrade_table()
    return _BONUS_UPGRADE_CACHE.get(int(skill_point))


def _bonus_upgrade_max_point() -> int:
    _load_bonus_upgrade_table()
    if not _BONUS_UPGRADE_CACHE:
        return 0
    try:
        return max(_BONUS_UPGRADE_CACHE.keys())
    except ValueError:
        return 0



def _load_package_table() -> None:
    global _PACKAGE_MTIME, _PACKAGE_CACHE
    path = PACKAGE_CSV
    if not path or not os.path.isfile(path):
        _PACKAGE_CACHE = {}
        _PACKAGE_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(path)
        if _PACKAGE_CACHE and mtime <= _PACKAGE_MTIME:
            return
        cache: Dict[int, List[Dict[str, Any]]] = {}
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0") or 0))
                except Exception:
                    continue
                if not idx:
                    continue
                entry = {
                    "reward_type": (row.get("RewardType") or "").strip(),
                    "reward_amount": _as_int(row.get("RewardAmount"), 0),
                    "item_index": _as_int(row.get("ItemIndex"), 0),
                    "level_up": _as_int(row.get("LevelUp"), 0),
                }
                cache.setdefault(int(idx), []).append(entry)
        _PACKAGE_CACHE = cache
        _PACKAGE_MTIME = mtime
    except Exception:
        _PACKAGE_CACHE = {}
        _PACKAGE_MTIME = 0.0


def _package_entries(idx: int) -> List[Dict[str, Any]]:
    _load_package_table()
    return list(_PACKAGE_CACHE.get(int(idx), []))


def _expand_package_rewards(
    idx: int,
    count: int = 1,
    visited: Optional[set[int]] = None,
    *, immediate_only: bool = False,
) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    item_idx = int(idx or 0)
    qty = int(count or 0)
    if item_idx <= 0 or qty <= 0:
        return [], {}
    if visited is None:
        visited = set()
    if item_idx in visited:
        return [], {}

    entries = _package_entries(item_idx)
    if entries:
        visited.add(item_idx)
        items: List[Tuple[int, int]] = []
        currency: defaultdict[str, int] = defaultdict(int)
        for entry in entries:
            if immediate_only and entry["level_up"]:
                continue
            rtype = (entry.get("reward_type") or "").strip().lower()
            amount = _as_int(entry.get("reward_amount"), 0) * qty
            target = _as_int(entry.get("item_index"), 0)
            if amount <= 0:
                amount = qty if rtype in ("item", "box", "package", "") else 0

            if rtype in ("item", "box", "package", ""):
                if target <= 0 or amount <= 0:
                    continue
                sub_items, sub_cur = _expand_package_rewards(target, amount, visited, immediate_only=immediate_only)
                if sub_items:
                    items.extend(sub_items)
                else:
                    items.append((target, amount))
                for cur, val in sub_cur.items():
                    currency[cur] += int(val)
            elif rtype in ("gold", "gem", "bone", "mileage"):
                if amount > 0:
                    currency[rtype] += int(amount)
            else:
                if target <= 0 or amount <= 0:
                    continue
                sub_items, sub_cur = _expand_package_rewards(target, amount, visited, immediate_only=immediate_only)
                if sub_items:
                    items.extend(sub_items)
                else:
                    items.append((target, amount))
                for cur, val in sub_cur.items():
                    currency[cur] += int(val)
        visited.remove(item_idx)
        return items, dict(currency)

    return [(item_idx, qty)], {}


# PostSendType.WeaponUpgradePackage / ArmorUpgradePackage. The historical
# products are one-time grants. LevelUp is the required *character* level,
# as specified by the localized package text. The stones have no level field.
_MILESTONE_MAIL = {128300: 151, 128301: 151, 128302: 151,
                   128310: 152, 128311: 152, 128312: 152}


def grant_package_rewards(udid: str, idx: int, count: int = 1):
    """Register level rewards and return only the immediate items and currencies.

    Called in the shop purchase transaction. Do not infer ownership from old
    purchases: earlier saves already received every package line at purchase.
    """
    if idx in _MILESTONE_MAIL:
        with db.lock:
            player = db.get_player(udid)
            player.setdefault("level_packages", {}).setdefault(str(idx), 0)
            db._save()
    return _expand_package_rewards(idx, count, immediate_only=True)


def deliver_package_milestones(udid: str):
    """Post each earned reward once, including all levels passed in a single run."""
    import time
    from .postfriend_handler import _seed_posts_if_empty

    with db.lock:
        player = db.get_player(udid)
        level = player["character_level"]
        registered = player.get("level_packages", {})
        for key, delivered in registered.items():
            idx = int(key)
            if idx not in _MILESTONE_MAIL:
                continue
            due = [entry for entry in _package_entries(idx) if delivered < entry["level_up"] <= level]
            if not due:
                continue
            _seed_posts_if_empty(udid)
            posts = player["posts"]
            sn = max((post["post_sn"] for post in posts), default=0)
            for offset, row in enumerate(due, 1):
                item = dict(item_index=row["item_index"], item_count=row["reward_amount"])
                if row["reward_type"] != "Item" or item["item_count"] <= 0 or not _item_master(item["item_index"]):
                    raise ValueError(f"Invalid level reward in package {idx}")
                posts.append(dict(post_sn=sn + offset, post_type=_MILESTONE_MAIL[idx],
                                  title=f"Reinforcement package, level {row['level_up']}",
                                  created_at=int(time.time()), expire_at=0,
                                  is_attach_received=False, items=[item]))
            registered[key] = max(row["level_up"] for row in due)
            db._save()


def expand_package_rewards(idx: int, count: int = 1) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    """Public helper used by other handlers to expand package indices."""
    return _expand_package_rewards(idx, count)


def roll_box_drop(drop_idx: int, count: int = 1, *, inventory=()) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    """Appraise owned portable boxes. Unknown inputs must not consume a box."""
    from .item_handler_boxes import draw
    items = []
    for _ in range(count):
        chosen = draw(ITEM_CSV, drop_idx, _RNG, inventory=inventory)
        if chosen is None:
            return [], {}
        items.append(chosen)
    return items, {}


def roll_shop_box_drop(product_index, drop_idx, count=1):
    """Some forge offers change the grade, odds or quantity of a portable box."""
    from .item_handler_boxes import draw
    items = []
    for _ in range(count):
        chosen = draw(ITEM_CSV, drop_idx, _RNG, product_index)
        if chosen is None:
            # Abort the shop transaction instead of charging for an empty roll.
            raise ValueError(f"Unknown shop box {product_index}/{drop_idx}")
        items.append(chosen)
    return items, {}


def grant_box_item(udid, item_idx, count, *, forge=False):
    """Materialize equipment properties on the saved slot before sending it."""
    with db.lock:
        info = _item_master(item_idx)
        if not info or count <= 0:
            raise ValueError(f"Invalid box reward {item_idx} x {count}")
        reward = db.add_item(udid, item_idx, count)
        if info["Category"] not in ("Weapon", "Armor", "Accessory"):
            return reward
        slot = _find_slot(db.get_player(udid)["inventory"], reward["inven_sn"])
        _apply_item_template(slot, info=info)
        if forge and info["Grade"] >= 21:
            _ensure_sockets(slot, info["MaxShardSlot"])
        if gear.is_regalia(item_idx) or 3090600 <= item_idx <= 3090603 or item_idx in (25004, 25011, 81000, 81001, 86000, 86001, 91000, 91001):
            amount = _RNG.randint(info["MinSkillCount"], info["MaxSkillCount"])
            if amount:
                slot["items_skill"] = _skill_rolls(item_idx, slot["inven_sn"], amount)
        db._save()
        return dict(slot)


def initialize_weapon(slot):
    from expansion import honing
    honing.seed(slot, _item_master(slot["item_index"]))


def initialize_endgame(slot, *, login=False):
    """Save generated bonuses before showing a slot, including old implicit rolls."""
    info = _item_master(slot["item_index"])
    if not info or not info["MaxSkillCount"]:
        return
    if forge_slot.eligible(info):
        _apply_item_template(slot, info=info)
        offer = slot.get("forge_offer")
        if offer and 0 < len(offer["lines"]) < info["MaxSkillCount"]:
            # Older paid previews must stay selectable. Preserve every line,
            # point, lock and revision, adding the missing roll only once.
            offer["lines"] = _skill_rolls(info["Index"], f"{slot['inven_sn']}/upgrade",
                                         info["MaxSkillCount"], existing=offer["lines"])
    elif info["Category"] == "Accessory" and not slot.get("items_skill") and info["MinSkillCount"]:
        slot["items_skill"] = _skill_rolls(info["Index"], slot["inven_sn"], info["MinSkillCount"],
                                          legacy_accessory=login)


def _apply_item_template(slot: Dict[str, Any], *, info: Optional[Dict[str, Any]] = None, idx: Optional[int] = None) -> None:
    """Apply known item metadata (type/bonus/socket limits) to an inventory slot."""
    if not slot:
        return
    if info is None:
        key = idx if idx is not None else slot.get("item_index")
        info = _item_master(key) if key is not None else None
    if not info:
        return
    slot["item_index"] = int(info.get("Index", slot.get("item_index", 0)))
    slot["item_type"] = item_type_num_for_index(slot.get("item_index", 0))
    targeted = forge_slot.eligible(info)
    forge_slot.sync_hone(slot, info)
    if targeted:
        # The second element changed between editions. Remap only weapon
        # bonus lines, including locked lines in an already paid preview.
        # Socketed shards are independent items and remain untouched.
        if slot["item_index"] // 40 in (3134800 // 40, 3139200 // 40):
            for lines in (slot.get("items_skill"), (slot.get("forge_offer") or {}).get("lines")):
                for line in lines or ():
                    if isinstance(line, dict) and line.get("skill_index") == 9:
                        line["skill_index"] = 8
    for name, key in (("bonusattack", "BonusAttackPower"), ("bonuselement", "BonusElementPower"),
                      ("bonusabnormal", "BonusAbnormalPower")):
        slot[name] = int(slot.get("bonus_roll", {}).get(name, info.get(key, slot.get(name, 0))))

    sockets = list(slot.get("items_socket") or [])
    min_slots = int(info.get("MinShardSlot", 0) or 0)
    if min_slots > 0:
        while len(sockets) < min_slots:
            sockets.append({"socket_arr": len(sockets) + 1, "socket_index": 0, "isfree": True})
    # Ensure socket_arr indexes are consistent
    for idx_socket, sock in enumerate(sockets):
        if isinstance(sock, dict):
            sock["socket_arr"] = idx_socket + 1
            sock.setdefault("socket_index", 0)
            sock.setdefault("isfree", bool(sock.get("isfree", True)))
    slot["items_socket"] = sockets

    # Generate minimum skills consistently for legacy slots with no persisted roll.
    skills = list(slot.get("items_skill") or [])
    min_skill = int(info.get("MinSkillCount", 0) or 0)
    max_skill = int(info.get("MaxSkillCount", 0) or 0)
    if targeted:
        # Preserve previously paid points, including on an incompatible or
        # duplicated skill. Reserve all valid IDs before filling gaps.
        slot["items_skill"] = _skill_rolls(slot["item_index"], _as_int(slot.get("inven_sn")),
                                           max(min_skill, len(skills)), existing=skills)
        return
    if max_skill > 0 and len(skills) > max_skill:
        skills = skills[:max_skill]
    if min_skill > 0 and len(skills) < min_skill:
        needed = min_skill - len(skills)
        rolls = _skill_rolls(slot.get("item_index", 0), _as_int(slot.get("inven_sn", 0)), needed)
        skills.extend(rolls)
        if max_skill > 0 and len(skills) > max_skill:
            skills = skills[:max_skill]
    slot["items_skill"] = skills


def _ok_base() -> Dict[str, Any]:
    return {"error_code": 0, "result": 0, "success": True, "status": 0}

def _as_int(v, default=0) -> int:
    try:
        return int(v)
    except Exception:
        return int(default)


_INVENTORY_SLOT_KEY_CANDIDATES = (
    "inven_sn",
    "invensn",
    "inventory_sn",
    "inventorysn",
    "inventory_slot",
    "inventoryslot",
    "inventory_slot_id",
    "inventoryslotid",

    "inventory_slot_no",
    "inventoryslotno",
    "inventory_slot_uid",
    "inventoryslotuid",
    "slot",
    "slot_sn",
    "slotsn",
    "slot_id",
    "slotid",
    "slot_uid",
    "slotuid",
    "slot_num",
    "slotnum",
    "slot_no",
    "slotno",
    "slot_number",
    "slotnumber",
    "slot_index",
    "slotindex",
    "slot_pos",
    "slotpos",
    "item_sn",
    "itemsn",
    "item_slot",
    "itemslot",
    "uid",
)


_INVENTORY_SLOT_DESCEND_EXCLUDE = ("skill", "socket", "quest", "drop", "reward", "mail", "achieve", "buff")


def _entry_inven_sn(entry, default: int = 0) -> int:
    """Coerce assorted slot identifiers from packets into an inventory serial number."""


    def _coerce(value) -> Optional[int]:
        try:
            coerced = int(value)
        except Exception:
            return None
        return coerced if coerced != 0 else None

    def _search(obj: Any, seen: Set[int]) -> Optional[int]:
        obj_id = id(obj)
        if obj_id in seen:
            return None
        seen.add(obj_id)

        if isinstance(obj, dict):
            # 1) Exact key matches (fast path for known payloads)
            for key in _INVENTORY_SLOT_KEY_CANDIDATES:
                if key in obj:
                    hit = _coerce(obj.get(key))
                    if hit is not None:
                        return hit

            # 2) Case-insensitive / underscore-insensitive lookup
            lowered: Dict[str, Any] = {}
            normalized: Dict[str, Any] = {}
            for raw_key, value in obj.items():
                if not isinstance(raw_key, str):
                    continue
                low = raw_key.lower()
                lowered.setdefault(low, value)
                normalized.setdefault(low.replace("_", ""), value)

            for key in _INVENTORY_SLOT_KEY_CANDIDATES:
                low_key = key.lower()
                for candidate in (low_key, low_key.replace("_", "")):
                    if candidate in lowered:
                        hit = _coerce(lowered[candidate])
                        if hit is not None:
                            return hit
                    if candidate in normalized:
                        hit = _coerce(normalized[candidate])
                        if hit is not None:
                            return hit


            # 3) Nested payloads: recurse into child dict/list values, excluding obvious non-item blobs
            for raw_key, value in obj.items():
                if isinstance(raw_key, str):
                    lowered_key = raw_key.lower()
                    if any(excl in lowered_key for excl in _INVENTORY_SLOT_DESCEND_EXCLUDE):
                        continue
                if isinstance(value, (dict, list, tuple, set)):
                    nested = _search(value, seen)
                    if nested is not None:
                        return nested
            return None

        if isinstance(obj, (list, tuple, set)):
            for item in obj:
                nested = _search(item, seen)
                if nested is not None:
                    return nested
            return None

        return _coerce(obj)

    found = _search(entry, set())
    if found is None:
        try:
            return int(default)
        except Exception:
            return 0
    return int(found)


# InventoryData / ItemData builders the client expects
def _build_itemdata(inven_sn: int, item_index: int, item_type: int, item_count: int) -> Dict[str, Any]:
    return {
        "inven_sn":   int(inven_sn),
        "item_index": int(item_index),
        "item_type":  int(item_type),
        "item_count": int(item_count),
    }

def _build_inventorydata(slot: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not slot:
        return {
            "inven_sn": 0, "is_lock": False, "item_index": 0, "item_count": 0, "item_state": 0,
            "awake_count": 0, "trust_count": 0, "item_exp": 0, "item_level": 0,
            "transcendence_exp": 0, "transcendence_level": 0,
            "items_socket": [], "items_skill": [],
            "item_type": 0, "get_item_count": 0,
            "bonusattack": 0, "bonuselement": 0, "bonusabnormal": 0,
        }
    normalized = {
        "inven_sn": slot.get("inven_sn", 0),
        "is_lock": slot.get("is_lock", False),
        "item_index": slot.get("item_index", 0),
        "item_count": slot.get("item_count", 0),
        "item_state": slot.get("item_state", 0),
        "awake_count": slot.get("awake_count", 0),
        "trust_count": slot.get("trust_count", 0),
        "item_exp": slot.get("item_exp", 0),
        "item_level": slot.get("item_level", 0),
        "transcendence_exp": slot.get("transcendence_exp", 0),
        "transcendence_level": slot.get("transcendence_level", 0),
        "items_socket": [dict(s) for s in slot.get("items_socket", []) if isinstance(s, dict)],
        "items_skill": [dict(s) for s in slot.get("items_skill", []) if isinstance(s, dict)],
        "bonusattack": slot.get("bonusattack", 0),
        "bonuselement": slot.get("bonuselement", 0),
        "bonusabnormal": slot.get("bonusabnormal", 0),
        "get_item_count": slot.get("get_item_count", slot.get("item_count", 0)),
    }
    if "bonus_roll" in slot:
        normalized["bonus_roll"] = slot["bonus_roll"]
        if "hone_caps" in slot:
            normalized["hone_caps"] = slot["hone_caps"]
    _apply_item_template(normalized)
    item_index = int(normalized.get("item_index", 0))
    item_count = int(normalized.get("item_count", 0))
    item_type = int(normalized.get("item_type", item_type_num_for_index(item_index)))
    return {
        "inven_sn": int(normalized.get("inven_sn", 0)),
        "is_lock": bool(normalized.get("is_lock", False)),
        "item_index": item_index,
        "item_count": item_count,
        "item_state": int(normalized.get("item_state", 0)),
        "awake_count": int(normalized.get("awake_count", 0)),
        "trust_count": int(normalized.get("trust_count", 0)),
        "item_exp": int(normalized.get("item_exp", 0)),
        "item_level": int(normalized.get("item_level", 0)),
        "transcendence_exp": int(normalized.get("transcendence_exp", 0)),
        "transcendence_level": int(normalized.get("transcendence_level", 0)),
        "item_type": item_type,
        "get_item_count": int(normalized.get("get_item_count", item_count)),
        "bonusattack": int(normalized.get("bonusattack", 0)),
        "bonuselement": int(normalized.get("bonuselement", 0)),
        "bonusabnormal": int(normalized.get("bonusabnormal", 0)),
        "items_socket": list(normalized.get("items_socket", [])),
        "items_skill": list(normalized.get("items_skill", [])),
    }


def build_itemdata(inven_sn: int, item_index: int, item_type: int, item_count: int) -> Dict[str, Any]:
    """Public helper to build a lightweight ItemData envelope."""
    return _build_itemdata(inven_sn, item_index, item_type, item_count)


def build_inventorydata(slot: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Public helper to normalize an inventory slot into InventoryData shape."""
    return _build_inventorydata(slot)

def _find_slot(inv: List[Dict[str, Any]], sn: int) -> Optional[Dict[str, Any]]:
    sn = _as_int(sn)
    for s in inv:
        if _as_int(s.get("inven_sn", 0)) == sn:
            return s
    return None

def _owned_materials(inventory, entries, *, exclude_sn=0):
    """Resolve packet item lines against the exact saved slots before spending anything."""
    if not isinstance(entries, list) or not entries:
        return None
    slots = {s["inven_sn"]: s for s in inventory}
    seen, result = set(), []
    for entry in entries:
        if not isinstance(entry, dict):
            return None
        sn = _entry_inven_sn(entry)
        count = _as_int(entry.get("item_count", 0))
        slot = slots.get(sn)
        if (not slot or sn == exclude_sn or sn in seen or slot.get("item_state") or slot.get("is_lock")
                or slot.get("forge_offer")
                or slot["item_index"] != _as_int(entry.get("item_index")) or not 0 < count <= slot["item_count"]):
            return None
        seen.add(sn)
        result.append((slot, count))
    return result


def single_stack_reward(player, index, amount, *, preview=False):
    """Grant one material stack inside a packet, or just check capacity."""
    # Res_PlunderSuccess, Res_PlunderAttackerEnd and Res_GetAchieveReward
    # have one serial. InventoryMgr.AddItem adds the delta to that slot.
    limit = _item_stack_limit(index)
    if not 0 < amount <= limit:
        return 304, None
    inventory = player["inventory"]
    slot = next((s for s in inventory if s["item_index"] == index and not s.get("item_state")
                 and s["item_count"] + amount <= limit), None)
    if slot is None and len(inventory) >= player["inven_index"]:
        return 324, None
    if preview:
        return 0, None
    if slot is None:
        slot = dict(inven_sn=player["next_inven_sn"], item_index=index,
                    item_count=0, item_state=0, is_lock=False)
        player["next_inven_sn"] += 1
        inventory.append(slot)
    slot["item_count"] += amount
    return 0, dict(slot, get_item_count=amount)


def _inventory_output_error(player, outputs, inputs=()):
    """Check capacity after costs, for replies with a single slot per item ID."""
    spent = {s["inven_sn"]: n for s, n in inputs}
    inventory = player["inventory"]
    size = len(inventory)
    first_stack = {}
    for slot in inventory:
        left = slot["item_count"] - spent.get(slot["inven_sn"], 0)
        if not left:
            size -= 1
        elif slot["item_index"] in outputs and not slot.get("item_state"):
            space = _item_stack_limit(slot["item_index"]) - left
            if space > 0:
                first_stack.setdefault(slot["item_index"], space)
    for idx, amount in outputs.items():
        if amount <= 0 or amount > first_stack.get(idx, _item_stack_limit(idx)):
            return 304  # split stacks cannot be represented by a single result
        if idx not in first_stack:
            size += 1
    return 324 if size > max(len(inventory), player["inven_index"]) else 0


def _consume_materials(udid, materials):
    updated = []
    for slot, count in materials:
        sn, idx = slot["inven_sn"], slot["item_index"]
        result = db.consume_inventory_slot(udid, sn, count)
        if not result:
            raise ValueError("Validated material no longer available")
        updated.append(_build_itemdata(sn, idx, item_type_num_for_index(idx), result["remaining"]))
    return updated


def _socket_state(slot):
    """The isfree flag records a built-in socket, regardless of its contents."""
    info = _item_master(slot["item_index"]) if slot else None
    # The Imbue panel displays max(owned sockets, unlock limit). Rings,
    # bracelets and necklaces may have native sockets but no paid unlocks.
    # Both purchase handlers still check LimitShardSlot before charging.
    if (not info or info["Category"] not in ("Weapon", "Armor", "Accessory")
            or not (info["LimitShardSlot"] or info["MinShardSlot"] or info["MaxShardSlot"])):
        return None, [], 0
    _ensure_sockets(slot, info["MinShardSlot"])
    sockets = slot["items_socket"]
    paid = sum(not s.get("isfree", True) for s in sockets)
    return info, sockets, paid


def _ensure_sockets(slot: Dict[str, Any], upto_count: int) -> None:
    sockets = slot.get("items_socket")
    if not isinstance(sockets, list):
        sockets = []
    cur = len(sockets)
    for i in range(cur, max(cur, upto_count)):
        sockets.append({"socket_arr": i + 1, "socket_index": 0, "isfree": True})
    slot["items_socket"] = sockets


def _rng_like(n: int) -> int:
    n = (n ^ 0x9E3779B9) & 0xFFFFFFFF
    n = (n * 2654435761) & 0xFFFFFFFF
    return n

def _skill_rolls(item_index: int, inven_sn, count: int = 3, *,
                 existing=(), lock_mask=None, legacy_accessory=False) -> List[Dict[str, int]]:
    # A read-only inventory refresh must not reroll an unsaved skill.
    # Paid reforges change the supplied serial seed and save the result.
    rng = random.Random(f"{item_index}/{inven_sn}")
    info = _item_master(item_index) or {}
    pool = list(_previous_accessory_pool(info) if legacy_accessory else _skill_pool_for_info(info))
    if not pool:
        pool = [int(v) for v in _GENERIC_SKILL_POOL]
    if not pool:
        pool = [0]

    try:
        grade = int(info.get("Grade", 0) or 0)
    except Exception:
        grade = 0
    try:
        random_idx = int(info.get("RandomSkillIndex", 0) or 0)
    except Exception:
        random_idx = 0

    if random_idx >= 20740 or grade >= 30:
        min_point, max_point = 4, 5
    elif random_idx >= 20600 or grade >= 25:
        min_point, max_point = 3, 5
    elif random_idx >= 20500 or grade >= 20:
        min_point, max_point = 3, 4
    elif grade >= 10:
        min_point, max_point = 2, 3
    elif grade >= 5:
        min_point, max_point = 1, 3
    else:
        min_point, max_point = 1, 2

    min_point = max(1, min_point)
    max_point = max(min_point, min(5, max_point))

    if forge_slot.eligible(info):
        return _roll_endgame(info, rng, pool, count, min_point, max_point, existing, lock_mask)

    use_count = max(1, int(count))
    unique_target = min(len(pool), use_count)
    available = list(pool)
    rolls: List[Dict[str, int]] = []
    for idx in range(use_count):
        if idx < unique_target and available:
            choice = available.pop(rng.randrange(len(available)))
        else:
            choice = pool[rng.randrange(len(pool))]
        point = rng.randint(min_point, max_point)
        rolls.append({"skill_index": int(choice), "skill_point": int(point)})
    return rolls


def _roll_endgame(info, rng, pool, count, low, high, existing, lock_mask):
    """With no mask, repair existing lines. An explicit mask is a paid preview."""
    size = min(info["MaxSkillCount"], count)
    pools = [pool] * size
    accessory = info["Category"] == "Accessory"
    if size >= 4 and accessory and info["Rarity"] == "Chaos":
        pools[3] = _CHAOS_UTILITY
    kept = {}
    used = set()
    old = [row if isinstance(row, dict) else {} for row in existing[:size]]
    points = [max(1, min(51, _as_int(row.get("skill_point"), low))) for row in old]
    # On a legacy duplicate, keep the stronger copy on the original stat.
    for i in sorted(range(len(old)), key=points.__getitem__, reverse=True):
        skill = old[i].get("skill_index")
        if lock_mask is not None and not (lock_mask & (1 << i)):
            continue
        # A saved cloak or utility roll can be kept or locked, even if
        # it has since retired. Never include it in a fresh draw.
        retired = accessory and ((i == 3 and info["Rarity"] == "Chaos" and skill == 29)
                                  or (info["TypeName"] == "Cape" and skill in (29, 33, 39)))
        if type(skill) is int and (skill in pools[i] or retired) and skill not in used:
            kept[i] = skill
            used.add(skill)
    rolls = []
    for i in range(size):
        if i in kept:
            skill, point = kept[i], points[i]
        else:
            choices = [n for n in pools[i] if n not in used]
            if i < len(old) and lock_mask is None:
                point = points[i]
                if info["Category"] == "Weapon":
                    # Keep a damage or status investment on its matching channel.
                    former = _as_int(old[i].get("skill_index"), -1)
                    if former in (4, 7, 8, 9, 10, 16, 17, 18, 19):
                        channels = _weapon_channels(info)
                        choices = [n for n in channels if n not in used and (n >= 16) == (former >= 16)] or choices
            else:
                point = rng.randint(low, high)
                if i < len(old):
                    choices = [n for n in choices if n != old[i].get("skill_index")] or choices
            skill = rng.choice(choices)
            used.add(skill)
        rolls.append(dict(skill_index=skill, skill_point=point))
    return rolls

# --------------------------------------------------------------------------------------
# CSV-backed caches: Upgrade params, Buy/Sell price, ItemType resolver
# --------------------------------------------------------------------------------------
_UPG_MTIME = 0.0
_UPG_CACHE: Dict[int, Dict[str, int]] = {}  # idx -> {"cost": UpgradeExp, "next": UpgradeIndex}

def _load_upgrade_params_cache() -> None:
    """Index -> {cost:UpgradeExp, next:UpgradeIndex} for both upgrade chains and stone EXP."""
    global _UPG_MTIME, _UPG_CACHE
    if not os.path.isfile(ITEM_CSV):
        _UPG_CACHE = {}; _UPG_MTIME = 0.0
        return
    try:
        m = os.path.getmtime(ITEM_CSV)
        if m <= _UPG_MTIME and _UPG_CACHE:
            return
        cache: Dict[int, Dict[str, int]] = {}
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                except Exception:
                    continue
                try:
                    cost = int(float((row.get("UpgradeExp") or "0") or 0))
                except Exception:
                    cost = 0
                try:
                    nxt = int(float((row.get("UpgradeIndex") or "0") or 0))
                except Exception:
                    nxt = 0
                cache[idx] = {"cost": max(0, cost), "next": max(0, nxt)}
        _UPG_CACHE = cache
        _UPG_MTIME = m
    except Exception:
        _UPG_CACHE = {}

def _upgrade_cost(idx: int) -> int:
    _load_upgrade_params_cache()
    rec = _UPG_CACHE.get(int(idx))
    return int(rec["cost"]) if rec else 0

def _upgrade_next(idx: int) -> int:
    _load_upgrade_params_cache()
    rec = _UPG_CACHE.get(int(idx))
    return int(rec["next"]) if rec else 0

def _material_exp(idx: int) -> int:
    """
    EXP granted by an upgrade material. Many stones have UpgradeExp>0 in the CSV.
    Example: index 97029 in your dataset has a large UpgradeExp value (stone).
    """
    return _upgrade_cost(idx)

# --------- Sell/Buy price ----------
_PRICE_CACHE: Dict[int, int] = {}
_DISASSEMBLE_MTIME = 0.0
_DISASSEMBLE_CACHE: Dict[int, Dict[str, int]] = {}
def _load_price_csv():
    """Index -> SellPrice"""
    global _PRICE_CACHE
    if not os.path.isfile(ITEM_CSV):
        _PRICE_CACHE = {}
        return
    try:
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cache = {}
            for row in reader:
                try:
                    idx = int(float(row.get("Index","0"))); price = int(float(row.get("SellPrice","0")))
                except Exception:
                    continue
                cache[idx] = max(0, price)
            _PRICE_CACHE = cache
    except Exception:
        _PRICE_CACHE = {}


def _load_disassemble_csv():
    """Cache disassemble rewards/prices from SystemData_Item.csv."""
    global _DISASSEMBLE_CACHE, _DISASSEMBLE_MTIME
    if not os.path.isfile(ITEM_CSV):
        _DISASSEMBLE_CACHE = {}
        _DISASSEMBLE_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(ITEM_CSV)
        if _DISASSEMBLE_CACHE and mtime <= _DISASSEMBLE_MTIME:
            return
        cache: Dict[int, Dict[str, int]] = {}

        def _parse_int(value) -> int:
            if value is None:
                return 0
            text = str(value).strip()
            if not text:
                return 0
            try:
                return int(float(text))
            except Exception:
                return 0

        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                except Exception:
                    continue
                allow = _parse_int(row.get("Disassemble"))
                price = max(0, _parse_int(row.get("DisassemblePrice")))
                reward_idx = _parse_int(row.get("DisassembleFixRewardIndex"))
                reward_amt = max(0, _parse_int(row.get("DisassembleFixRewardAmount")))
                random_idx = _parse_int(row.get("DisassembleRandomRewardIndex"))
                cache[idx] = {
                    "allowed": 1 if allow > 0 else 0,
                    "price": int(price),
                    "reward_idx": int(reward_idx),
                    "reward_amount": int(reward_amt),
                    "random_idx": int(random_idx),
                }
        _DISASSEMBLE_CACHE = cache
        _DISASSEMBLE_MTIME = mtime
    except Exception:
        _DISASSEMBLE_CACHE = {}
        _DISASSEMBLE_MTIME = 0.0


def _disassemble_entry(item_index: int) -> Dict[str, int]:
    _load_disassemble_csv()
    return _DISASSEMBLE_CACHE.get(int(item_index), {})

def _sell_price_one(item_index: int) -> int:
    if not _PRICE_CACHE:
        _load_price_csv()
    if item_index in _PRICE_CACHE:
        return int(_PRICE_CACHE[item_index])
    tail = abs(int(item_index)) % 1000
    return int((tail + 50) * 5)

_BUY_PRICE_CACHE: Dict[int, int] = {}
def _load_buy_price_csv():
    """Index -> BuyPrice (gem) for quick material buys."""
    global _BUY_PRICE_CACHE
    if not os.path.isfile(ITEM_CSV):
        _BUY_PRICE_CACHE = {}
        return
    try:
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cache = {}
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                    price = int(float(row.get("BuyPrice", "0")))
                except Exception:
                    continue
                cache[idx] = max(0, price)
            _BUY_PRICE_CACHE = cache
    except Exception:
        _BUY_PRICE_CACHE = {}

def _buy_price_one(item_index: int) -> int:
    if not _BUY_PRICE_CACHE:
        _load_buy_price_csv()
    return int(_BUY_PRICE_CACHE.get(int(item_index), 0))

# --------- ItemType resolver (NEW) ----------
# Minimal name->number map needed by the client Hone filter.
# Anything with UpgradeExp>0 is treated as WeaponUpgrade (301) as a safe fallback.
_TYPE_MTIME = 0.0
_TYPE_CACHE: Dict[int, int] = {}  # Index -> numeric ItemType

_ITEMTYPE_NAME_TO_NUM = {
    "weaponupgrade": 301,
    "armorupgrade": 302,
    "weapon_upgrade": 301,
    "armor_upgrade": 302,
    "weapon-upgrade": 301,
    "armor-upgrade": 302,
    # Optional generic types (not used by Hone but harmless to keep)
    "weapon": 1, "armor": 2, "accessory": 3, "expendable": 4, "shard": 5,
}

def _load_type_cache() -> None:
    """Build Index -> ItemType code from CSV Type column; fallback by UpgradeExp>0."""
    global _TYPE_MTIME, _TYPE_CACHE
    if not os.path.isfile(ITEM_CSV):
        _TYPE_CACHE = {}; _TYPE_MTIME = 0.0
        return
    try:
        m = os.path.getmtime(ITEM_CSV)
        if m <= _TYPE_MTIME and _TYPE_CACHE:
            return
        cache: Dict[int, int] = {}
        with open(ITEM_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0")))
                except Exception:
                    continue
                typ = (row.get("Type") or row.get("ItemType") or "").strip().lower()
                norm = typ.replace(" ", "").replace("-", "").replace("_", "")
                code = int(_ITEMTYPE_NAME_TO_NUM.get(norm, 0))
                if code == 0:
                    # Fallback: if it grants upgrade EXP, we treat it as a WeaponUpgrade stone.
                    try:
                        up = int(float((row.get("UpgradeExp") or "0") or 0))
                    except Exception:
                        up = 0
                    if up > 0:
                        code = 301
                cache[idx] = code
        _TYPE_CACHE = cache
        _TYPE_MTIME = m
    except Exception:
        _TYPE_CACHE = {}



# --------------------------------------------------------------------------------------
# Leveling helpers
# --------------------------------------------------------------------------------------
MAX_ITEM_LEVEL = 20
XP_PER_LEVEL   = 100

def _add_exp_and_level(slot: Dict[str, Any], exp_gain: int) -> None:
    cur_exp   = int(slot.get("item_exp", 0))
    cur_level = int(slot.get("item_level", 0))
    cur_exp += max(0, int(exp_gain))
    while cur_level < MAX_ITEM_LEVEL and cur_exp >= XP_PER_LEVEL:
        cur_exp  -= XP_PER_LEVEL
        cur_level += 1
    if cur_level >= MAX_ITEM_LEVEL:
        cur_level = MAX_ITEM_LEVEL
        cur_exp   = 0
    slot["item_exp"]   = cur_exp
    slot["item_level"] = cur_level

# ======================================================================================
# Handlers
# ======================================================================================

# Actual handler implementations now live in item_handler_part2 and
# item_handler_part3. They are imported at the end of this module so the
# original import paths keep working.
MAX_SHARD_SOCKETS = 8

def _load_item_bonus_table() -> None:
    """Map Index -> bonus attack/element/abnormal extracted from Unity data."""
    global _ITEM_BONUS_MTIME, _ITEM_BONUS
    path = ITEM_BONUS_CSV
    if not os.path.isfile(path):
        _ITEM_BONUS = {}
        _ITEM_BONUS_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(path)
        if _ITEM_BONUS and mtime <= _ITEM_BONUS_MTIME:
            return
        cache: Dict[int, Dict[str, int]] = {}
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0") or 0))
                except Exception:
                    continue
                try:
                    bonus_attack = int(float(row.get("BonusAttackPower", "0") or 0))
                except Exception:
                    bonus_attack = 0
                try:
                    bonus_element = int(float(row.get("BonusElementPower", "0") or 0))
                except Exception:
                    bonus_element = 0
                try:
                    bonus_abnormal = int(float(row.get("BonusAbnormalPower", "0") or 0))
                except Exception:
                    bonus_abnormal = 0
                cache[idx] = {
                    "bonusattack": bonus_attack,
                    "bonuselement": bonus_element,
                    "bonusabnormal": bonus_abnormal,
                }
        _ITEM_BONUS = cache
        _ITEM_BONUS_MTIME = mtime
    except Exception:
        _ITEM_BONUS = {}
        _ITEM_BONUS_MTIME = 0.0


from .item_handler_part2 import *  # noqa: F401,F403
from .item_handler_part3 import *  # noqa: F401,F403
