"""Handlers split from item_handler to reduce module size (part 2)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from expansion import field_parcel, forge_slot, salvage
from player_db import _item_stack_limit, inventory_slot_table, inventory_tier_for_capacity, preset_prices

from .item_handler import (
    _add_exp_and_level,
    _apply_item_template,
    _as_int,
    _build_inventorydata,
    _build_itemdata,
    _entry_inven_sn,
    _inventory_output_error,
    _find_slot,
    _item_master,
    _material_exp,
    _ok_base,
    _recipe_table,
    _sell_price_one,
    _skill_rolls,
    _upgrade_cost,
    _upgrade_next,
    item_type_num_for_index,
    roll_box_drop, grant_box_item,
    db,
    _buy_price_one,
    _owned_materials,
    _consume_materials,
    _socket_state,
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
]


# Handler implementations -----------------------------------------------------

def handle_item_change(udid: str, inven_sn: int, new_item_index: int) -> Dict[str, Any]:
    sn = _as_int(inven_sn)
    updated_slot: Optional[Dict[str, Any]] = None

    with db.lock:
        player = db.get_player(udid)
        inventory = player.get("inventory") or []
        target_slot = _find_slot(inventory, sn)

        if target_slot is None or target_slot["item_index"] != new_item_index:
            return {"error_code": 306}
        equip_type = item_type_num_for_index(new_item_index)
        if equip_type not in (*range(7), *range(100, 106), 200, 201, 202):
            return {"error_code": 307}
        # All weapon classes share one position. Armor and accessories use their own slots.
        for other in inventory:
            if other is target_slot or not other.get("item_state"):
                continue
            other_type = item_type_num_for_index(other["item_index"])
            if equip_type == other_type or (0 <= equip_type <= 6 and 0 <= other_type <= 6):
                other["item_state"] = 0
        target_slot.update(item_state=1, item_type=equip_type)
        if equip_type <= 6:
            player["weapon_item_type"] = equip_type
        _apply_item_template(target_slot, idx=new_item_index)
        updated_slot = dict(target_slot)
        db._save()

    out = _ok_base()
    out["inven_sn"] = sn
    if updated_slot is not None:
        out["item_result"] = _build_inventorydata(updated_slot)
    return out


def handle_item_upgrade(udid, inven_sn, item_index, level_point, ugr_stone):
    """Mirror UpgradeConfirm.CheckUpgrade and UpgradeInventoryData.UpgradePrice."""
    with db.lock:
        player = db.get_player(udid)
        inventory = player["inventory"]
        target = _find_slot(inventory, inven_sn)
        if (not target or target.get("forge_offer") or target["item_index"] != item_index
                or target.get("item_exp", 0) != level_point):
            return {"error_code": 306}
        category = (_item_master(item_index) or {}).get("Category")
        expected = {"Weapon": 301, "Armor": 302}.get(category)
        if not expected or not _upgrade_next(item_index):
            return {"error_code": 333}
        materials = _owned_materials(inventory, ugr_stone, exclude_sn=inven_sn)
        if not materials:
            return {"error_code": 306}
        gold, xp = 0, level_point
        for stone, count in materials:
            idx = stone["item_index"]
            if item_type_num_for_index(idx) != expected or _material_exp(idx) <= 0:
                return {"error_code": 307}
            gold += _buy_price_one(idx) * count
            xp += _material_exp(idx) * count
        if player["currency"]["gold"] < gold:
            return {"error_code": 303}
        seen = set()
        while _upgrade_next(item_index) and xp >= _upgrade_cost(item_index):
            if item_index in seen or _upgrade_cost(item_index) <= 0:
                return {"error_code": 301}
            seen.add(item_index)
            xp -= _upgrade_cost(item_index)
            item_index = _upgrade_next(item_index)
            if not _item_master(item_index):
                return {"error_code": 301}
        remain = _consume_materials(udid, materials)
        player["currency"]["gold"] -= gold
        if target["item_index"] != item_index:
            _apply_item_template(target)
            if forge_slot.eligible(_item_master(target["item_index"])):
                forge_slot.bumped(target)
        target.update(item_index=item_index, item_exp=xp if _upgrade_next(item_index) else 0)
        _apply_item_template(target)
        db._save()
        return dict(_ok_base(), remain_gold=player["currency"]["gold"], remain_stone=remain,
                    upgrade_item=_build_inventorydata(target))


def handle_item_upgrade_exp(
    udid: str, inven_sn: int, item_index: int, materials: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Use EXP consumables on the character and return the remaining stack sizes."""
    player = db.get_player(udid)
    result = []
    for item in materials:
        sn, idx, count = _entry_inven_sn(item), int(item["item_index"]), int(item["item_count"])
        slot = _find_slot(player["inventory"], sn)
        if (not slot or slot["item_index"] != idx or slot.get("is_lock") or
                item_type_num_for_index(idx) != 313 or not 0 < count <= slot["item_count"]):
            return {"error_code": 306}
        consumed = db.consume_inventory_slot(udid, sn, count)
        player["character_exp"] += _material_exp(idx) * count
        result.append(_build_itemdata(sn, idx, 313, consumed["remaining"]))
    db._save()
    return dict(_ok_base(), remain_exp=player["character_exp"], result_item=result)


def handle_item_sell(udid: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    gain = 0
    remain: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        by_sn = {int(s.get("inven_sn", 0)): s for s in inv}
        if not items:
            return {"error_code": 306}
        quantities = {}
        for it in items:
            sn = _entry_inven_sn(it)
            idx = _as_int(it.get("item_index", 0))
            cnt = _as_int(it.get("item_count", 0))
            slot = by_sn.get(sn)
            quantities[sn] = quantities.get(sn, 0) + cnt
            if (not slot or slot.get("is_lock") or slot.get("item_state") or slot.get("forge_offer") or cnt <= 0
                    or slot["item_index"] != idx or quantities[sn] > slot["item_count"]):
                return {"error_code": 306}
        # Validate the complete sale before changing any stack.
        for sn, count in quantities.items():
            slot = by_sn[sn]
            idx = slot["item_index"]
            gain += _sell_price_one(idx) * count
            slot["item_count"] -= count
            if slot["item_count"] == 0:
                inv.remove(slot)
            # 80214 is a delta. InventoryMgr.SetItem removes a sold serial
            # only when it receives that serial with an explicit zero count.
            remain.append(_build_itemdata(sn, idx, item_type_num_for_index(idx), slot["item_count"]))
        cur = db.adjust_currency(udid, gold=gain)
    out = _ok_base()
    out.update({"remain_gold": int(cur.get("gold", 0)), "remain_item": remain})
    return out


def handle_use_consumable(udid: str, use_type: int, trade_type: int) -> Dict[str, Any]:
    """Match RevivePopup, BuffSpawner and QuestCompanionSpawner for a live campaign attempt."""
    from QuestsHandlers.quests_handler import quests
    from QuestsHandlers import encounters

    def reject(code):
        return {"error_code": code, "return_type": use_type}

    with db.lock:
        player = db.get_player(udid)
        active = encounters.consumable_attempt(player)
        if not active:
            return reject(9997)
        row = quests.get_exact(active["quest_index"], active["quest_level"])
        if not row:
            return reject(401)

        cur = player["currency"]
        if use_type == 305:
            used = active.get("revives_used", 0)
            potions = active.get("revive_potions", row["revive_potion"])
            if used >= row["revive_limit"]:
                return reject(502)
            # Only the first revive allows a potion or gold. The button selects
            # the potion automatically whenever the quest supplies one.
            if trade_type == -1 and not used and potions > 0:
                potions -= 1
            elif trade_type == 0 and not used and not potions:
                price = _buy_price_one(95000) * ((player["character_level"] + 9) // 10)
                if price <= 0:
                    return reject(301)
                if cur["gold"] < price:
                    return reject(303)
                cur["gold"] -= price
            elif trade_type == 1:
                # QuestRecorder increments DeathCount before the popup appears.
                price = _buy_price_one(95001) * (used + 1)
                if price <= 0:
                    return reject(301)
                if cur["gem"] < price:
                    return reject(302)
                cur["gem"] -= price
            else:
                return reject(9999)
            active.update(revives_used=used + 1, revive_potions=potions)
            encounters.reset_revive_clock(player, row)
            remaining = potions
        elif trade_type == 2 and use_type in (303, 307, 350):
            # BuffSpawner applies the buff locally and checks Bone >= 0.
            # Item 96000 has BuyType=None. Companion and siege prices use Bone.
            price = 0
            if use_type != 303:
                index = 96001 if use_type == 307 else 96006
                if not _item_master(index):
                    return reject(301)
                price = _buy_price_one(index)
            if cur["bone"] < price:
                return reject(317)
            if use_type == 307 and active.get("summon_used"):
                return reject(1010)
            cur["bone"] -= price
            if use_type == 307:
                encounters.paid_summon(player, active)
            remaining = cur["bone"]
        else:
            return reject(9999)
        db._save()
        return dict(_ok_base(), remain_count=remaining, return_type=use_type,
                    remain_gem=cur["gem"], remain_gold=cur["gold"])


def handle_item_enchant_reg(udid, inven_sn, item_index, shard_inven_sn, shard_item_index, shard_slot_num):
    with db.lock:
        player = db.get_player(udid)
        target = _find_slot(player["inventory"], inven_sn)
        shard = _find_slot(player["inventory"], shard_inven_sn)
        if (not target or target["item_index"] != item_index or not shard or shard.get("is_lock")
                or shard["item_index"] != shard_item_index or shard["item_count"] < 1):
            return {"error_code": 306}
        if (_item_master(shard_item_index) or {}).get("Category") != "Shard":
            return {"error_code": 307}
        _, sockets, _ = _socket_state(target)
        if not 1 <= shard_slot_num <= len(sockets):
            return {"error_code": 312}
        socket = sockets[shard_slot_num - 1]
        if socket["socket_index"]:
            return {"error_code": 314}
        price = _buy_price_one(shard_item_index)
        if player["currency"]["gold"] < price:
            return {"error_code": 303}
        remaining = db.consume_inventory_slot(udid, shard_inven_sn, 1)["remaining"]
        player["currency"]["gold"] -= price
        socket["socket_index"] = shard_item_index
        db._save()
        return dict(_ok_base(), remain_gold=player["currency"]["gold"],
                    remain_item=_build_inventorydata(target),
                    remain_shard=_build_inventorydata(dict(shard, item_count=remaining)))


def handle_item_enchant_del(udid, inven_sn, item_index, shard_item_index, shard_slot_num):
    with db.lock:
        player = db.get_player(udid)
        target = _find_slot(player["inventory"], inven_sn)
        if not target or target["item_index"] != item_index:
            return {"error_code": 306}
        _, sockets, _ = _socket_state(target)
        if not 1 <= shard_slot_num <= len(sockets):
            return {"error_code": 312}
        socket = sockets[shard_slot_num - 1]
        if not socket["socket_index"]:
            return {"error_code": 315}
        shard = _item_master(socket["socket_index"])
        if socket["socket_index"] != shard_item_index or not shard or shard["Category"] != "Shard":
            return {"error_code": 306}
        price = shard["Grade"] * 2
        if player["currency"]["gem"] < price:
            return {"error_code": 302}
        error = _inventory_output_error(player, {shard_item_index: 1})
        if error:
            return {"error_code": error}
        socket["socket_index"] = 0
        player["currency"]["gem"] -= price
        returned = db.add_item(udid, shard_item_index, 1)
        return dict(_ok_base(), remain_gem=player["currency"]["gem"], remain_item=_build_inventorydata(target),
                    new_shard=_build_inventorydata(dict(returned, get_item_count=1)))


def _unlocked_recipe_indexes(player):
    # Res_RecipeUnlockedList expects List<int>. Keep legacy save entries intact
    # on reads and recognize numeric strings when checking duplicate purchases.
    saved = player.get("recipes")
    if not isinstance(saved, list):
        return []
    catalog = _recipe_table()
    indexes = (_as_int(value) for value in saved if type(value) in (str, int))
    return list(dict.fromkeys(index for index in indexes if index in catalog))


def handle_recipe_unlocked_list(udid: str) -> Dict[str, Any]:
    with db.lock:
        return dict(_ok_base(), recipe_indexes=_unlocked_recipe_indexes(db.get_player(udid)))


def handle_recipe_unlock(udid: str, index: int) -> Dict[str, Any]:
    with db.lock:
        player = db.get_player(udid)
        recipe = _recipe_table().get(index)
        if not recipe or not any((_item_master(i["item_index"]) or {}).get("ComposeIndex") == index
                                 for i in player["inventory"]):
            return {"error_code": 309}
        if index in _unlocked_recipe_indexes(player):
            return {"error_code": 321}
        price = recipe["UnlockPrice"]
        if player["currency"]["gem"] < price:
            return {"error_code": 302}
        player["currency"]["gem"] -= price
        if not isinstance(player.get("recipes"), list):
            player["recipes"] = []
        player["recipes"].append(index)
        db._save()
        return dict(_ok_base(), index=index, remain_gem=player["currency"]["gem"])


def handle_set_inventory_slot(udid: str, buy_type: int, current_tier: int) -> Dict[str, Any]:
    """Barracks.OnAddSlot sends the current tier and displays that row's prices."""
    with db.lock:
        player = db.get_player(udid)
        tier = inventory_tier_for_capacity(player["inven_index"])
        table = inventory_slot_table()
        if current_tier != tier or buy_type not in (0, 1):
            return {"error_code": 325}
        if tier >= len(table):
            return {"error_code": 324}
        currency = "gold" if buy_type == 0 else "gem"
        price = table[tier - 1][currency + "_price"]
        cur = player["currency"]
        if cur[currency] < price:
            return {"error_code": 303 if buy_type == 0 else 302}
        cur[currency] -= price
        player["inven_index"] = table[tier]["slot_count"]
        db._save()
        return dict(_ok_base(), inven_index=table[tier]["num"], remain_gold=cur["gold"], remain_gem=cur["gem"])


def handle_inventory_reg_list(udid: str) -> Dict[str, Any]:
    # 2.5.1 reserves 80233/80234 in PACKET_ID but defines no packets.
    # WebController fetches the inventory with GetInventoryData (80203).
    return {"error_code": 9999}


def handle_buy_shard_slot(udid: str, inven_sn: int) -> Dict[str, Any]:
    with db.lock:
        player = db.get_player(udid)
        slot = _find_slot(player["inventory"], inven_sn)
        info, sockets, paid = _socket_state(slot)
        if not info:
            return {"error_code": 306}
        if len(sockets) >= info["LimitShardSlot"] or paid >= 3:
            return {"error_code": 313}
        price = info["AddShardSlotPrice"] * (len(sockets) + 1)
        if player["currency"]["gem"] < price:
            return {"error_code": 302}
        player["currency"]["gem"] -= price
        sockets.append(dict(socket_arr=len(sockets) + 1, socket_index=0, isfree=False))
        db._save()
        return dict(_ok_base(), remain_gem=player["currency"]["gem"], item_info=_build_inventorydata(slot))


def handle_change_item_skill(udid: str, inven_sn: int) -> Dict[str, Any]:
    with db.lock:
        player = db.get_player(udid)
        slot = _find_slot(player["inventory"], inven_sn)
        if not slot:
            return {"error_code": 306}
        info = _item_master(slot["item_index"])
        # The temporary test item has fixed bonuses even when unlocked.
        if not info or not info["MaxSkillCount"] or forge_slot.eligible(info):
            return {"error_code": 307}
        cost = info["ReforgingSkillPrice"] * (1 + info["Grade"] // 5)
        if player["currency"]["gem"] < cost:
            return {"error_code": 302}
        player["currency"]["gem"] -= cost
        slot["reforge_count"] = slot.get("reforge_count", 0) + 1
        slot["items_skill"] = _skill_rolls(slot["item_index"], inven_sn + slot["reforge_count"], info["MaxSkillCount"])
        db._save()
        return dict(_ok_base(), remain_gem=player["currency"]["gem"], item_info=_build_inventorydata(slot))


def handle_get_item_in_box(udid: str, inven_sn: int, item_index: int) -> Dict[str, Any]:
    with db.lock:
        player = db.get_player(udid)
        slot = _find_slot(player["inventory"], inven_sn)
        if not slot or slot.get("is_lock") or slot["item_index"] != item_index or slot["item_count"] < 1:
            return {"error_code": 306}
        if item_type_num_for_index(item_index) != 312:
            return {"error_code": 305}
        error = salvage.relic_error(player, item_index)
        if error:
            return {"error_code": error}
        if item_index in salvage.RELICS and slot["item_count"]>1:
            # A stacked chest can require a free slot on either outcome.
            # Reject before rolling so a full bag cannot force a split.
            if len(player["inventory"]) >= player["inven_index"]:
                return {"error_code":324}
        reserved = None
        if item_index in field_parcel.CHESTS:
            record = player.get(field_parcel.STAMP)
            if isinstance(record, dict):
                reserved = record.get(str(item_index))
        if reserved:
            if not isinstance(reserved, list) or reserved[-1] not in field_parcel.CHESTS[item_index]:
                return {"error_code": 305}
            drops, currency = [(reserved[-1], 1)], {}
        else:
            drops, currency = roll_box_drop(item_index, 1, inventory=player["inventory"])
        if len(drops) != 1 or not _item_master(drops[0][0]):
            return {"error_code": 305}
        reward_index, count = drops[0]
        if reward_index==item_index and item_index in salvage.RELICS:
            # Client sets the spent stack to "left" first, then adds both
            # units to the returned serial. A full stack must not split the
            # reward across two serials or the client loses track of one.
            assert count==2 and _item_stack_limit(item_index)>=count
            left=db.consume_inventory_slot(udid,inven_sn,1)["remaining"]
            won=db.add_item(udid,item_index,count,whole_stack=True)
            return dict(_ok_base(),remain_gold=player["currency"]["gold"],
                        get_item=_build_inventorydata(dict(won,get_item_count=count)),
                        remain_item=_build_inventorydata(dict(slot,item_count=left,get_item_count=0)))
        error = _inventory_output_error(player, {reward_index: count}, [(slot, 1)])
        if error:
            return {"error_code": error}
        left = db.consume_inventory_slot(udid, inven_sn, 1)["remaining"]
        reward = grant_box_item(udid, reward_index, count)
        if reserved:
            reserved.pop()
            if not reserved:
                del record[str(item_index)]
            db._save()
        cur = db.adjust_currency(udid, **currency) if currency else player["currency"]
        return dict(_ok_base(), remain_gold=cur["gold"],
                    get_item=_build_inventorydata(dict(reward, get_item_count=count)),
                    remain_item=_build_inventorydata(dict(slot, item_count=left)))


def handle_add_preset_slot(udid: str, current_count: int) -> Dict[str, Any]:
    with db.lock:
        player = db.get_player(udid)
        prices = preset_prices()
        if current_count != player["preset_slots"] or current_count + 1 not in prices:
            return {"error_code": 327}
        price = prices[current_count]
        if player["currency"]["gold"] < price:
            return {"error_code": 303}
        player["currency"]["gold"] -= price
        player["preset_slots"] += 1
        db._save()
        return dict(_ok_base(), remain_gold=player["currency"]["gold"], remain_presetslot_count=player["preset_slots"])


def handle_bonus_reset(udid, bonusreset_item, materials):
    from expansion import honing
    with db.lock:
        player = db.get_player(udid)
        sn = _entry_inven_sn(bonusreset_item)
        target = _find_slot(player["inventory"], sn)
        if not target or target.get("forge_offer") or target["item_index"] != bonusreset_item.get("item_index"):
            return {"error_code": 306}
        info = _item_master(target["item_index"])
        recipe = _recipe_table().get(info["BonusReset"]) if info else None
        if not recipe or info["Category"] != "Weapon" or info["SkillGroup"].startswith("MemoryOf"):
            return {"error_code": 332}
        _apply_item_template(target, info=info)
        costs = honing.cost_options(target, info, recipe)
        if not costs:
            return {"error_code": 332}
        owned = _owned_materials(player["inventory"], materials, exclude_sn=sn)
        if not honing.accepts(costs, owned):
            return {"error_code": 839}
        if player["currency"]["gold"] < recipe["Price"]:
            return {"error_code": 303}
        honing.improve(target, info)
        _apply_item_template(target, info=info)
        remain = _consume_materials(udid, owned)
        player["currency"]["gold"] -= recipe["Price"]
        db._save()
        return dict(_ok_base(), remain_gold=player["currency"]["gold"], bonusreset_material_result=remain,
                    bonusreset_item_result=_build_inventorydata(target))
