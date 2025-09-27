"""Handlers split from item_handler to reduce module size (part 2)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .item_handler import (
    _add_exp_and_level,
    _apply_item_template,
    _as_int,
    _build_inventorydata,
    _build_itemdata,
    _entry_inven_sn,
    _ensure_sockets,
    _find_slot,
    _item_master,
    _material_exp,
    _ok_base,
    _rng_like,
    _sell_price_one,
    _skill_rolls,
    _upgrade_cost,
    _upgrade_next,
    item_type_num_for_index,
    roll_box_drop,
    db,
    inventory_default_slot_count,
    inventory_slot_apply,
    inventory_slot_normalize,
)

# Re-exported constants and helpers expected by part3 or callers
__all__ = [
    "handle_item_change",
    "handle_item_upgrade",
    "handle_item_upgrade_exp",
    "handle_item_sell",
    "handle_use_consumable",
    "handle_item_enchant_reg",
    "handle_item_enchant_del",
    "handle_recipe_unlocked_list",
    "handle_recipe_unlock",
    "handle_set_inventory_slot",
    "handle_inventory_reg_list",
    "handle_buy_shard_slot",
    "handle_change_item_skill",
    "handle_get_item_in_box",
    "handle_add_preset_slot",
    "handle_bonus_reset",
    "_box_reward_index",
]


# Handler implementations -----------------------------------------------------

def handle_item_change(udid: str, inven_sn: int, new_item_index: int) -> Dict[str, Any]:
    sn = _as_int(inven_sn)
    updated_slot: Optional[Dict[str, Any]] = None

    with db.lock:
        player = db.get_player(udid)
        inventory = player.get("inventory") or []
        target_slot = _find_slot(inventory, sn)

        if target_slot is not None:
            new_idx = _as_int(new_item_index, target_slot.get("item_index", 0))
            if new_idx > 0:
                target_slot["item_index"] = new_idx
                _apply_item_template(target_slot, idx=new_idx)

            equip_type = int(target_slot.get("item_type", 0) or 0)
            if equip_type == 0 and new_idx > 0:
                equip_type = item_type_num_for_index(new_idx)
                if equip_type:
                    target_slot["item_type"] = equip_type

            # Equip the chosen slot and unequip conflicting gear of the same type.
            target_slot["item_state"] = 1
            if equip_type in (1, 2, 3):  # weapon / armor / accessory buckets
                for other in inventory:
                    if other is target_slot:
                        continue
                    try:
                        if int(other.get("item_state", 0)) != 1:
                            continue
                    except Exception:
                        continue
                    other_type = int(other.get("item_type", 0) or 0)
                    if other_type == 0:
                        other_idx = _as_int(other.get("item_index", 0))
                        if other_idx > 0:
                            other_type = item_type_num_for_index(other_idx)
                            other["item_type"] = other_type
                    if other_type == equip_type:
                        other["item_state"] = 0

            updated_slot = dict(target_slot)
            db._save()

    out = _ok_base()
    out["inven_sn"] = sn
    if updated_slot is not None:
        out["item_result"] = _build_inventorydata(updated_slot)
    return out


def handle_item_upgrade(
    udid: str,
    inven_sn: int,
    item_index: int,
    level_point: int,
    ugr_stone: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Item upgrade handler (Req 80211 / Res 80212)."""
    total_exp_from_stones = 0
    remain_stone: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        inv = p.get("inventory") or []

        for mat in (ugr_stone or []):
            msn = _entry_inven_sn(mat)
            midx = _as_int(mat.get("item_index", 0))
            mtyp = _as_int(mat.get("item_type", 0))
            usec = max(0, _as_int(mat.get("item_count", 0)))

            if usec > 0:
                total_exp_from_stones += _material_exp(midx) * usec
                slot = _find_slot(inv, msn)
                if slot and _as_int(slot.get("item_index", 0)) == midx:
                    new_cnt = max(0, _as_int(slot.get("item_count", 0)) - usec)
                    if new_cnt <= 0:
                        try:
                            inv.remove(slot)
                        except Exception:
                            pass
                        remain_cnt = 0
                    else:
                        slot["item_count"] = new_cnt
                        remain_cnt = new_cnt
                else:
                    remain_cnt = 0
            else:
                slot = _find_slot(inv, msn)
                remain_cnt = (
                    _as_int(slot.get("item_count", 0))
                    if slot and _as_int(slot.get("item_index", 0)) == midx
                    else 0
                )

            remain_stone.append(_build_itemdata(msn, midx, mtyp, remain_cnt))

        target_slot = _find_slot(inv, _as_int(inven_sn))
        cur_idx = (
            _as_int(target_slot.get("item_index", item_index))
            if target_slot
            else _as_int(item_index)
        )
        pool = max(0, _as_int(level_point, 0)) + max(0, total_exp_from_stones)

        steps = 0
        while True:
            cost = _upgrade_cost(cur_idx)
            nxt = _upgrade_next(cur_idx)
            if cost <= 0 or nxt <= 0:
                break
            if pool < cost:
                break
            pool -= cost
            cur_idx = nxt
            steps += 1
            if steps > 100:
                break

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
    out.update(
        {
            "remain_gold": int(cur.get("gold", 0)),
            "remain_stone": remain_stone,
            "upgrade_item": _build_inventorydata(
                target_slot if "target_slot" in locals() else None
            ),
        }
    )
    return out


def handle_item_upgrade_exp(
    udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Upgrade EXP handler (Req 80255 / Res 80256)."""
    total_units = 0
    consumed: List[Dict[str, Any]] = []
    for m in (materials or []):
        cnt = _as_int(m.get("item_count", 0))
        if cnt <= 0:
            continue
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
        result_item = (
            [
                _build_itemdata(
                    _as_int(slot.get("inven_sn", 0)),
                    _as_int(slot.get("item_index", 0)),
                    0,
                    _as_int(slot.get("item_count", 0)),
                )
            ]
            if slot
            else []
        )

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
            sn = _entry_inven_sn(it)
            idx = _as_int(it.get("item_index", 0))
            cnt = _as_int(it.get("item_count", 0))
            if cnt <= 0:
                continue
            slot = by_sn.get(sn)
            if (
                slot
                and _as_int(slot.get("item_index", 0)) == idx
                and _as_int(slot.get("item_count", 0)) >= cnt
            ):
                gain += _sell_price_one(idx) * cnt
                new_cnt = _as_int(slot.get("item_count", 0)) - cnt
                if new_cnt <= 0:
                    try:
                        inv.remove(slot)
                    except Exception:
                        pass
                    by_sn.pop(sn, None)
                else:
                    slot["item_count"] = new_cnt
                    remain.append(
                        _build_itemdata(
                            sn,
                            idx,
                            _as_int(it.get("item_type", 0)),
                            new_cnt,
                        )
                    )
        db._save()
    cur = db.adjust_currency(udid, gold=gain)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "remain_item": remain})
    return out


def handle_use_consumable(udid: str, use_type: int, trade_type: int) -> Dict[str, Any]:
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update(
        {
            "remain_count": 0,
            "return_type": int(use_type),
            "remain_gem": int(cur.get("gem", 0)),
            "remain_gold": int(cur.get("gold", 0)),
        }
    )
    return out


def handle_item_enchant_reg(
    udid: str,
    inven_sn: int,
    item_index: int,
    shard_inven_sn: int,
    shard_item_index: int,
    shard_slot_num: int,
) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, max(1, _as_int(shard_slot_num) + 1))
            s = slot["items_socket"][_as_int(shard_slot_num)]
            s["socket_arr"] = _as_int(shard_slot_num)
            s["socket_index"] = _as_int(shard_item_index)
            s["isfree"] = False
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update(
        {
            "remain_gold": int(cur.get("gold", 0)),
            "remain_item": _build_inventorydata(slot if "slot" in locals() else None),
            "remain_shard": _build_inventorydata(
                _find_slot(db.get_player(udid)["inventory"], shard_inven_sn)
            ),
        }
    )
    return out


def handle_item_enchant_del(
    udid: str,
    inven_sn: int,
    item_index: int,
    shard_item_index: int,
    shard_slot_num: int,
) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        if slot:
            _ensure_sockets(slot, max(1, _as_int(shard_slot_num) + 1))
            s = slot["items_socket"][_as_int(shard_slot_num)]
            s["socket_arr"] = _as_int(shard_slot_num)
            s["socket_index"] = 0
            s["isfree"] = True
            db._save()
    shard_added = db.add_item(udid, _as_int(shard_item_index), 1, equipped=False)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update(
        {
            "remain_gem": int(cur.get("gem", 0)),
            "remain_item": _build_inventorydata(slot if "slot" in locals() else None),
            "new_shard": _build_inventorydata(shard_added),
        }
    )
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
        cur_slots = inventory_slot_normalize(
            p.get("inven_index", inventory_default_slot_count())
        )
        new_slots = inventory_slot_apply(cur_slots, add)
        if new_slots != cur_slots or int(p.get("inven_index", 0) or 0) != new_slots:
            p["inven_index"] = new_slots
            db._save()
        else:
            new_slots = cur_slots
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update(
        {
            "inven_index": new_slots,
            "remain_gem": int(cur.get("gem", 0)),
            "remain_gold": int(cur.get("gold", 0)),
        }
    )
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
    out.update(
        {
            "remain_gem": int(cur.get("gem", 0)),
            "item_info": _build_inventorydata(slot if "slot" in locals() else None),
        }
    )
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
            slot["items_skill"] = _skill_rolls(
                item_idx, _as_int(slot.get("inven_sn", 0)), want_count
            )
            _apply_item_template(slot, info=info)
            db._save()
            slot_snapshot = slot
    cur = db.adjust_currency(udid, gem=-cost) if cost > 0 else db.get_currency(udid)
    out = _ok_base()
    out.update(
        {
            "remain_gem": int(cur.get("gem", 0)),
            "item_info": _build_inventorydata(slot_snapshot),
        }
    )
    return out


def _box_reward_index(box_idx: int) -> int:

    """Compatibility helper returning one rolled item index from a box drop table."""
    items, _ = roll_box_drop(int(box_idx), 1)
    if items:
        idx, _ = items[-1]
        return int(idx)

    pool = [56350, 61350, 66350, 71350, 76350]
    h = _rng_like(int(box_idx))
    return pool[h % len(pool)]


def handle_get_item_in_box(udid: str, inven_sn: int, item_index: int) -> Dict[str, Any]:
    remain_slot_snapshot: Optional[Dict[str, Any]] = None
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        slot = _find_slot(inv, inven_sn)
        if slot and _as_int(slot.get("item_index", 0)) == _as_int(item_index):
            cnt = _as_int(slot.get("item_count", 0)) - 1
            if cnt <= 0:
                try:
                    inv.remove(slot)
                except Exception:
                    pass
                remain_slot_snapshot = {
                    "inven_sn": _as_int(inven_sn),
                    "is_lock": False,
                    "item_index": _as_int(item_index),
                    "item_count": 0,
                    "item_state": 0,
                }
            else:
                slot["item_count"] = cnt
                remain_slot_snapshot = slot
            db._save()
        else:
            remain_slot_snapshot = {
                "inven_sn": _as_int(inven_sn),
                "is_lock": False,
                "item_index": _as_int(item_index),
                "item_count": 0,
                "item_state": 0,
            }
    drop_items, drop_currency = roll_box_drop(int(item_index), 1)
    granted_slots: List[Dict[str, Any]] = []
    for itm_idx, cnt in drop_items:
        slot = db.add_item(udid, int(itm_idx), int(cnt), equipped=False)
        if slot:
            granted_slots.append(slot)

    currency_after = None
    if drop_currency:
        currency_after = db.adjust_currency(
            udid,
            gem=drop_currency.get("gem", 0),
            gold=drop_currency.get("gold", 0),
            bone=drop_currency.get("bone", 0),
            mileage=drop_currency.get("mileage", 0),
        )
    else:
        currency_after = db.get_currency(udid)

    reward_slot = granted_slots[-1] if granted_slots else None
    out = _ok_base()
    out.update(
        {
            "remain_gold": int(currency_after.get("gold", 0)),
            "get_item": _build_inventorydata(reward_slot),
         })
    reward_idx = _box_reward_index(int(item_index))
    reward = db.add_item(udid, reward_idx, 1, equipped=False)
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update(
        {
            "remain_gold": int(cur.get("gold", 0)),
            "get_item": _build_inventorydata(reward),

            "remain_item": _build_inventorydata(remain_slot_snapshot),
        }
    )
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


def handle_bonus_reset(
    udid: str,
    bonusreset_item: Dict[str, Any],
    materials: List[Dict[str, Any]],
) -> Dict[str, Any]:
    del_list: List[Dict[str, Any]] = []
    for m in (materials or []):
        del_item = db.consume_item(
            udid, _as_int(m.get("item_index", 0)), _as_int(m.get("item_count", 1))
        )
        if del_item:
            del_list.append(del_item)
    main_sn = _entry_inven_sn(bonusreset_item)
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], main_sn)
        if slot:
            slot["items_skill"] = []
            db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update(
        {
            "remain_gold": int(cur.get("gold", 0)),
            "bonusreset_material_result": del_list,
            "bonusreset_item_result": _build_inventorydata(
                slot if "slot" in locals() else None
            ),
        }
    )
    return out


