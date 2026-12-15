"""Depth I victory rolls and one-way, serial-preserving Relic awakenings."""
from collections import Counter
from random import choice, randrange

from . import forgotten

FIRST = 175600
SHARD = 96200
# One independent draw per column. On the third card, the second draw
# selects *one* of the five armor slots uniformly when it succeeds.
RATES = ((8, 12, 15), (7, 10, 25), (5, 20, 35))
ARMORY = {
    forgotten.BASE + 30: (3160000, 3002016),
    forgotten.BASE + 230: (3160001, 3004216),
    forgotten.BASE + 430: (3160002, forgotten.BREAKWATER),
}


def roll(card):
    offset = card - FIRST
    if not 0 <= offset < len(RATES):
        return []
    weapon, secondary, shard = RATES[offset]
    main, *other = forgotten.EARLY[offset]
    result = []
    if randrange(100) < weapon:
        result.append(main)
    if randrange(100) < secondary:
        result.append(choice(other) if len(other) > 1 else other[0])
    if randrange(100) < shard:
        result.append(SHARD)
    return result


def description(offset):
    weapon, secondary, shard = RATES[offset]
    extra = ("cloak", "ring", "armor piece")[offset]
    return f"Bonus rolls · Weapon {weapon}% / {extra} {secondary}% / extra Rift Shard {shard}%"


def convert_xp(slot, source, result, lookup):
    """Convert cumulative XP, not levels. A cheap +40 must not mint a
    high-tier +40's salvage value. Never drop XP from an invalid old save."""
    level, xp = slot.get("transcendence_level", 0), slot.get("transcendence_exp", 0)
    if type(level) is not int or type(xp) is not int or level < 0 or xp < 0:
        return None
    if not (level or xp):
        return 0, 0
    current = lookup(source["TranscendenceIndex"], level)
    if not current or xp >= max(1, current["Exp"]):
        return None
    xp += current["SumExp"]
    level = 0
    while True:
        target = lookup(result["TranscendenceIndex"], level)
        if not target:
            return None
        cost = target["Exp"]
        if not cost or xp < cost:
            return (level, xp) if cost or not xp else None
        xp -= cost
        level += 1


def awaken(udid, player, main, source, request, subs, materials):
    """Called under the native Compose lock after slot identity checks."""
    from QuestsHandlers.quests_bosscrack_handler import _can_enter, cracks
    from WorldUtilities.item_handler import (
        _apply_item_template, _build_inventorydata, _build_itemdata, _consume_materials,
        _item_master, _ok_base, _owned_materials, _transcendence_entry, db, item_type_num_for_index,
    )

    serial, original = main["inven_sn"], main["item_index"]
    part, result = ARMORY[original]
    target = _item_master(result)
    if (not source or not target or source["Grade"] != 30 or source["Category"] != "Weapon"
            or target["TypeName"] != source["TypeName"] or target["Grade"] != 16):
        return {"error_code": 309}
    if (main.get("item_state") or main.get("is_lock") or main["item_count"] != 1
            or request.get("inven_sn") != serial or request.get("item_count") != 1 or subs):
        return {"error_code": 306}
    # Same authorization as selecting a Depth IV card, including older saves
    # which have only the highest cleared campaign difficulty recorded.
    gate = cracks.get(175300)
    if not gate or not _can_enter(player, gate):
        return {"error_code": 403}
    owned = _owned_materials(player["inventory"], materials, exclude_sn=serial)
    if not owned:
        return {"error_code": 306}
    totals = Counter()
    for slot, amount in owned:
        totals[slot["item_index"]] += amount
    if totals != {part: 10, SHARD: 50}:
        return {"error_code": 839}
    progress = convert_xp(main, source, target, _transcendence_entry)
    if progress is None:
        return {"error_code": 306}
    # A previously unseen roll may exist only in InventoryData. Materialize
    # the original first, then preserve its shards, skills, and preset serial.
    updated = _build_inventorydata(main)
    if (len(updated["items_socket"]) > target["LimitShardSlot"]
            or len(updated["items_skill"]) > target["MaxSkillCount"]):
        return {"error_code": 306}
    updated.update(item_index=result, item_exp=0, transcendence_level=progress[0],
                   transcendence_exp=progress[1])
    _apply_item_template(updated, info=target)
    remaining = _consume_materials(udid, owned)
    main.pop("bonus_roll", None)
    for key in ("item_index", "item_type", "item_exp", "transcendence_level", "transcendence_exp",
                "items_socket", "items_skill", "bonusattack", "bonuselement", "bonusabnormal"):
        main[key] = updated[key]
    db._save()
    # The old item must leave InventoryMgr before AddItem sees the same serial.
    old = _build_itemdata(serial, original, item_type_num_for_index(original), 0)
    return dict(_ok_base(), remain_gold=player["currency"]["gold"], compose_main=old,
                compose_material=remaining, compose_sub=[], compose_result=_build_inventorydata(main))
