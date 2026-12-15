"""Edition 47. Persistent, paid reforge offers on the character's private save."""
from . import arsenal, journey
from .workshop import TACHI


def eligible(info):
    return bool(info and info["Index"] != TACHI and info["Grade"] >= 16
                and info["Rarity"] in ("Mythical", "Chaos")
                and info["Category"] in ("Weapon", "Armor", "Accessory")
                and info["MaxSkillCount"] > 0)


def max_locks(info):
    if info["Rarity"] == "Mythical":
        return 1
    return 3 if info["Category"] == "Weapon" else 2


def bumped(slot):
    """Invalidate requests from an older view after a grade or skill change."""
    slot["forge_revision"] = slot.get("forge_revision", 0) + 1


_HONES = ("bonusattack", "bonuselement", "bonusabnormal")


def caps(info):
    return [info["BonusAttackPower"], info["BonusElementPower"], info["BonusAbnormalPower"]]


def _scaled(value, former, limit):
    if not former:
        return limit
    return (max(0, min(former, value)) * limit + former // 2) // former


def sync_hone(slot, info):
    """Convert old explicit rolls once. No roll means the native full template.

    Use the combined fraction on a change of damage channels. Thereafter
    grade changes retain each separately rolled channel's own percentage.
    Never reinterpret a new reset as an Edition 46 roll, even after reload.
    """
    roll = slot.get("bonus_roll")
    if not roll or info["Category"] != "Weapon":
        return
    limits = caps(info)
    previous = slot.get("hone_caps")
    if previous == limits:
        return
    a, e, s = previous or arsenal.legacy(info["Index"]) or limits
    atk, elem, status = (int(roll.get(k, v)) for k, v in zip(_HONES, (a, e, s)))
    if previous:
        damage = [_scaled(atk, a, limits[0]), _scaled(elem, e, limits[1])]
    else:
        # The two new damage shares sum to the rounded earned total.
        total = _scaled(atk + elem, a + e, sum(limits[:2]))
        attack = _scaled(atk + elem, a + e, limits[0])
        damage = [attack, total - attack]
    effect = _scaled(status, s, limits[2]) if s else _scaled(atk + elem, a + e, limits[2])
    slot["bonus_roll"] = dict(zip(_HONES, (*damage, effect)))
    slot["hone_caps"] = limits


def _encode(lines):
    return ",".join(f"{v['skill_index']}:{v['skill_point']}" for v in lines)


def request_board(player, packet, now):
    """Called under playerdb.packet. Only action 0 can spend, once per revision."""
    from WorldUtilities.item_handler import _build_inventorydata, _find_slot, _item_master, _skill_rolls

    char, serial = packet.get("character"), packet.get("serial")
    action, mask = packet.get("action", -1), packet.get("mask", 0)
    supplied = packet.get("revision", 0 if action == -1 else None)
    if (not all(type(n) is int for n in (char, serial, action, mask, supplied))
            or not 0 < char == player.get("character_sn") or serial <= 0
            or action not in (-1, 0, 1, 2) or supplied < 0 or not 0 <= mask < 32):
        raise ValueError("Invalid reforge selection")
    slot = _find_slot(player["inventory"], serial)
    if not slot or slot.get("item_count") != 1:
        raise ValueError("Unknown equipment")
    idx = slot["item_index"]
    info = _item_master(idx)
    if not eligible(info) or info["ReforgingSkillPrice"] <= 0:
        raise ValueError("Item cannot be reforged")

    current = _build_inventorydata(slot)["items_skill"]
    offer = slot.get("forge_offer")
    revision = slot.get("forge_revision", 0)
    currency = player["currency"]
    note = ""
    if action == -1:
        pass
    elif supplied != revision:
        note = "Updated elsewhere. Showing the saved bonuses."
    elif action == 0:
        locks = mask.bit_count()
        if mask >> len(current) or locks > max_locks(info):
            raise ValueError("Invalid lock selection")
        price = info["ReforgingSkillPrice"] * (1 + info["Grade"] // 5) * (1 << locks)
        if offer:
            note = "Choose between your current bonuses and the paid preview first."
        elif currency["gem"] < price:
            note = f"Need {price} gems for this preview."
        else:
            candidate = _skill_rolls(idx, f"{serial}/preview/{revision}", info["MaxSkillCount"],
                                     existing=current, lock_mask=mask)
            # A journal packet bypasses the native currency refill hook. Keep
            # the private test character's original balance when supplies end.
            loans = journey.snapshot(player)
            currency["gem"] -= price
            if loans:
                journey.replenish(player, loans, {})
            slot["items_skill"] = current
            offer = slot["forge_offer"] = dict(mask=mask, lines=candidate)
            bumped(slot)
    elif not offer:
        note = "No preview pending."
    else:
        if action == 1:
            current = slot["items_skill"] = offer["lines"]
            note = "New bonuses applied."
        else:
            note = "Kept your current bonuses."
        slot.pop("forge_offer")
        offer = None
        bumped(slot)
    return "|".join(map(str, (47, slot.get("forge_revision", 0), currency["gem"],
                              offer["mask"] if offer else 0, _encode(current),
                              _encode(offer["lines"]) if offer else "", note)))
