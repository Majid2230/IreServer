# items_handler.py - Items / crafting / sockets / upgrade / collections / presets handlers
# Drop-in rewrite with a local ItemType resolver (fixes empty Hone list when item_type=0)

from typing import Dict, Any, List, Optional, Tuple, Set
from collections import defaultdict
import os
import csv
import random


from player_db import (
    db,
    inventory_slot_apply,
    inventory_slot_normalize,
    inventory_default_slot_count,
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
PREMIUM_SHOP_CSV = os.path.join(DB_DIR, "SystemData_PremiumShop.csv")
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

_ACCESSORY_OFFENSE_POOL = _skill_ids(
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

_ACCESSORY_UTILITY_POOL = _skill_ids(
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


def _skill_pool_for_info(info: Optional[Dict[str, Any]]) -> tuple[int, ...]:
    if not info:
        return _GENERIC_SKILL_POOL
    category = (info.get("Category") or "").strip().lower()
    group = (info.get("Group") or "").strip().lower()
    random_idx = int(info.get("RandomSkillIndex", 0) or 0)
    prefix = random_idx // 10 if random_idx else 0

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

    if category == "accessory":
        if "ring" in group:
            return _ACCESSORY_OFFENSE_POOL
        if "necklace" in group:
            return _ACCESSORY_DEFENSE_POOL
        return _ACCESSORY_UTILITY_POOL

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

_RECIPE_MTIME = 0.0
_RECIPE_BY_INDEX: Dict[int, Dict[str, Any]] = {}
_RECIPE_BY_RESULT: Dict[int, Dict[str, Any]] = {}

def _compose_result_from_entry(info: Dict[str, Any], cache: Optional[Dict[int, Dict[str, Any]]] = None) -> Tuple[int, Optional[Dict[str, Any]]]:
    """Determine the compose target index (and recipe if available) for a given item entry."""
    lookup = cache if cache is not None else _ITEM_MASTER
    try:
        base_idx = int(info.get("Index", 0) or 0)
    except Exception:
        base_idx = 0
    try:
        compose_idx = int(info.get("ComposeIndex", 0) or 0)
    except Exception:
        compose_idx = 0
    if base_idx <= 0:
        return base_idx, None

    _load_recipe_table()
    recipe = _RECIPE_BY_INDEX.get(compose_idx) if compose_idx > 0 else None
    if recipe is None and compose_idx > 0:
        recipe = _RECIPE_BY_RESULT.get(compose_idx)
    if recipe is None and base_idx in _RECIPE_BY_INDEX:
        recipe = _RECIPE_BY_INDEX.get(base_idx)
    if recipe is None and base_idx in _RECIPE_BY_RESULT:
        recipe = _RECIPE_BY_RESULT.get(base_idx)
    if recipe is None and compose_idx > 0:
        offset = compose_idx - 500000
        if offset > 0:
            recipe = _RECIPE_BY_INDEX.get(offset) or _RECIPE_BY_RESULT.get(offset)
    if recipe:
        try:
            res_idx = int(recipe.get("ResultIndex", 0) or 0)
        except Exception:
            res_idx = 0
        if res_idx > 0 and res_idx != base_idx:
            return res_idx, recipe

    # Fallback: try ComposeIndex-derived candidates
    if compose_idx > 0:
        offsets = (1, 0, -1, 2, -2)
        for delta in offsets:
            cand = compose_idx - 500000 + delta
            if cand <= 0 or cand == base_idx:
                continue
            if cand in lookup:
                return cand, None
        if compose_idx in lookup and compose_idx != base_idx:
            return compose_idx, None

    # Last resort: scan for nearest higher-grade entry in the same group/name
    base_group = (info.get("Group") or "").strip()
    base_name = (info.get("Name") or "").strip()
    try:
        base_grade = int(info.get("Grade", 0) or 0)
    except Exception:
        base_grade = 0
    best_idx = base_idx
    best_grade = None
    for other in (lookup or {}).values():
        try:
            other_idx = int(other.get("Index", 0) or 0)
        except Exception:
            continue
        if other_idx == base_idx:
            continue
        if (other.get("Group") or "").strip() != base_group:
            continue
        try:
            other_grade = int(other.get("Grade", 0) or 0)
        except Exception:
            other_grade = 0
        if other_grade <= base_grade:
            continue
        other_name = (other.get("Name") or "").strip()
        if base_name and other_name == base_name:
            if best_grade is None or other_grade < best_grade or (
                other_grade == best_grade and other_idx < best_idx
            ):
                best_idx = other_idx
                best_grade = other_grade
            continue
        if best_grade is None or other_grade < best_grade or (
            other_grade == best_grade and other_idx < best_idx
        ):
            best_idx = other_idx
            best_grade = other_grade
    return best_idx, None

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
                    "Group": row.get("Group") or "",
                    "SubGroup": row.get("SubGroup") or "",
                    "Category": category,
                    "TypeName": item_type_name,
                    "Grade": grade,
                    "ComposeIndex": compose_index,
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
        for entry in cache.values():
            result_idx, recipe = _compose_result_from_entry(entry, cache)
            entry["ComposeResultIndex"] = int(result_idx)
            if recipe:
                entry["ComposeResultCount"] = int(recipe.get("ResultCount", 1) or 1)
                entry["ComposePrice"] = int(recipe.get("Price", 0) or 0)
                entry["ComposeMaterials"] = list(recipe.get("Materials", []))
            else:
                entry.setdefault("ComposeResultCount", 1)
                entry.setdefault("ComposePrice", 0)
                entry.setdefault("ComposeMaterials", [])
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

_BOX_PREVIEW_MTIME = 0.0
_BOX_PREVIEW_CACHE: Dict[int, List[int]] = {}
_BOX_PREVIEW_ALIAS: Dict[int, int] = {}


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
                    "SumExp": max(0, int(sum_exp)),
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
                mats: List[Tuple[int, int]] = []
                raw = (row.get("Materials") or "").replace(" ", "")
                if raw:
                    for token in raw.split("|"):
                        if not token or ":" not in token:
                            continue
                        idx_s, amt_s = token.split(":", 1)
                        try:
                            idx = int(float(idx_s or 0))
                            amt = int(float(amt_s or 0))
                        except Exception:
                            continue
                        if idx > 0 and amt > 0:
                            mats.append((idx, amt))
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



def _parse_preview_list(raw: Optional[str]) -> List[int]:
    if not raw:
        return []
    out: List[int] = []
    for tok in raw.replace(" ", "").split(","):
        if not tok:
            continue
        try:
            val = int(float(tok))
        except Exception:
            continue
        if val:
            out.append(val)
    return out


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
            rtype = (entry.get("reward_type") or "").strip().lower()
            amount = _as_int(entry.get("reward_amount"), 0) * qty
            target = _as_int(entry.get("item_index"), 0)
            if amount <= 0:
                amount = qty if rtype in ("item", "box", "package", "") else 0

            if rtype in ("item", "box", "package", ""):
                if target <= 0 or amount <= 0:
                    continue
                sub_items, sub_cur = _expand_package_rewards(target, amount, visited)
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
                sub_items, sub_cur = _expand_package_rewards(target, amount, visited)
                if sub_items:
                    items.extend(sub_items)
                else:
                    items.append((target, amount))
                for cur, val in sub_cur.items():
                    currency[cur] += int(val)
        visited.remove(item_idx)
        return items, dict(currency)

    return [(item_idx, qty)], {}


def expand_package_rewards(idx: int, count: int = 1) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    """Public helper used by other handlers to expand package indices."""
    return _expand_package_rewards(idx, count)


def _load_box_preview_cache() -> None:
    global _BOX_PREVIEW_CACHE, _BOX_PREVIEW_ALIAS, _BOX_PREVIEW_MTIME
    path = PREMIUM_SHOP_CSV
    if not path or not os.path.isfile(path):
        _BOX_PREVIEW_CACHE = {}
        _BOX_PREVIEW_ALIAS = {}
        _BOX_PREVIEW_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(path)
        if _BOX_PREVIEW_CACHE and mtime <= _BOX_PREVIEW_MTIME:
            return
        preview_map: Dict[int, set[int]] = {}
        alias: Dict[int, int] = {}
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                drop_idx = _as_int(row.get("BoxDropIndex"), 0)
                reward_idx = _as_int(row.get("RewardIndex"), 0)
                product_idx = _as_int(row.get("Index"), 0)
                reward_type = (row.get("RewardType") or "").strip().lower()
                preview = _parse_preview_list(row.get("Preview"))
                if preview:
                    for key in (drop_idx, reward_idx, product_idx):
                        if key > 0:
                            preview_map.setdefault(key, set()).update(preview)
                if reward_type == "box" and reward_idx > 0 and drop_idx > 0:
                    alias.setdefault(reward_idx, drop_idx)
                if reward_type == "box" and product_idx > 0 and drop_idx > 0:
                    alias.setdefault(product_idx, drop_idx)
        _BOX_PREVIEW_CACHE = {k: sorted(v) for k, v in preview_map.items() if v}
        _BOX_PREVIEW_ALIAS = alias
        _BOX_PREVIEW_MTIME = mtime
    except Exception:
        _BOX_PREVIEW_CACHE = {}
        _BOX_PREVIEW_ALIAS = {}
        _BOX_PREVIEW_MTIME = 0.0


def _box_preview_pool(idx: int) -> List[int]:
    _load_box_preview_cache()
    pool = _BOX_PREVIEW_CACHE.get(int(idx))
    if pool:
        return list(pool)
    alias = _BOX_PREVIEW_ALIAS.get(int(idx))
    if alias:
        pool = _BOX_PREVIEW_CACHE.get(alias)
        if pool:
            return list(pool)
    return []


def _resolve_box_drop_index(idx: int) -> int:
    entries = _package_entries(idx)
    if entries:
        return int(idx)
    _load_box_preview_cache()
    alias = _BOX_PREVIEW_ALIAS.get(int(idx))
    if alias:
        return alias
    if idx in _BOX_PREVIEW_CACHE:
        return int(idx)
    return int(idx)


def _roll_box_drop_once(drop_idx: int) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    drop_idx = int(drop_idx or 0)
    if drop_idx <= 0:
        return [], {}
    entries = _package_entries(drop_idx)
    if entries:
        choice = _RNG.choice(entries)
        rtype = (choice.get("reward_type") or "").strip().lower()
        amount = max(1, _as_int(choice.get("reward_amount"), 0))
        target = _as_int(choice.get("item_index"), 0)
        if rtype in ("gold", "gem", "bone", "mileage"):
            return [], {rtype: amount}
        if target <= 0:
            return [], {}
        sub_items, sub_cur = _expand_package_rewards(target, amount)
        if sub_items or sub_cur:
            return sub_items, sub_cur
        return [(target, amount)], {}
    pool = _box_preview_pool(drop_idx)
    if pool:
        item_idx = int(_RNG.choice(pool))
        return [(item_idx, 1)], {}
    fallback = [56350, 61350, 66350, 71350, 76350]
    item_idx = fallback[_RNG.randrange(len(fallback))]
    return [(int(item_idx), 1)], {}


def _roll_box_drop(drop_idx: int, count: int = 1) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    total_items: List[Tuple[int, int]] = []
    total_currency: defaultdict[str, int] = defaultdict(int)
    draws = max(1, int(count or 0))
    for _ in range(draws):
        items, currency = _roll_box_drop_once(drop_idx)
        total_items.extend(items)
        for cur, val in currency.items():
            total_currency[cur] += int(val)
    return total_items, dict(total_currency)


def roll_box_drop(drop_idx: int, count: int = 1) -> Tuple[List[Tuple[int, int]], Dict[str, int]]:
    """Public helper for shop/handlers to roll a box drop table."""
    resolved = _resolve_box_drop_index(drop_idx)
    return _roll_box_drop(resolved, count)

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
    slot["bonusattack"] = int(info.get("BonusAttackPower", slot.get("bonusattack", 0)))
    slot["bonuselement"] = int(info.get("BonusElementPower", slot.get("bonuselement", 0)))
    slot["bonusabnormal"] = int(info.get("BonusAbnormalPower", slot.get("bonusabnormal", 0)))

    sockets = list(slot.get("items_socket") or [])
    min_slots = int(info.get("MinShardSlot", 0) or 0)
    limit_slots = int(info.get("LimitShardSlot", 0) or 0)
    if min_slots > 0:
        while len(sockets) < min_slots:
            sockets.append({"socket_arr": len(sockets), "socket_index": 0, "isfree": True})
    if limit_slots > 0 and len(sockets) > limit_slots:
        sockets = sockets[:limit_slots]
    # Ensure socket_arr indexes are consistent
    for idx_socket, sock in enumerate(sockets):
        if isinstance(sock, dict):
            sock["socket_arr"] = idx_socket
            sock.setdefault("socket_index", 0)
            sock.setdefault("isfree", bool(sock.get("isfree", True)))
    slot["items_socket"] = sockets

    # Clamp stored skills to the configured max (do not auto-add to avoid fabricating data)
    skills = list(slot.get("items_skill") or [])
    min_skill = int(info.get("MinSkillCount", 0) or 0)
    max_skill = int(info.get("MaxSkillCount", 0) or 0)
    if max_skill > 0 and len(skills) > max_skill:
        skills = skills[:max_skill]
    if min_skill > 0 and len(skills) < min_skill:
        needed = min_skill - len(skills)
        rolls = _skill_rolls(slot.get("item_index", 0), _as_int(slot.get("inven_sn", 0)), needed)
        skills.extend(rolls)
        if max_skill > 0 and len(skills) > max_skill:
            skills = skills[:max_skill]
    slot["items_skill"] = skills


def _recipe_csv_path() -> Optional[str]:
    for path in RECIPE_CSV_CANDIDATES:
        if path and os.path.isfile(path):
            return path
    return None


def _load_recipe_table() -> None:
    global _RECIPE_MTIME, _RECIPE_BY_INDEX, _RECIPE_BY_RESULT
    recipe_path = _recipe_csv_path()
    if not recipe_path:
        _RECIPE_BY_INDEX = {}
        _RECIPE_BY_RESULT = {}
        _RECIPE_MTIME = 0.0
        return
    try:
        mtime = os.path.getmtime(recipe_path)
        if _RECIPE_BY_INDEX and _RECIPE_BY_RESULT and mtime <= _RECIPE_MTIME:
            return
        by_index: Dict[int, Dict[str, Any]] = {}
        by_result: Dict[int, Dict[str, Any]] = {}
        with open(recipe_path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0") or 0))
                except Exception:
                    continue
                try:
                    result_idx = int(float(row.get("ResultIndex", "0") or 0))
                except Exception:
                    result_idx = 0
                try:
                    result_cnt = int(float(row.get("ResultCount", "0") or 0))
                except Exception:
                    result_cnt = 0
                try:
                    price = int(float(row.get("Price", "0") or 0))
                except Exception:
                    price = 0
                mats: List[Dict[str, int]] = []
                for key_idx, key_val in (("MaterialIndex1", "MaterialValue1"),
                                          ("MaterialIndex2", "MaterialValue2"),
                                          ("MaterialIndex3", "MaterialValue3")):
                    try:
                        mat_idx = int(float(row.get(key_idx, "0") or 0))
                        mat_val = int(float(row.get(key_val, "0") or 0))
                    except Exception:
                        mat_idx = 0
                        mat_val = 0
                    if mat_idx > 0 and mat_val > 0:
                        mats.append({"Index": mat_idx, "Value": mat_val})
                entry = {
                    "Index": idx,
                    "ResultIndex": result_idx,
                    "ResultCount": max(1, result_cnt or 0),
                    "Price": max(0, price),
                    "Materials": mats,
                }
                by_index[idx] = entry
                if result_idx > 0 and result_idx not in by_result:
                    by_result[result_idx] = entry
        _RECIPE_BY_INDEX = by_index
        _RECIPE_BY_RESULT = by_result
        _RECIPE_MTIME = mtime
    except Exception:
        _RECIPE_BY_INDEX = {}
        _RECIPE_BY_RESULT = {}
        _RECIPE_MTIME = 0.0


def _recipe_for_item_index(item_idx: int) -> Optional[Dict[str, Any]]:
    _load_recipe_table()
    idx = int(item_idx)
    if idx <= 0:
        return None
    info = _item_master(idx) or {}
    compose_idx = int(info.get("ComposeIndex", 0) or 0)
    if compose_idx and compose_idx in _RECIPE_BY_INDEX:
        return _RECIPE_BY_INDEX[compose_idx]
    if idx in _RECIPE_BY_INDEX:
        return _RECIPE_BY_INDEX[idx]
    if idx in _RECIPE_BY_RESULT:
        return _RECIPE_BY_RESULT[idx]
    return None


_COMPOSE_OFFSETS = (
    1, 2, 3, 4, 5, 7, 8, 9, 10, 15, 20, 25, 30, 50, 70, 90, 100,
    1000, 10000, 50000, 100000, 200000, 300000, 400000, 500000, 600000,
    700000, 800000
)


def _resolve_compose_result_index(base_index: int) -> int:
    """Best-effort guess for the crafted item index based on CSV metadata."""
    base = _item_master(base_index)
    if not base:
        return int(base_index)
    base_name = (base.get("Name") or "").strip()
    base_group = (base.get("Group") or "").strip()
    base_grade = int(base.get("Grade", 0) or 0)

    # Prefer the lowest higher-grade entry in the same group.
    candidate_idx = None
    candidate_grade = None
    for other in _ITEM_MASTER.values():
        if not other:
            continue
        if (other.get("Group") or "").strip() != base_group:
            continue
        try:
            other_grade = int(other.get("Grade", 0) or 0)
        except Exception:
            other_grade = 0
        if other_grade <= base_grade:
            continue
        idx = int(other.get("Index", 0) or 0)
        if idx == base_index:
            continue
        if candidate_idx is None or other_grade < candidate_grade or (
            other_grade == candidate_grade and idx < candidate_idx
        ):
            candidate_idx = idx
            candidate_grade = other_grade
    if candidate_idx:
        return candidate_idx

    for off in _COMPOSE_OFFSETS:
        cand_idx = int(base_index) + int(off)
        cand = _item_master(cand_idx)
        if not cand:
            continue
        cand_name = (cand.get("Name") or "").strip()
        cand_group = (cand.get("Group") or "").strip()
        cand_grade = int(cand.get("Grade", 0) or 0)
        if base_name and cand_name == base_name:
            return cand_idx
        if cand_group and base_group and cand_group == base_group and cand_grade >= base_grade:
            return cand_idx
    return int(base_index)
# --------------------------------------------------------------------------------------
# OK envelope / helpers
# --------------------------------------------------------------------------------------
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

            # 3) Fuzzy match: any field mentioning inventory slot semantics
            for norm_key, value in lowered.items():
                if not isinstance(norm_key, str):
                    continue
                if ("inven" in norm_key) or ("inventory" in norm_key) or ("slot" in norm_key):
                    hit = _coerce(value)
                    if hit is not None:
                        return hit
                elif norm_key.endswith("sn") or norm_key.endswith("uid"):
                    hit = _coerce(value)
                    if hit is not None:
                        return hit

            # 4) Nested payloads: recurse into child dict/list values
            for value in obj.values():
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

def _ensure_sockets(slot: Dict[str, Any], upto_count: int) -> None:
    sockets = slot.get("items_socket")
    if not isinstance(sockets, list):
        sockets = []
    cur = len(sockets)
    for i in range(cur, max(cur, upto_count)):
        sockets.append({"socket_arr": i, "socket_index": 0, "isfree": True})
    slot["items_socket"] = sockets


def _rng_like(n: int) -> int:
    n = (n ^ 0x9E3779B9) & 0xFFFFFFFF
    n = (n * 2654435761) & 0xFFFFFFFF
    return n

def _skill_rolls(item_index: int, inven_sn: int, count: int = 3) -> List[Dict[str, int]]:
    info = _item_master(item_index) or {}
    pool = [int(v) for v in _skill_pool_for_info(info)]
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

    use_count = max(1, int(count))
    unique_target = min(len(pool), use_count)
    available = list(pool)
    rolls: List[Dict[str, int]] = []
    for idx in range(use_count):
        if idx < unique_target and available:
            choice = available.pop(_RNG.randrange(len(available)))
        else:
            choice = pool[_RNG.randrange(len(pool))]
        point = _RNG.randint(min_point, max_point)
        rolls.append({"skill_index": int(choice), "skill_point": int(point)})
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
MAX_SHARD_SOCKETS = 6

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
