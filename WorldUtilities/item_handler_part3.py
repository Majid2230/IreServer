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
    _item_master,
    _item_stack_limit,
    _ok_base,
    _buy_price_one,
    _recipe_for_item_index,
    _resolve_compose_result_index,
    _sell_price_one,
    _skill_rolls,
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
            slot["transcendence_exp"] = 0
            db._save()
    cur = db.get_currency(udid)
    invdata = _build_inventorydata(slot if "slot" in locals() else None)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "transcendence_item": invdata, "upgrade_item": invdata, "del_item": consumed})
    return out


def handle_item_transcendence_gem(
    udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]
) -> Dict[str, Any]:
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
            slot["transcendence_exp"] = 0
            db._save()
    cur = db.get_currency(udid)
    invdata = _build_inventorydata(slot if "slot" in locals() else None)
    out = _ok_base()
    out.update({"remain_gem": int(cur.get("gem", 0)), "transcendence_item": invdata, "upgrade_item": invdata, "del_item": consumed})
    return out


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
    target_slot = None
    with db.lock:
        p = db.get_player(udid)
        if main_sn:
            target_slot = _find_slot(p["inventory"], main_sn)
        if not target_slot and item_main:
            want_idx = _as_int(item_main.get("item_index", 0))
            for s in p["inventory"]:
                if _as_int(s.get("item_index", 0)) == want_idx:
                    target_slot = s
                    break
        if target_slot:
            skills = target_slot.get("items_skill")
            if not isinstance(skills, list) or not skills:
                target_slot["items_skill"] = _skill_rolls(
                    _as_int(target_slot.get("item_index", 0)),
                    _as_int(target_slot.get("inven_sn", 0)),
                    1,
                )
            else:
                skills[0]["skill_point"] = int(skills[0].get("skill_point", 1)) + 1
            db._save()

    consumed: List[Dict[str, Any]] = []
    for m in (item_material or []):
        cnt = _as_int(m.get("item_count", 0))
        if cnt <= 0:
            continue
        di = db.consume_item(udid, _as_int(m.get("item_index", 0)), cnt)
        if di:
            consumed.append(di)

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "item_result": _build_inventorydata(target_slot if "target_slot" in locals() else None),
        "item_material": [
            _build_itemdata(
                _as_int(d.get("inven_sn", 0)),
                _as_int(d.get("item_index", 0)),
                _as_int(d.get("item_type", 0)),
                _as_int(d.get("item_count", 0)),
            )
            for d in consumed
        ],
    })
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


