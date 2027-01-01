"""Collection, crafting, preset and advanced equipment requests."""
from collections import Counter
from expansion import forge_slot, gear, salvage, workshop

from .item_handler import (
    _apply_item_template, _as_int, _bonus_upgrade_entry, _build_inventorydata,
    _build_itemdata, _buy_price_one, _collection_table, _consume_materials,
    _disassemble_entry, _entry_inven_sn, _find_slot, _item_master, _item_stack_limit,
    _inventory_output_error, _ok_base, _owned_materials, _recipe_table, _socket_state, _transcendence_entry,
    db, item_type_num_for_index,
)


def _collection_levels(collections):
    levels = Counter()
    entries = collections.get("entries") if isinstance(collections, dict) else None
    if not isinstance(entries, list):
        return levels
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        fields = tuple(entry.get(k) for k in ("collect_index", "collect_type", "collect_grade"))
        if all(type(n) is int for n in fields) and fields in _collection_table():
            index, kind, grade = fields
            levels[index, kind] = max(levels[index, kind], grade)
    return levels


def _collection_entries(levels):
    return [{"collect_index": i, "collect_type": kind, "collect_grade": grade}
            for (i, kind), grade in sorted(levels.items())]


def _collection_buff(points):
    # CollectBooksMgr awards a tier every 50 grades. BMNet.SkillType
    # Collect1..Collect13 are permanent and replace the previous tier.
    tier = min(workshop.CODEX_MAX, points // 50)
    return {"type": 299 + tier, "remain_sec": -1} if tier else None


def collection_buff(player):
    # Derive from claimed grades so existing books work on the next refresh.
    levels = _collection_levels(player.get("collections"))
    return _collection_buff(sum(levels.values()))


def handle_collection_list(udid):
    with db.lock:
        levels = _collection_levels(db.get_player(udid).get("collections", {}))
        out = _ok_base()
        for kind, name in enumerate(("weapon_data", "armor_data", "accessory_data"), 1):
            out[name] = [e for e in _collection_entries(levels) if e["collect_type"] == kind]
        return out


def handle_collection_success(udid, index, kind, grade):
    row = _collection_table().get((index, kind, grade))
    if not row:
        return {"error_code": 9995}
    with db.lock:
        player = db.get_player(udid)
        book = player.get("collections", {})
        levels = _collection_levels(book)
        if grade != levels[index, kind] + 1:
            return {"error_code": 9999}
        groups = {}
        # The unique starter cape has no replacement drop. Count the
        # recorded grant even after a sale. Never put it back in the bag.
        if (index == 741209 and kind == 3 and grade == 1
                and (25000 in (player.get("starter_bundle") or ())
                     or (not player.get("starter_bundle") and player.get("flags", {}).get("starter_granted")))):
            groups["Classic_25000"] = 0
        for slot in player["inventory"]:
            info = _item_master(slot["item_index"])
            if info and info["Grade"] >= row["InfoGrade"] and slot["item_count"] > 0:
                key = info["Group"]
                groups[key] = max(groups.get(key, 0), workshop.PREMIUM.get(info["Rarity"], 0))
        if not row["CollectItemGroup"] or not groups.keys() >= set(row["CollectItemGroup"]):
            return {"error_code": 839}
        previous = _collection_buff(sum(levels.values()))
        levels[index, kind] = grade
        book["entries"] = _collection_entries(levels)
        if index not in book.setdefault("completed", []):
            book["completed"].append(index)
        book["points"] = sum(levels.values())
        current = _collection_buff(book["points"])
        player["collections"] = book
        premium = min(groups[k] for k in row["CollectItemGroup"])
        player["currency"]["gem"] += row["GemAmount"] + premium
        db._save()
        return dict(_ok_base(), remain_gem=player["currency"]["gem"],
                    get_character_buff=current if current != previous else {"type": 0, "remain_sec": 0})


def handle_item_transcendence(udid, inven_sn, item_index, materials):
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        info = _item_master(item_index)
        owned = _owned_materials(p["inventory"], materials, exclude_sn=inven_sn)
        if not slot or slot["item_index"] != item_index or not info or not owned or len(owned) > 10:
            return {"error_code": 306}
        index = info["TranscendenceIndex"]
        level = slot.get("transcendence_level", 0)
        step = _transcendence_entry(index, level)
        if info["Grade"] < 16 or not step or not step["Exp"]:
            return {"error_code": 306}
        cost = tenths = 0
        for source, count in owned:
            mat = _item_master(source["item_index"])
            if (not mat or mat["Category"] != info["Category"] or mat["Grade"] < 11
                    or mat["SkillGroup"].startswith("MemoryOf")
                    or not mat["TranscendenceExp"] or count != 1):
                return {"error_code": 306}
            cost += mat["TranscendenceGold"]
            # The catalog already includes the rank multiplier, applied only
            # to the sacrifice itself. Recover earned progress exactly once.
            tenths += mat["TranscendenceExp"] * 10
            track = mat["TranscendenceIndex"]
            plus = source.get("transcendence_level", 0)
            partial = source.get("transcendence_exp", 0)
            if type(plus) is not int or plus < 0 or type(partial) is not int or partial < 0:
                return {"error_code": 306}
            if track:
                prior = _transcendence_entry(track, plus)
                if not prior or partial >= max(1, prior["Exp"]):
                    return {"error_code": 306}
                tenths += 9 * (prior["SumExp"] + partial)
            elif plus or partial:
                return {"error_code": 306}
        if p["currency"]["gold"] < cost:
            return {"error_code": 303}
        exp = slot.get("transcendence_exp", 0) + tenths // 10
        while step["Exp"] and exp >= step["Exp"]:
            exp -= step["Exp"]
            level += 1
            step = _transcendence_entry(index, level)
            if step is None:
                return {"error_code": 306}
        updates = _consume_materials(udid, owned)
        for update, (source, _) in zip(updates, owned):
            update["item_TranscendenceExp"] = source.get("transcendence_exp", 0)
        slot.update(transcendence_level=level, transcendence_exp=exp if step["Exp"] else 0)
        p["currency"]["gold"] -= cost
        db._save()
        return dict(_ok_base(), remain_gold=p["currency"]["gold"],
                    item_result=_build_inventorydata(slot), item_material=updates)


def handle_item_transcendence_gem(udid, inven_sn, item_index, materials):
    # This client defines no request or response fields for the unused gem route.
    return {"error_code": 9999}


def handle_buy_limit_shard_slot(udid, inven_sn):
    with db.lock:
        p = db.get_player(udid)
        slot = _find_slot(p["inventory"], inven_sn)
        info, sockets, paid = _socket_state(slot)
        remaining = {3: 10, 4: 30, 5: 50, 6: 75, 7: 100}.get(paid)
        if not info or not remaining or len(sockets) >= info["LimitShardSlot"]:
            return {"error_code": 313}
        materials = []
        for mat in p["inventory"]:
            if mat["item_index"] != 97203 or mat.get("is_lock") or mat.get("item_state"):
                continue
            take = min(remaining, mat["item_count"])
            materials.append((mat, take))
            remaining -= take
            if not remaining:
                break
        if remaining:
            return {"error_code": 334}
        updates = _consume_materials(udid, materials)
        sockets.append(dict(socket_arr=len(sockets) + 1, socket_index=0, isfree=False))
        db._save()
        return dict(_ok_base(), item_info=_build_inventorydata(slot), item_material=updates)


def handle_item_lock(udid, inven_sn, is_lock=None, lock_state=None):
    with db.lock:
        slot = _find_slot(db.get_player(udid)["inventory"], inven_sn)
        if not slot:
            return {"error_code": 306}
        slot["is_lock"] = bool(is_lock if is_lock is not None else lock_state)
        db._save()
        return dict(_ok_base(), inven_sn=inven_sn, is_lock=slot["is_lock"])


_SET_TYPES = {"weapon": range(7), "head": (100,), "upper": (101,), "lower": (102,),
              "gloves": (103,), "boots": (104,), "cape": (105,), "necklace": (200,),
              "ring": (201,), "bracelet": (202,)}


def handle_item_set_save(udid, itemset_list):
    with db.lock:
        p = db.get_player(udid)
        sets, numbers, serials = [], set(), set()
        if not isinstance(itemset_list, list):
            return {"error_code": 327}
        for entry in itemset_list:
            number, serial = _as_int(entry.get("set_num"), -1), _as_int(entry.get("set_sn"), 0)
            if (number in numbers or serial in serials or not 0 <= number < p["preset_slots"]
                    or serial <= 0):
                return {"error_code": 327}
            numbers.add(number)
            serials.add(serial)
            result = dict(set_num=number, set_sn=serial, set_name=str(entry.get("set_name") or ""))
            for key, valid_types in _SET_TYPES.items():
                sn = _as_int(entry.get(key))
                if sn:
                    slot = _find_slot(p["inventory"], sn)
                    if not slot or item_type_num_for_index(slot["item_index"]) not in valid_types:
                        return {"error_code": 306}
                result[key] = sn
            sets.append(result)
        p["item_sets"] = sets
        db._save()
        return dict(_ok_base(), itemset_list=sets, presetslot_count=p["preset_slots"])


def handle_item_material_buy(udid, item_index, buy_count):
    info = _item_master(item_index)
    if (not info or info["TypeName"] != "Material" or info["BuyType"] not in ("Gem", "Gold")
            or not 0 < buy_count <= _item_stack_limit(item_index)):
        return {"error_code": 306}
    price = _buy_price_one(item_index) * buy_count
    if price <= 0:
        return {"error_code": 306}
    with db.lock:
        player = db.get_player(udid)
        error = _inventory_output_error(player, {item_index: buy_count})
        if error:
            return {"error_code": error}
        balance = player["currency"]
        currency = info["BuyType"].lower()
        if balance[currency] < price:
            return {"error_code": 302 if currency == "gem" else 303}
        balance[currency] -= price
        result = _build_inventorydata(db.add_item(udid, item_index, buy_count))
        result["get_item_count"] = buy_count
        return dict(_ok_base(), remain_gem=balance["gem"], remain_gold=balance["gold"], itembuy_data=result)


def _counts(owned):
    totals = Counter()
    for slot, count in owned:
        totals[slot["item_index"]] += count
    return totals


def handle_bonus_passive_upgrade(udid, up_type, item_main, item_material):
    with db.lock:
        p = db.get_player(udid)
        sn = _entry_inven_sn(item_main)
        slot = _find_slot(p["inventory"], sn)
        if not slot or slot.get("forge_offer") or slot["item_index"] != item_main.get("item_index"):
            return {"error_code": 306}
        _apply_item_template(slot)
        skill = next((s for s in slot["items_skill"] if s["skill_index"] == up_type), None)
        recipe = _bonus_upgrade_entry(skill["skill_point"]) if skill else None
        if not recipe:
            return {"error_code": 306}
        owned = _owned_materials(p["inventory"], item_material, exclude_sn=sn)
        if not owned or _counts(owned) != Counter(dict(recipe["Materials"])):
            return {"error_code": 839}
        if p["currency"]["gem"] < recipe["Gem"]:
            return {"error_code": 302}
        updates = _consume_materials(udid, owned)
        p["currency"]["gem"] -= recipe["Gem"]
        # 1..5 are native rolls. Retain old saves in raw skill units.
        # The last recipe is for point 50 and grants point 51.
        skill["skill_point"] = min(51, skill["skill_point"] + 5)
        if forge_slot.eligible(_item_master(slot["item_index"])):
            forge_slot.bumped(slot)
        db._save()
        return dict(_ok_base(), remain_gem=p["currency"]["gem"],
                    item_result=_build_inventorydata(slot), item_material=updates)


def handle_disassemble_item(udid, items):
    with db.lock:
        p = db.get_player(udid)
        owned = _owned_materials(p["inventory"], items)
        if not owned:
            return {"error_code": 306}
        cost, rewards = 0, Counter()
        for source, count in owned:
            row = _disassemble_entry(source["item_index"])
            if not row.get("allowed") or not row["reward_amount"] or not _item_master(row["reward_idx"]):
                return {"error_code": 830}
            cost += row["price"] * count
            rewards[row["reward_idx"]] += row["reward_amount"] * count
            # Grade, category and reward are all from the saved item and catalog.
            item = _item_master(source["item_index"])
            if not item:
                return {"error_code": 830}
            for idx, amount in salvage.extras(row["reward_idx"], item["Category"], item["Grade"]):
                if not _item_master(idx):
                    return {"error_code": 830}
                rewards[idx] += amount * count
        if p["currency"]["gold"] < cost:
            return {"error_code": 303}
        # Disassembly returns a list of slots. Plan using the space freed
        # by the equipment itself, then report each serial's actual gain.
        # A single-slot capacity check rejects e.g. 990 + 20 Memories.
        inv = p["inventory"]
        spent = {slot["inven_sn"]: count for slot, count in owned}
        remaining = sum(slot["item_count"] > spent.get(slot["inven_sn"], 0) for slot in inv)
        available = Counter()
        for slot in inv:
            idx = slot["item_index"]
            left = slot["item_count"] - spent.get(slot["inven_sn"], 0)
            if idx in rewards and left > 0 and not slot.get("item_state"):
                available[idx] += max(0, _item_stack_limit(idx) - left)
        for idx, count in rewards.items():
            limit = _item_stack_limit(idx)
            if count < 1 or count > 10000 or limit < 1:
                return {"error_code": 304}
            remaining += (max(0, count - available[idx]) + limit - 1) // limit
        if remaining > max(len(inv), p["inven_index"]):
            return {"error_code": 324}
        p["currency"]["gold"] -= cost
        updates = _consume_materials(udid, owned)
        granted = []
        for idx, count in rewards.items():
            before = {s["inven_sn"]:s["item_count"] for s in p["inventory"] if s["item_index"] == idx}
            db.add_item(udid, idx, count)
            for slot in p["inventory"]:
                if slot["item_index"] != idx:
                    continue
                delta = slot["item_count"] - before.get(slot["inven_sn"], 0)
                if delta > 0:
                    granted.append(_build_inventorydata(dict(slot, get_item_count=delta)))
        db._save()
        return dict(_ok_base(), remain_gold=p["currency"]["gold"], items_remove=updates, items_get=granted)


def _pooled_payment(inventory, main, quantity, materials, recipe):
    """Unity sends the chosen serial once as target and again for the balance.

    Verify that exact request, then pay only from unlocked matching stacks.
    A single craft can span stacks even when the chosen one holds just one.
    """
    idx = main["item_index"]
    box, cost = salvage.POOLED_RECIPES[idx]
    if (main.get("item_state") or main["item_count"] < 1
            or not isinstance(materials, list) or len(materials) != 1
            or not isinstance(materials[0], dict) or materials[0].get("item_index") != idx
            or materials[0].get("inven_sn") != main["inven_sn"]):
        return 306, []
    if (recipe["ResultIndex"] != box or recipe["ResultCount"] != 1
            or recipe["Materials"] != [{"Index":idx, "Value":cost-1}]
            or materials[0].get("item_count") != cost - 1
            or quantity * cost > _item_stack_limit(idx)):
        return 839, []
    needed = quantity * cost
    payment = []
    seen = set()
    for slot in [main] + [s for s in inventory if s is not main and s["item_index"] == idx]:
        if slot.get("is_lock") or slot.get("item_state") or slot.get("forge_offer") or slot["item_count"] <= 0:
            continue
        if slot["inven_sn"] in seen:
            return 306, []
        seen.add(slot["inven_sn"])
        count = min(needed, slot["item_count"])
        payment.append((slot, count))
        needed -= count
        if not needed:
            return 0, payment
    return 839, []


def handle_compose_item(udid, compose_main, compose_sub, compose_material):
    with db.lock:
        p = db.get_player(udid)
        inv = p["inventory"]
        sn, quantity = _entry_inven_sn(compose_main), _as_int(compose_main.get("item_count"))
        main = _find_slot(inv, sn)
        pooled = main is not None and main["item_index"] in salvage.POOLED_RECIPES
        if (not main or main.get("is_lock") or main.get("forge_offer") or main["item_index"] != compose_main.get("item_index")
                or quantity < 1 or (not pooled and quantity > main["item_count"])):
            return {"error_code": 306}
        info = _item_master(main["item_index"])
        from expansion import forgotten_rewards
        if main["item_index"] in forgotten_rewards.ARMORY:
            return forgotten_rewards.awaken(udid, p, main, info, compose_main, compose_sub, compose_material)
        error = salvage.relic_error(p, main["item_index"])
        if error:
            return {"error_code": error}
        depth = gear.craft_depth(main["item_index"])
        if depth is not None and p.get("exp_depths", {}).get(str(depth), 0) < 1:
            return {"error_code": 309}
        recipe = _recipe_table().get(info["ComposeIndex"]) if info else None
        if not recipe or not info["Compose"] or not _item_master(recipe["ResultIndex"]):
            return {"error_code": 309}
        equipment = info["Category"] in ("Weapon", "Armor", "Accessory")
        if pooled:
            if compose_sub:
                return {"error_code": 836}
            error, mats = _pooled_payment(inv, main, quantity, compose_material, recipe)
            if error:
                return {"error_code": error}
            subs, inputs = [], mats
        else:
            # ComposeConfirm may draw both target and subs from one shard stack.
            # The combined per-serial availability check below accounts for both.
            subs = _owned_materials(inv, compose_sub) if compose_sub else []
            mats = _owned_materials(inv, compose_material) if compose_material else []
            if subs is None or mats is None:
                return {"error_code": 306}
            if sum(count for _, count in subs) != (info["Compose"] - 1) * quantity:
                return {"error_code": 836}
            for slot, _ in subs:
                other = _item_master(slot["item_index"])
                if (not other or other["Category"] != info["Category"] or other["Grade"] != info["Grade"]
                        or (other["TypeName"] == "Cape") != (info["TypeName"] == "Cape")):
                    return {"error_code": 836}
            needed = Counter({r["Index"]: r["Value"] for r in recipe["Materials"]})
            if _counts(mats) != needed:
                return {"error_code": 839}
            # A stack can be both the main item and a recipe ingredient. The client
            # sends the per-craft ingredient counts even when queuing multiple crafts.
            to_spend, sources = Counter(), {}
            for slot, count in subs + [(s, n * quantity) for s, n in mats] + [(main, quantity)]:
                key = slot["inven_sn"]
                sources[key] = slot
                to_spend[key] += count
                if to_spend[key] > slot["item_count"]:
                    return {"error_code": 839}
            if equipment:
                # Retain the serial for equipped gear and saved presets.
                del to_spend[sn]
            inputs = [(sources[k], amount) for k, amount in to_spend.items()]
        price = recipe["Price"] * quantity
        if p["currency"]["gold"] < price:
            return {"error_code": 303}
        result_index = recipe["ResultIndex"]
        made = recipe["ResultCount"] * quantity
        if not equipment:
            error = _inventory_output_error(p, {result_index: made}, inputs)
            if error:
                return {"error_code": error}
        updates = _consume_materials(udid, inputs)
        remaining = {item["inven_sn"]: item for item in updates}
        if equipment:
            old_index = main["item_index"]
            remaining[sn] = _build_itemdata(sn, old_index, item_type_num_for_index(old_index), 0)
            _apply_item_template(main, info=info)
            if forge_slot.eligible(info):
                forge_slot.bumped(main)
            main.update(item_index=result_index, item_exp=0)
            _apply_item_template(main)
            result = _build_inventorydata(main)
        else:
            result = _build_inventorydata(db.add_item(udid, result_index, made))
        result["get_item_count"] = made
        p["currency"]["gold"] -= price
        db._save()
        return dict(_ok_base(), remain_gold=p["currency"]["gold"], compose_main=remaining[sn],
                    compose_sub=[remaining[s["inven_sn"]] for s, _ in subs],
                    compose_material=[remaining[s["inven_sn"]] for s, _ in mats], compose_result=result)


__all__ = [name for name in globals() if name.startswith("handle_")]
