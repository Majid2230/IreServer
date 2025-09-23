"""Handlers split from item_handler to reduce module size (part 3)."""
from __future__ import annotations

from collections import Counter, OrderedDict
from typing import Any, Dict, List, Optional

from .item_handler import (
    MAX_SHARD_SOCKETS,
    _apply_item_template,
    _as_int,
    _build_inventorydata,
    _build_itemdata,
    _compose_result_from_entry,
    _disassemble_entry,
    _ensure_sockets,
    _find_slot,
    _bonus_upgrade_entry,
    _bonus_upgrade_max_point,
    _item_master,
    _item_stack_limit,
    _ok_base,
    _buy_price_one,
    _recipe_for_item_index,
    _resolve_compose_result_index,
    _sell_price_one,
    _transcendence_entry,

    db,
    item_type_num_for_index,
)
from .item_handler_part2 import _box_reward_index

__all__ = [
    "handle_collection_list",
    "handle_collection_success",
    "handle_item_transcendence",
    "handle_item_transcendence_gem",
    "handle_buy_limit_shard_slot",
    "handle_item_lock",
    "handle_item_set_save",
    "handle_item_material_buy",
    "handle_bonus_passive_upgrade",
    "handle_disassemble_item",
    "handle_compose_item",
]


def handle_collection_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        col = p.get("collections")
        if not isinstance(col, dict):
            col = {"completed": [], "points": 0}
            p["collections"] = col
            db._save()
        completed = list(dict.fromkeys(int(x) for x in col.get("completed", [])))
        points = int(col.get("points", 0))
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
        points = int(col.get("points", 0))
    out = _ok_base()
    out.update({"index": int(index), "collection_point": points, "collection_list": completed})
    return out


def handle_item_transcendence(
    udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]
) -> Dict[str, Any]:
    invdata, mat_resp, remain = _perform_transcendence_common(
        udid, inven_sn, item_index, materials, use_gem=False
    )
    del_items = [
        {
            "inven_sn": _as_int(entry.get("inven_sn", 0)),
            "item_index": _as_int(entry.get("item_index", 0)),
            "item_type": _as_int(
                entry.get("item_type", item_type_num_for_index(entry.get("item_index", 0)))
            ),
            "item_count": _as_int(entry.get("item_count", 0)),
        }
        for entry in mat_resp
    ]

    out = _ok_base()
    out.update(
        {
            "remain_gold": int(remain.get("gold", 0)),
            "item_result": invdata,
            "item_material": mat_resp,
            "transcendence_item": invdata,
            "upgrade_item": invdata,
            "del_item": del_items,
        }
    )
    return out


def handle_item_transcendence_gem(
    udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]
) -> Dict[str, Any]:
    invdata, mat_resp, remain = _perform_transcendence_common(
        udid, inven_sn, item_index, materials, use_gem=True
    )
    del_items = [
        {
            "inven_sn": _as_int(entry.get("inven_sn", 0)),
            "item_index": _as_int(entry.get("item_index", 0)),
            "item_type": _as_int(
                entry.get("item_type", item_type_num_for_index(entry.get("item_index", 0)))
            ),
            "item_count": _as_int(entry.get("item_count", 0)),
        }
        for entry in mat_resp
    ]

    out = _ok_base()
    out.update(
        {
            "remain_gem": int(remain.get("gem", 0)),
            "remain_gold": int(remain.get("gold", 0)),
            "item_result": invdata,
            "item_material": mat_resp,
            "transcendence_item": invdata,
            "upgrade_item": invdata,
            "del_item": del_items,
        }
    )
    return out


def _normalize_transcendence_materials(materials: List[Dict[str, Any]]) -> List[Dict[str, int]]:
    normalized: List[Dict[str, int]] = []
    for entry in materials or []:
        if not isinstance(entry, dict):
            continue
        sn = _as_int(entry.get("inven_sn") or entry.get("slot") or entry.get("uid") or 0)
        idx = _as_int(entry.get("item_index") or entry.get("index") or 0)
        cnt = _as_int(entry.get("item_count") or entry.get("count") or 1)
        if cnt <= 0:
            cnt = 1
        normalized.append({"inven_sn": sn, "item_index": idx, "item_count": cnt})
    return normalized


def _find_material_slot(inv: List[Dict[str, Any]], entry: Dict[str, int], skip_sn: int) -> Optional[Dict[str, Any]]:
    sn = _as_int(entry.get("inven_sn", 0))
    if sn:
        slot = _find_slot(inv, sn)
        if slot and _as_int(slot.get("inven_sn", 0)) != skip_sn:
            return slot
    idx = _as_int(entry.get("item_index", 0))
    if idx:
        for slot in inv:
            if _as_int(slot.get("inven_sn", 0)) == skip_sn:
                continue
            try:
                if int(slot.get("item_index", 0)) == idx:
                    return slot
            except Exception:
                continue
    return None


def _perform_transcendence_common(
    udid: str,
    inven_sn: int,
    item_index: int,
    materials: List[Dict[str, Any]],
    *,
    use_gem: bool,
) -> tuple[Dict[str, Any], List[Dict[str, Any]], Dict[str, int]]:
    normalized = _normalize_transcendence_materials(materials or [])
    material_updates: List[Dict[str, Any]] = []
    remain_currency: Dict[str, int] = {"gold": 0, "gem": 0, "bone": 0, "mileage": 0}
    invdata: Dict[str, Any] = _build_inventorydata(None)

    with db.lock:
        player = db.get_player(udid)
        inventory = player.get("inventory") or []
        currency = player.get("currency") or {}
        if not isinstance(currency, dict):
            currency = {}
            player["currency"] = currency
        currency.setdefault("gold", 0)
        currency.setdefault("gem", 0)
        currency.setdefault("bone", 0)
        currency.setdefault("mileage", 0)

        target_slot = _find_slot(inventory, inven_sn)
        if not target_slot:
            remain_currency = {k: int(currency.get(k, 0)) for k in ("gold", "gem", "bone", "mileage")}
            db._save()
            return invdata, material_updates, remain_currency

        if item_index:
            try:
                target_slot["item_index"] = int(item_index)
            except Exception:
                pass
        _apply_item_template(target_slot)
        info = _item_master(target_slot.get("item_index", item_index)) or {}

        total_exp_float = 0.0
        total_gold_cost = 0
        gem_cost_total = 0

        for entry in normalized:
            slot = _find_material_slot(inventory, entry, inven_sn)
            if not slot:
                continue
            try:
                available = int(slot.get("item_count", 0) or 0)
            except Exception:
                available = 0
            consume = min(max(1, int(entry.get("item_count", 1))), max(0, available))
            if consume <= 0:
                continue

            snapshot = dict(slot)
            _apply_item_template(snapshot)
            mat_info = _item_master(snapshot.get("item_index", 0)) or {}

            base_exp = int(mat_info.get("TranscendenceExp", 0) or 0)
            total_exp_float += float(base_exp * consume)
            total_gold_cost += int(mat_info.get("TranscendenceGold", 0) or 0) * consume

            mat_trans_idx = int(mat_info.get("TranscendenceIndex", 0) or 0)
            if mat_trans_idx > 0:
                mat_level = int(snapshot.get("transcendence_level", 0) or 0)
                table_entry = _transcendence_entry(mat_trans_idx, mat_level)
                if table_entry:
                    total_exp_float += float(table_entry.get("SumExp", 0) or 0) * 0.7 * consume

            remaining = available - consume
            if remaining <= 0:
                try:
                    inventory.remove(slot)
                except Exception:
                    pass
                remaining = 0
            else:
                slot["item_count"] = remaining
                slot["get_item_count"] = remaining

            material_updates.append({
                "inven_sn": int(snapshot.get("inven_sn", 0)),
                "item_index": int(snapshot.get("item_index", 0)),
                "item_count": int(remaining),
                "item_type": int(snapshot.get("item_type", item_type_num_for_index(snapshot.get("item_index", 0)))),
                "item_TranscendenceExp": int(snapshot.get("transcendence_exp", 0)),
            })

        total_exp_gain = int(total_exp_float)
        current_level = int(target_slot.get("transcendence_level", 0) or 0)
        current_exp = int(target_slot.get("transcendence_exp", 0) or 0)
        total_exp_pool = current_exp + total_exp_gain

        trans_idx = int(info.get("TranscendenceIndex", 0) or 0)
        if trans_idx > 0:
            level = current_level
            exp_pool = total_exp_pool
            while True:
                step = _transcendence_entry(trans_idx, level)
                if not step:
                    break
                step_exp = int(step.get("Exp", 0) or 0)
                if step_exp <= 0:
                    exp_pool = 0
                    break
                if exp_pool < step_exp:
                    break
                exp_pool -= step_exp
                gem_cost_total += int(step.get("Gem", 0) or 0)
                level += 1
                next_step = _transcendence_entry(trans_idx, level)
                if next_step and int(next_step.get("Exp", 0) or 0) <= 0:
                    exp_pool = 0
                    break
                if next_step is None:
                    break
            target_slot["transcendence_level"] = level
            target_slot["transcendence_exp"] = max(0, exp_pool)
        else:
            if total_exp_gain > 0:
                target_slot["transcendence_level"] = current_level + 1
                target_slot["transcendence_exp"] = 0

        _apply_item_template(target_slot, info=info)

        if total_gold_cost > 0:
            currency["gold"] = max(0, int(currency.get("gold", 0)) - total_gold_cost)
        if use_gem and gem_cost_total > 0:
            currency["gem"] = max(0, int(currency.get("gem", 0)) - gem_cost_total)

        remain_currency = {k: int(currency.get(k, 0)) for k in ("gold", "gem", "bone", "mileage")}
        invdata = _build_inventorydata(target_slot)
        db._save()

    return invdata, material_updates, remain_currency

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
    out.update({"remain_gem": int(cur.get("gem", 0)), "item_info": _build_inventorydata(slot if "slot" in locals() else None), "limit_remain": int(limit_remain)})
    return out


def handle_item_lock(
    udid: str,
    inven_sn: int,
    is_lock: Optional[int] = None,
    lock_state: Optional[int] = None,
) -> Dict[str, Any]:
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


def handle_item_material_buy(udid: str, item_index: int, buy_count: int) -> Dict[str, Any]:
    idx = _as_int(item_index, 0)
    cnt = max(1, _as_int(buy_count, 1))
    unit = _buy_price_one(idx)
    total = unit * cnt
    cur_after = db.adjust_currency(udid, gem=-total) if total > 0 else db.get_currency(udid)
    added = db.add_item(udid, idx, cnt, equipped=False)
    out = _ok_base()
    out.update({"remain_gem": int(cur_after.get("gem", 0)), "remain_gold": int(cur_after.get("gold", 0)), "itembuy_data": _build_inventorydata(added)})
    return out


def handle_bonus_passive_upgrade(
    udid: str,
    up_type: int,
    item_main: Dict[str, Any],
    item_material: List[Dict[str, Any]],
) -> Dict[str, Any]:
    main_sn = _as_int((item_main or {}).get("inven_sn", 0))
    skill_type = _as_int(up_type, 0)
    target_slot: Optional[Dict[str, Any]] = None
    invdata: Dict[str, Any] = _build_inventorydata(None)
    remain_currency: Dict[str, int] = {"gold": 0, "gem": 0, "bone": 0, "mileage": 0}
    requirements: Counter[int] = Counter()
    did_upgrade = False

    with db.lock:
        player = db.get_player(udid)
        inventory = player.get("inventory") or []
        currency = player.get("currency") or {}
        if not isinstance(currency, dict):
            currency = {}
            player["currency"] = currency
        currency.setdefault("gold", 0)
        currency.setdefault("gem", 0)
        currency.setdefault("bone", 0)
        currency.setdefault("mileage", 0)

        if main_sn:
            target_slot = _find_slot(inventory, main_sn)
        if not target_slot and item_main:
            want_idx = _as_int(item_main.get("item_index", 0))
            if want_idx:
                for slot in inventory:
                    if _as_int(slot.get("item_index", 0)) == want_idx:
                        target_slot = slot
                        break

        if target_slot:
            _apply_item_template(target_slot)
            skills = target_slot.get("items_skill")
            if not isinstance(skills, list):
                skills = []
                target_slot["items_skill"] = skills

            existing_entry: Optional[Dict[str, Any]] = None
            if skill_type:
                for entry in skills:
                    if _as_int(entry.get("skill_index", 0)) == skill_type:
                        existing_entry = entry
                        break
            if not existing_entry and skills:
                existing_entry = skills[0]

            new_entry_needed = False
            if existing_entry is not None:
                skill_entry = existing_entry
            elif skill_type:
                skill_entry = {"skill_index": int(skill_type), "skill_point": 0}
                new_entry_needed = True
            else:
                skill_entry = None

            if skill_entry is not None:
                current_point = max(0, _as_int(skill_entry.get("skill_point", 0)))

                target_point = current_point + 1
                recipe = _bonus_upgrade_entry(target_point)
                max_point = _bonus_upgrade_max_point()
                if recipe and (max_point <= 0 or target_point <= max_point):
                    requirements = Counter()
                    for idx, amount in recipe.get("Materials", []):
                        if idx > 0 and amount > 0:
                            requirements[int(idx)] += int(amount)
                    provided = Counter()
                    for mat in item_material or []:
                        idx = _as_int(mat.get("item_index", 0))
                        cnt = max(0, _as_int(mat.get("item_count", 0)))
                        if idx > 0 and cnt > 0:
                            provided[idx] += cnt
                    has_materials = all(provided.get(idx, 0) >= need for idx, need in requirements.items())
                    gem_cost = max(0, int(recipe.get("Gem", 0)))
                    if has_materials and int(currency.get("gem", 0)) >= gem_cost:
                        currency["gem"] = max(0, int(currency.get("gem", 0)) - gem_cost)
                        if skill_type:
                            skill_entry["skill_index"] = int(skill_type)

                        skill_entry["skill_point"] = target_point
                        if new_entry_needed:
                            skills.append(skill_entry)
                        _apply_item_template(target_slot)
                        did_upgrade = True
            invdata = _build_inventorydata(target_slot)
        remain_currency = {k: int(currency.get(k, 0)) for k in ("gold", "gem", "bone", "mileage")}
        if did_upgrade:
            db._save()

    consumed: List[Dict[str, Any]] = []
    if did_upgrade and requirements:
        remaining = Counter(requirements)
        for mat in item_material or []:
            idx = _as_int(mat.get("item_index", 0))
            cnt = max(0, _as_int(mat.get("item_count", 0)))
            if idx <= 0 or cnt <= 0:
                continue
            needed = remaining.get(idx, 0)
            if needed <= 0:
                continue
            use_cnt = min(cnt, needed)
            if use_cnt <= 0:
                continue
            di = db.consume_item(udid, idx, use_cnt)
            if di:
                consumed.append(di)
            remaining[idx] -= use_cnt

    out = _ok_base()
    out.update(
        {
            "remain_gem": int(remain_currency.get("gem", 0)),
            "item_result": invdata,
            "item_material": [
                _build_itemdata(
                    _as_int(d.get("inven_sn", 0)),
                    _as_int(d.get("item_index", 0)),
                    _as_int(d.get("item_type", item_type_num_for_index(d.get("item_index", 0)))),
                    _as_int(d.get("item_count", 0)),
                )
                for d in consumed
            ],
        }
    )
    return out


def handle_disassemble_item(udid: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    gain = 0
    removed: List[Dict[str, Any]] = []
    awarded_slots: OrderedDict[int, Dict[str, Any]] = OrderedDict()
    for it in (items or []):
        sn = _as_int(it.get("inven_sn", 0))
        idx = _as_int(it.get("item_index", 0))
        cnt = _as_int(it.get("item_count", 0))
        if cnt <= 0:
            continue

        entry = _disassemble_entry(idx)
        if entry and not entry.get("allowed"):
            continue

        removal = db.consume_inventory_slot(udid, sn, cnt)
        if not removal:
            continue

        removed_meta = removal.get("removed") or {}
        if _as_int(removed_meta.get("item_index", idx)) != idx:
            continue

        slot_type = _as_int(removed_meta.get("item_type", it.get("item_type", 0)))
        if slot_type == 0:
            slot_type = item_type_num_for_index(idx)

        remaining = max(0, _as_int(removal.get("remaining", 0)))
        removed.append(_build_itemdata(sn, idx, slot_type, remaining))

        price_each = 0
        reward_idx = 0
        reward_amount = 0
        if entry:
            price_each = max(0, int(entry.get("price", 0)))
            reward_idx = int(entry.get("reward_idx", 0) or 0)
            reward_amount = max(0, int(entry.get("reward_amount", 0)))
        else:
            price_each = max(0, _sell_price_one(idx) // 2)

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

    cur = db.adjust_currency(udid, gold=gain) if gain else db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gold": int(cur.get("gold", 0)),
        "items_remove": removed,
        "items_get": [_build_inventorydata(s) for s in awarded_slots.values()],
    })
    return out


def handle_compose_item(
    udid: str,
    compose_main: Dict[str, Any],
    compose_sub: List[Dict[str, Any]],
    compose_material: List[Dict[str, Any]],
) -> Dict[str, Any]:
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
            result_idx, _ = _compose_result_from_entry(entry, _item_master)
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
                cnt = _as_int(entry.get("item_count", 0))
                if idx <= 0:
                    continue
                if cnt <= 0:
                    cnt = 1
                provided_counts[idx] += cnt
            missing = {
                idx: needed - provided_counts.get(idx, 0)
                for idx, needed in required_counts.items()
                if provided_counts.get(idx, 0) < needed
            }
            if missing:
                out = _ok_base()
                out.update(
                    {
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
                    }
                )
                return out

        def _consume_entries(
            entries: List[Dict[str, Any]],
            *,
            per_craft: bool = False,
            default_count: int = 0,
        ) -> List[Dict[str, Any]]:
            result: List[Dict[str, Any]] = []
            multiplier = craft_total if per_craft else 1
            for entry in entries or []:
                sn = _as_int(entry.get("inven_sn", 0))
                idx = _as_int(entry.get("item_index", 0))
                raw = entry.get("item_count", None)
                if raw is None:
                    cnt = int(default_count)
                else:
                    cnt = _as_int(raw, default_count)
                if cnt <= 0:
                    cnt = int(default_count)
                if cnt <= 0:
                    continue
                use_cnt = cnt * multiplier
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

        material_out = _consume_entries(compose_material, per_craft=True, default_count=0)
        sub_out = _consume_entries(compose_sub, default_count=1)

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
    out.update(
        {
            "remain_gold": int(cur.get("gold", 0)),
            "compose_main": compose_main_out,
            "compose_sub": sub_out,
            "compose_material": material_out,
            "compose_result": compose_result,
        }
    )
    return out


