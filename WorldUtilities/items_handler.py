"""Compatibility wrapper importing the split item handler modules."""
from . import item_handler as _item_handler_module
from .item_handler import *  # noqa: F401,F403

# Re-export helpers that start with an underscore (not pulled in by *)
_ok_base = _item_handler_module._ok_base


# items_handler.py - Items / crafting / sockets / upgrade / collections / presets handlers
# Drop-in rewrite with a local ItemType resolver (fixes empty Hone list when item_type=0)

from typing import Dict, Any, List, Optional, Tuple
from collections import Counter, OrderedDict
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
INVENTORYDATA_DIR = os.path.join(SCRIPT_DIR, "inventorydata")
ITEM_BONUS_CSV = os.path.join(INVENTORYDATA_DIR, "SystemData_ItemBonus.csv")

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


_WEAPON_SKILL_POOL = _skill_ids(
    "AddAttackPower",
    "AddCriticalRate",
    "AddMoveSpeed",
    "AddGroggyPower",
    "AddPoisonPower",
    "AddExplosionPower",
    "AddForce",
    "AddShootableAttackPower",
)

_WEAPON_SPECIAL_POOL = _skill_ids(
    "AddAttackPower",
    "AddCriticalRate",
    "AddStunPower",
    "AddWeakPower",
    "AddMoveSpeed",
    "AddGroggyPower",
    "AddForce",
    "AddEvadeDistance",
)

_WEAPON_FALSEGOD_POOL = _skill_ids(
    "AddAttackPower",
    "AddCriticalRate",
    "AddMoveSpeed",
    "AddStunPower",
    "AddWeakPower",
    "AddGroggyPower",
    "AddPoisonPower",
    "AddExplosionPower",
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
        return _WEAPON_FALSEGOD_POOL if category == "weapon" else _ARMOR_ADVANCED_POOL

    if category == "weapon":
        if "rifthound" in group or "shade" in group or prefix in {20570, 20580, 20590}:
            return _WEAPON_SPECIAL_POOL
        return _WEAPON_SKILL_POOL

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
                    result_cnt = 0                try:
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

def handle_item_change(udid: str, inven_sn: int, new_item_index: int) -> Dict[str, Any]:
    sn = _as_int(inven_sn)
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        for slot in inv:
            if _as_int(slot.get("inven_sn", 0)) == sn:
                slot["item_index"] = _as_int(new_item_index)
                break
        db._save()
    out = _ok_base()
    out["inven_sn"] = sn
    return out

def handle_item_upgrade(udid: str, inven_sn: int, item_index: int, level_point: int,
                        ugr_stone: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Req_ItemUpgrade (80211) -> Res_ItemUpgrade (80212)
    - Each material contributes its UpgradeExp from CSV (via _material_exp).
    - Consume materials by inven_sn; accumulate EXP; walk item UpgradeIndex chain while pool >= cost.
    - Return leftover EXP in the slot and echo remaining stones as ItemData[].
    """
    total_exp_from_stones = 0
    remain_stone: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        inv = p.get("inventory") or []

        # Consume materials and compute EXP pool contribution
        for mat in (ugr_stone or []):
            msn  = _as_int(mat.get("inven_sn", 0))
            midx = _as_int(mat.get("item_index", 0))
            mtyp = _as_int(mat.get("item_type", 0))
            usec = max(0, _as_int(mat.get("item_count", 0)))

            if usec > 0:
                total_exp_from_stones += _material_exp(midx) * usec
                slot = _find_slot(inv, msn)
                if slot and _as_int(slot.get("item_index", 0)) == midx:
                    new_cnt = max(0, _as_int(slot.get("item_count", 0)) - usec)
                    if new_cnt <= 0:
                        try: inv.remove(slot)
                        except Exception: pass
                        remain_cnt = 0
                    else:
                        slot["item_count"] = new_cnt
                        remain_cnt = new_cnt
                else:
                    remain_cnt = 0
            else:
                slot = _find_slot(inv, msn)
                remain_cnt = _as_int(slot.get("item_count", 0)) if slot and _as_int(slot.get("item_index", 0)) == midx else 0

            remain_stone.append(_build_itemdata(msn, midx, mtyp, remain_cnt))

        # Walk the upgrade chain
        target_slot = _find_slot(inv, _as_int(inven_sn))
        cur_idx = _as_int(target_slot.get("item_index", item_index)) if target_slot else _as_int(item_index)
        pool = max(0, _as_int(level_point, 0)) + max(0, total_exp_from_stones)

        steps = 0
        while True:
            cost = _upgrade_cost(cur_idx)
            nxt  = _upgrade_next(cur_idx)
            if cost <= 0 or nxt <= 0: break
            if pool < cost: break
            pool -= cost
            cur_idx = nxt
            steps += 1
            if steps > 100: break  # safety

        # Persist new index and leftover exp
        if target_slot:
            target_slot["item_index"] = int(cur_idx)
            target_slot.setdefault("item_exp", 0)
            target_slot["item_exp"] = int(pool)
            target_slot.setdefault("item_level", 0)
            target_slot.setdefault("transcendence_exp", 0)
            target_slot.setdefault("transcendence_level", 0)
            target_slot.setdefault("items_socket", [])
            target_slot.setdefault("items_skill", [])
            db._save()

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "remain_stone": remain_stone,
        "upgrade_item": _build_inventorydata(target_slot if 'target_slot' in locals() else None),
    })
    return out

def handle_item_upgrade_exp(udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Req_ItemUpgradeExp (80255) -> Res_ItemUpgradeExp (80256)
    - Convert materials to EXP (25 each), remove them, add EXP to slot, return result_item (ItemData[]).
    """
    total_units = 0
    consumed: List[Dict[str, Any]] = []
    for m in (materials or []):
        cnt = _as_int(m.get("item_count", 0))
        if cnt <= 0: continue
        di = db.consume_item(udid, _as_int(m.get("item_index", 0)), cnt)
        if di:
            consumed.append(di)
            total_units += cnt

    exp_gain = 25 * total_units

    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p.get("inventory", []), inven_sn)
        if slot:
            _add_exp_and_level(slot, exp_gain)
            db._save()
        result_item = ([_build_itemdata(
            _as_int(slot.get("inven_sn", 0)),
            _as_int(slot.get("item_index", 0)),
            0,  # not used by client here
            _as_int(slot.get("item_count", 0)),
        )] if slot else [])

    with db.lock:
        p = db.get_player(udid)
        remain_exp = _as_int(p.get("character_exp", 0))

    out = _ok_base()
    out.update({"remain_exp": int(remain_exp), "result_item": result_item})
    return out

def handle_item_sell(udid: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    gain = 0
    remain: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        by_sn = {int(s.get("inven_sn", 0)): s for s in inv}
        for it in (items or []):
            sn  = _as_int(it.get("inven_sn", 0))
            idx = _as_int(it.get("item_index", 0))
            cnt = _as_int(it.get("item_count", 0))
            if cnt <= 0: continue
            slot = by_sn.get(sn)
            if slot and _as_int(slot.get("item_index", 0)) == idx and _as_int(slot.get("item_count", 0)) >= cnt:
                gain += _sell_price_one(idx) * cnt
                new_cnt = _as_int(slot.get("item_count", 0)) - cnt
                if new_cnt <= 0:
                    try: inv.remove(slot)
                    except Exception: pass
                    by_sn.pop(sn, None)
                else:
                    slot["item_count"] = new_cnt
                    remain.append(_build_itemdata(sn, idx, _as_int(it.get("item_type", 0)), new_cnt))
        db._save()
    cur = db.adjust_currency(udid, gold=gain)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "remain_item": remain})
    return out

def handle_use_consumable(udid: str, use_type: int, trade_type: int) -> Dict[str, Any]:
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_count": 0,
        "return_type": int(use_type),
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
    })
    return out

def handle_item_enchant_reg(udid: str, inven_sn: int, item_index: int,
                            shard_inven_sn: int, shard_item_index: int, shard_slot_num: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, max(1, _as_int(shard_slot_num)+1))
            s = slot["items_socket"][_as_int(shard_slot_num)]
            s["socket_arr"] = _as_int(shard_slot_num)
            s["socket_index"] = _as_int(shard_item_index)
            s["isfree"] = False
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "remain_item": _build_inventorydata(slot if 'slot' in locals() else None),
        "remain_shard": _build_inventorydata(_find_slot(db.get_player(udid)["inventory"], shard_inven_sn)),
    })
    return out

def handle_item_enchant_del(udid: str, inven_sn: int, item_index: int,
                            shard_item_index: int, shard_slot_num: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, max(1, _as_int(shard_slot_num)+1))
            s = slot["items_socket"][_as_int(shard_slot_num)]
            s["socket_arr"] = _as_int(shard_slot_num)
            s["socket_index"] = 0
            s["isfree"] = True
            db._save()
    shard_added = db.add_item(udid, _as_int(shard_item_index), 1, equipped=False)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "remain_item": _build_inventorydata(slot if 'slot' in locals() else None),
        "new_shard": _build_inventorydata(shard_added),
    })
    return out

def handle_recipe_unlocked_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        recipes = p.get("recipes", [])
        if not isinstance(recipes, list):
            recipes = []
            p["recipes"] = recipes
            db._save()
    out = _ok_base()
    out["recipe_indexes"] = list(recipes)
    return out

def handle_recipe_unlock(udid: str, index: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        arr = p.get("recipes", [])
        if not isinstance(arr, list):
            arr = []
            p["recipes"] = arr
        if int(index) not in arr:
            arr.append(int(index))
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"index": int(index), "remain_gem": int(cur.get("gem", 0))})
    return out

def handle_set_inventory_slot(udid: str, buy_type: int, add_count: int) -> Dict[str, Any]:
    add = max(0, int(add_count))
    with db.lock:
        p = db.get_player(udid)
        cur_slots = inventory_slot_normalize(p.get("inven_index", inventory_default_slot_count()))
        new_slots = inventory_slot_apply(cur_slots, add)
        if new_slots != cur_slots or int(p.get("inven_index", 0) or 0) != new_slots:
            p["inven_index"] = new_slots
            db._save()
        else:
            new_slots = cur_slots
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"inven_index": new_slots, "remain_gem": int(cur.get("gem", 0)), "remain_gold": int(cur.get("gold", 0))})
    return out

def handle_inventory_reg_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        reg = p.get("inventory_reg_list", [])
        if not isinstance(reg, list):
            reg = []
            p["inventory_reg_list"] = reg
            db._save()
    out = _ok_base()
    out["inventory_reg_list"] = list(reg)
    return out

def handle_buy_shard_slot(udid: str, inven_sn: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, len(slot.get("items_socket", [])) + 1)
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"remain_gem": int(cur.get("gem", 0)), "item_info": _build_inventorydata(slot if 'slot' in locals() else None)})
    return out

def handle_change_item_skill(udid: str, inven_sn: int) -> Dict[str, Any]:
    slot_snapshot = None
    cost = 0
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            item_idx = _as_int(slot.get("item_index", 0))
            info = _item_master(item_idx) or {}
            price = int(info.get("ReforgingSkillPrice", 0) or 0)
            grade = int(info.get("Grade", 0) or 0)
            cost = max(0, price + price * (grade // 5))
            min_skill = int(info.get("MinSkillCount", 0) or 0)
            max_skill = int(info.get("MaxSkillCount", 0) or 0)
            want_count = max(max_skill, min_skill)
            if want_count <= 0:
                want_count = 3
            slot["items_skill"] = _skill_rolls(item_idx, _as_int(slot.get("inven_sn", 0)), want_count)
            _apply_item_template(slot, info=info)
            db._save()
            slot_snapshot = slot
    cur = db.adjust_currency(udid, gem=-cost) if cost > 0 else db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "item_info": _build_inventorydata(slot_snapshot),
    })
    return out

def _box_reward_index(box_idx: int) -> int:
    pool = [56350, 61350, 66350, 71350, 76350]
    h = _rng_like(int(box_idx))
    return pool[h % len(pool)]

def handle_get_item_in_box(udid: str, inven_sn: int, item_index: int) -> Dict[str, Any]:
    remain_slot_snapshot = None
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        slot = _find_slot(inv, inven_sn)
        if slot and _as_int(slot.get("item_index", 0)) == _as_int(item_index):
            cnt = _as_int(slot.get("item_count", 0)) - 1
            if cnt <= 0:
                try: inv.remove(slot)
                except Exception: pass
                remain_slot_snapshot = {
                    "inven_sn": _as_int(inven_sn), "is_lock": False,
                    "item_index": _as_int(item_index), "item_count": 0, "item_state": 0
                }
            else:
                slot["item_count"] = cnt
                remain_slot_snapshot = slot
            db._save()
        else:
            remain_slot_snapshot = {
                "inven_sn": _as_int(inven_sn), "is_lock": False,
                "item_index": _as_int(item_index), "item_count": 0, "item_state": 0
            }
    reward_idx = _box_reward_index(int(item_index))
    reward = db.add_item(udid, reward_idx, 1, equipped=False)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "get_item": _build_inventorydata(reward),
        "remain_item": _build_inventorydata(remain_slot_snapshot),
    })
    return out

def handle_add_preset_slot(udid: str, add_count: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        cur_cnt = int(p.get("preset_slots", 0))
        new_cnt = cur_cnt + max(0, int(add_count))
        p["preset_slots"] = new_cnt
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "remain_presetslot_count": int(new_cnt)})
    return out

def handle_bonus_reset(udid: str, bonusreset_item: Dict[str, Any], materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    del_list: List[Dict[str, Any]] = []
    for m in (materials or []):
        del_item = db.consume_item(udid, _as_int(m.get("item_index", 0)), _as_int(m.get("item_count", 1)))
        if del_item:
            del_list.append(del_item)
    main_sn = _as_int((bonusreset_item or {}).get("inven_sn", 0))
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], main_sn)
        if slot:
            slot["items_skill"] = []
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "bonusreset_material_result": del_list,
        "bonusreset_item_result": _build_inventorydata(slot if 'slot' in locals() else None),
    })
    return out

# ---- Collections
def handle_collection_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        col = p.get("collections")
        if not isinstance(col, dict):
            col = {"completed": [], "points": 0}
            p["collections"] = col
            db._save()
        completed = list(dict.fromkeys(int(x) for x in col.get("completed", [])))
        points    = int(col.get("points", 0))
    out = _ok_base()
    out.update({"collection_list": completed, "collection_point": points})
    return out

def handle_collection_success(udid: str, index: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        col = p.get("collections")
        if not isinstance(col, dict):
            col = {"completed": [], "points": 0}
            p["collections"] = col
        if int(index) not in col["completed"]:
            col["completed"].append(int(index))
            col["points"] = int(col.get("points", 0)) + 1
        db._save()
        completed = list(dict.fromkeys(int(x) for x in col.get("completed", [])))
        points    = int(col.get("points", 0))
    out = _ok_base()
    out.update({"index": int(index), "collection_point": points, "collection_list": completed})
    return out

# ---- Transcendence (gold / gem variants share logic)
def handle_item_transcendence(udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    consumed: List[Dict[str, Any]] = []
    for m in materials or []:
        del_item = db.consume_item(udid, _as_int(m.get("item_index", 0)), _as_int(m.get("item_count", 1)))
        if del_item:
            consumed.append(del_item)
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            lvl = int(slot.get("transcendence_level", 0)) + 1
            slot["transcendence_level"] = lvl
            slot["transcendence_exp"]   = 0
            db._save()
    cur = db.get_currency(udid)
    invdata = _build_inventorydata(slot if 'slot' in locals() else None)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "transcendence_item": invdata, "upgrade_item": invdata, "del_item": consumed})
    return out

def handle_item_transcendence_gem(udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    consumed: List[Dict[str, Any]] = []
    for m in materials or []:
        del_item = db.consume_item(udid, _as_int(m.get("item_index", 0)), _as_int(m.get("item_count", 1)))
        if del_item:
            consumed.append(del_item)
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            lvl = int(slot.get("transcendence_level", 0)) + 1
            slot["transcendence_level"] = lvl
            slot["transcendence_exp"]   = 0
            db._save()
    cur = db.get_currency(udid)
    invdata = _build_inventorydata(slot if 'slot' in locals() else None)
    out = _ok_base()
    out.update({"remain_gem": int(cur.get("gem", 0)), "transcendence_item": invdata, "upgrade_item": invdata, "del_item": consumed})
    return out

# ---- Limited shard slot (cap)
MAX_SHARD_SOCKETS = 6
def handle_buy_limit_shard_slot(udid: str, inven_sn: int) -> Dict[str, Any]:
    limit_remain = 0
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            cur_cnt = len(slot.get("items_socket", [])) if isinstance(slot.get("items_socket"), list) else 0
            if cur_cnt < MAX_SHARD_SOCKETS:
                _ensure_sockets(slot, cur_cnt + 1)
                cur_cnt += 1
                db._save()
            limit_remain = max(0, MAX_SHARD_SOCKETS - cur_cnt)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "item_info": _build_inventorydata(slot if 'slot' in locals() else None),
        "limit_remain": int(limit_remain)
    })
    return out

# ---- Lock
def handle_item_lock(udid: str, inven_sn: int, is_lock: Optional[int] = None, lock_state: Optional[int] = None) -> Dict[str, Any]:
    new_state = bool(is_lock if is_lock is not None else lock_state if lock_state is not None else 1)
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            slot["is_lock"] = bool(new_state)
            db._save()
    out = _ok_base()
    out.update({"inven_sn": int(inven_sn), "is_lock": bool(new_state)})
    return out

# ---- Preset sets
def handle_item_set_save(udid: str, itemset_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        if not isinstance(itemset_list, list):
            itemset_list = []
        p["item_sets"] = itemset_list
        if "preset_slots" not in p:
            p["preset_slots"] = 0
        db._save()
        presets = int(p.get("preset_slots", 0))
    out = _ok_base()
    out.update({"itemset_list": itemset_list, "presetslot_count": presets})
    return out

# ---- Quick buy by gem
def handle_item_material_buy(udid: str, item_index: int, buy_count: int) -> Dict[str, Any]:
    idx = _as_int(item_index, 0)
    cnt = max(1, _as_int(buy_count, 1))
    unit = _buy_price_one(idx)
    total = unit * cnt
    cur_after = db.adjust_currency(udid, gem=-total) if total > 0 else db.get_currency(udid)
    added = db.add_item(udid, idx, cnt, equipped=False)
    out = _ok_base()
    out.update({
        "remain_gem":  int(cur_after.get("gem", 0)),
        "remain_gold": int(cur_after.get("gold", 0)),
        "itembuy_data": _build_inventorydata(added),
    })
    return out

# ---- Bonus passive upgrade demo
def handle_bonus_passive_upgrade(udid: str, up_type: int, item_main: Dict[str, Any], item_material: List[Dict[str, Any]]) -> Dict[str, Any]:
    main_sn = _as_int((item_main or {}).get("inven_sn", 0))
    target_slot = None
    with db.lock:
        p = db.get_player(udid)
        if main_sn:
            target_slot = _find_slot(p["inventory"], main_sn)
        if not target_slot and item_main:
            want_idx = _as_int(item_main.get("item_index", 0))
            for s in p["inventory"]:
                if _as_int(s.get("item_index", 0)) == want_idx:
                    target_slot = s; break
        if target_slot:
            skills = target_slot.get("items_skill")
            if not isinstance(skills, list) or not skills:
                target_slot["items_skill"] = _skill_rolls(
                    _as_int(target_slot.get("item_index", 0)),
                    _as_int(target_slot.get("inven_sn", 0)),
                    1
                )
            else:
                skills[0]["skill_point"] = int(skills[0].get("skill_point", 1)) + 1
            db._save()

    consumed: List[Dict[str, Any]] = []
    for m in (item_material or []):
        cnt = _as_int(m.get("item_count", 0))
        if cnt <= 0: continue
        di = db.consume_item(udid, _as_int(m.get("item_index", 0)), cnt)
        if di: consumed.append(di)

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "item_result": _build_inventorydata(target_slot if 'target_slot' in locals() else None),
        "item_material": [
            _build_itemdata(_as_int(d.get("inven_sn", 0)),
                            _as_int(d.get("item_index", 0)),
                            _as_int(d.get("item_type", 0)),
                            _as_int(d.get("item_count", 0))) for d in consumed
        ],
    })
    return out

# ---- Disassemble / Compose
def handle_disassemble_item(udid: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    gain = 0
    removed: List[Dict[str, Any]] = []
    awarded_slots: "OrderedDict[int, Dict[str, Any]]" = OrderedDict()
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        by_sn = {int(s.get("inven_sn", 0)): s for s in inv}
        for it in (items or []):
            sn  = _as_int(it.get("inven_sn", 0))
            idx = _as_int(it.get("item_index", 0))
            cnt = _as_int(it.get("item_count", 0))
            if cnt <= 0:
                continue
            slot = by_sn.get(sn)
            if slot and _as_int(slot.get("item_index", 0)) == idx and _as_int(slot.get("item_count", 0)) >= cnt:
                entry = _disassemble_entry(idx)
                if entry and not entry.get("allowed"):
                    continue

                cur_cnt = _as_int(slot.get("item_count", 0))
                new_cnt = cur_cnt - cnt
                if new_cnt <= 0:
                    try:
                        inv.remove(slot)
                    except Exception:
                        pass
                    by_sn.pop(sn, None)
                    remaining = 0
                else:
                    slot["item_count"] = new_cnt
                    remaining = new_cnt

                # Ensure we preserve item_type (resolve if missing)
                slot_type = _as_int(slot.get("item_type", it.get("item_type", 0)))
                if slot_type == 0:
                    slot_type = item_type_num_for_index(idx)

                removed.append(_build_itemdata(sn, idx, slot_type, max(0, remaining)))

                price_each = 0
                reward_idx = 0
                reward_amount = 0
                if entry:
                    price_each = max(0, int(entry.get("price", 0)))
                    reward_idx = int(entry.get("reward_idx", 0) or 0)
                    reward_amount = max(0, int(entry.get("reward_amount", 0)))
                else:
                    price_each = max(0, _sell_price_one(idx) // 2)

                # Handle rewards / price
                if price_each > 0:
                    gain += price_each * cnt

                total_reward = reward_amount * cnt
                if reward_idx > 0 and total_reward > 0:
                    slot = db.add_item(udid, reward_idx, total_reward, equipped=False)
                    if slot:
                        sn_key = _as_int(slot.get("inven_sn", 0))
                        if sn_key <= 0:
                            sn_key = -len(awarded_slots) - 1
                        awarded_slots[sn_key] = slot
        db._save()

    cur = db.adjust_currency(udid, gold=gain) if gain else db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "items_remove": removed,
        "items_get": [_build_inventorydata(s) for s in awarded_slots.values()],
    })
    return out



def handle_compose_item(udid: str,
                        compose_main: Dict[str, Any],
                        compose_sub: List[Dict[str, Any]],
                        compose_material: List[Dict[str, Any]]) -> Dict[str, Any]:

    main_sn = _as_int((compose_main or {}).get("inven_sn", 0))
    base_idx = _as_int((compose_main or {}).get("item_index", 0))
    compose_main_slot: Optional[Dict[str, Any]] = None
    material_out: List[Dict[str, Any]] = []
    sub_out: List[Dict[str, Any]] = []
    result_idx = base_idx
    result_count = 1
    gold_cost = 0
    craft_count = max(1, _as_int((compose_main or {}).get("item_count", 1)))
    craft_total = 1
    result_total = 1
    gold_total = 0

    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]

        compose_main_slot = _find_slot(inv, main_sn) if main_sn else None
        if not compose_main_slot and base_idx:
            for slot in inv:
                if _as_int(slot.get("item_index", 0)) == base_idx:
                    compose_main_slot = slot
                    break

        if compose_main_slot:
            base_idx = _as_int(compose_main_slot.get("item_index", base_idx))

        info = _item_master(base_idx) or {}
        recipe = _recipe_for_item_index(base_idx)
        try:
            result_idx = int(info.get("ComposeResultIndex", result_idx) or result_idx)
        except Exception:
            result_idx = base_idx
        if recipe and (result_idx <= 0 or result_idx == base_idx):
            try:
                result_idx = int(recipe.get("ResultIndex", 0) or 0)
            except Exception:
                result_idx = base_idx
        if result_idx <= 0 or result_idx == base_idx:
            entry = dict(info)
            if not entry:
                entry = {"Index": base_idx, "ComposeIndex": info.get("ComposeIndex", 0)}
            result_idx, _ = _compose_result_from_entry(entry, _ITEM_MASTER)
        if result_idx <= 0 or result_idx == base_idx:
            result_idx = _resolve_compose_result_index(base_idx) if base_idx > 0 else base_idx
        if result_idx <= 0 and base_idx <= 0:
            result_idx = _box_reward_index(0)

        try:
            result_count = max(1, int(info.get("ComposeResultCount", 0) or 0))
        except Exception:
            result_count = 1
        if recipe and result_count <= 0:
            try:
                result_count = max(1, int(recipe.get("ResultCount", 0) or 0))
            except Exception:
                result_count = 1
        try:
            gold_cost = max(0, int(info.get("ComposePrice", 0) or 0))
        except Exception:
            gold_cost = 0
        if recipe and gold_cost <= 0:
            try:
                gold_cost = max(0, int(recipe.get("Price", 0) or 0))
            except Exception:
                gold_cost = 0

        base_stack = _item_stack_limit(base_idx) if base_idx > 0 else 1
        result_stack = _item_stack_limit(result_idx) if result_idx > 0 else 1
        stackable_base = base_stack > 1
        stackable_result = result_stack > 1

        if not stackable_result:
            craft_total = 1
        elif compose_main_slot and not stackable_base:
            craft_total = 1
        else:
            craft_total = max(1, craft_count)

        result_total = max(1, result_count) * craft_total
        gold_total = max(0, gold_cost) * craft_total

        required_counts: Counter[int] = Counter()
        if recipe:
            for mat in recipe.get("Materials", []):
                idx = _as_int((mat or {}).get("Index", 0))
                val = _as_int((mat or {}).get("Value", 0))
                if idx > 0 and val > 0:
                    required_counts[idx] += val * craft_total
        if required_counts:
            provided_counts: Counter[int] = Counter()
            if base_idx > 0:
                provided_counts[base_idx] += craft_total
            for entry in (compose_material or []):
                idx = _as_int(entry.get("item_index", 0))
                cnt = max(0, _as_int(entry.get("item_count", 0)))
                if idx > 0 and cnt > 0:
                    provided_counts[idx] += cnt * craft_total
            for entry in (compose_sub or []):
                idx = _as_int(entry.get("item_index", 0))
                cnt = max(0, _as_int(entry.get("item_count", 0)))
                if idx > 0 and cnt > 0:
                    provided_counts[idx] += cnt
            missing = {
                idx: needed - provided_counts.get(idx, 0)
                for idx, needed in required_counts.items()
                if provided_counts.get(idx, 0) < needed
            }
            if missing:
                out = _ok_base()
                out.update({
                    "error_code": 1,
                    "result": 1,
                    "status": 1,
                    "success": False,
                    "missing_items": [
                        {
                            "item_index": idx,
                            "required_count": needed,
                            "have_count": provided_counts.get(idx, 0),
                        }
                        for idx, needed in sorted(missing.items())
                    ],
                })
                return out

        def _consume_entries(entries: List[Dict[str, Any]], *, per_craft: bool = False) -> List[Dict[str, Any]]:
            result: List[Dict[str, Any]] = []
            multiplier = craft_total if per_craft else 1
            for entry in entries or []:
                sn = _as_int(entry.get("inven_sn", 0))
                idx = _as_int(entry.get("item_index", 0))
                use_cnt = max(0, _as_int(entry.get("item_count", 0))) * multiplier
                slot = _find_slot(inv, sn)
                if not slot and idx > 0:
                    for candidate in inv:
                        if _as_int(candidate.get("item_index", 0)) == idx and _as_int(candidate.get("item_count", 0)) >= use_cnt:
                            slot = candidate
                            sn = _as_int(candidate.get("inven_sn", sn))
                            break
                remain_cnt = 0
                if slot and idx > 0 and _as_int(slot.get("item_index", 0)) == idx:
                    remain_cnt = max(0, _as_int(slot.get("item_count", 0)) - use_cnt)
                    if remain_cnt <= 0:
                        try:
                            inv.remove(slot)
                        except Exception:
                            pass
                        remain_cnt = 0
                    else:
                        slot["item_count"] = remain_cnt
                result.append(
                    _build_itemdata(
                        sn,
                        idx,
                        _as_int(entry.get("item_type", item_type_num_for_index(idx))),
                        remain_cnt,
                    )
                )
            return result

        material_out = _consume_entries(compose_material, per_craft=True)
        sub_out = _consume_entries(compose_sub)

        target_info = _item_master(result_idx) or info
        if compose_main_slot and result_idx > 0:
            final_count = result_total if stackable_result else max(1, result_count)
            compose_main_slot["item_index"] = int(result_idx)
            compose_main_slot["item_count"] = max(1, final_count)
            compose_main_slot["get_item_count"] = int(max(1, final_count))
            compose_main_slot.setdefault("items_skill", list(compose_main_slot.get("items_skill", [])))
            compose_main_slot.setdefault("items_socket", list(compose_main_slot.get("items_socket", [])))
            compose_main_slot.setdefault("item_state", int(compose_main_slot.get("item_state", 0)))
            compose_main_slot.setdefault("is_lock", bool(compose_main_slot.get("is_lock", False)))
            compose_main_slot.setdefault("item_exp", int(compose_main_slot.get("item_exp", 0)))
            compose_main_slot.setdefault("item_level", int(compose_main_slot.get("item_level", 0)))
            compose_main_slot.setdefault("transcendence_level", int(compose_main_slot.get("transcendence_level", 0)))
            compose_main_slot.setdefault("transcendence_exp", int(compose_main_slot.get("transcendence_exp", 0)))
            _apply_item_template(compose_main_slot, info=target_info or None, idx=result_idx)

        db._save()

    cur = db.adjust_currency(udid, gold=-gold_total) if gold_total > 0 else db.get_currency(udid)
    if compose_main_slot:
        main_idx = _as_int(compose_main_slot.get("item_index", result_idx))
        compose_main_out = _build_itemdata(
            _as_int(compose_main_slot.get("inven_sn", main_sn)),
            main_idx,
            item_type_num_for_index(main_idx),
            _as_int(compose_main_slot.get("item_count", result_total)),
        )
        compose_result = _build_inventorydata(compose_main_slot)
    else:
        compose_main_out = _build_itemdata(
            main_sn,
            base_idx,
            item_type_num_for_index(base_idx),
            max(1, craft_total if craft_total else craft_count),
        )
        compose_result = _build_inventorydata(None)

    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "compose_main": compose_main_out,
        "compose_sub": sub_out,
        "compose_material": material_out,
        "compose_result": compose_result,
    })
    return out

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
