"""Shared catalog and drop rules for the three additional Rift depths.

The live server imports the small ID helpers. The offline builder calls apply()
to materialize these IDs inside both catalogs. No generated item is selected
by the original shop, grade-only boxes, or legacy collection filters.
"""
from copy import deepcopy
from math import floor
import struct

BASE = 3_000_000
LIMIT = 3_100_000
# One fixed address per (depth, tier, family, grade), including unused cells.
# This avoids inventory changes when an item or a grade is added later.
TIERS = ("OtherWorldly", "Hero", "Legendary", "Mythical", "Chaos")
# The common pool and the victory roll have separate budgets. An empty
# common armory still pays the usual materials and supply boxes.
MAIN = {4: 0, 5: 1, 6: 2}
# A normal weapon is no longer a guaranteed pickup. Armor remains a
# separate draw and never dilutes the weapon roll.
WEAPON_PERCENT = {4: 30, 5: 22, 6: 15}
UPPER_PERCENT = 20
GRADES = {4: (11, 16), 5: (16, 21), 6: (16, 21)}
SETS = tuple(tuple(range(i, i + 5)) for i in (10, 15, 20))
PRIMARY = {
    4: ((3, 0, 1, 2), (), SETS[0], (6,) + SETS[1], (4,)),
    5: ((0, 2, 3, 7), (), SETS[0], (6,) + SETS[1], (4,) + SETS[2]),
    6: ((0,4,6), (1,5), SETS[0], (2,) + SETS[1], (3,7) + SETS[2]),
}
BONUS_TIERS = {4: ("Legendary",), 5: ("Mythical",), 6: ("Mythical", "Chaos")}
RARE_LINES = {
    (4, "Legendary"): ((3,), (5,), SETS[0], (6,), SETS[2]),
    (5, "Mythical"): ((4,), (5,), SETS[0], SETS[1], (8,)),
    (6, "Mythical"): ((4, 6), (5,), (8,), SETS[1], (9,)),
    (6, "Chaos"): ((0,), (1,), SETS[0], (2,), (3,)),
}
# Grades 11–15 each add a specific weapon to the matching statue. The Keeper
# also holds all five Unsetting Sun pieces. The featured shard stays first.
WORLD_WEAPONS = (
    ((4, 7), (6, 1), (6, 3), (4, 7), (6, 1)),
    ((5, 1), (5, 5), (6, 5), (5, 1), (5, 5)),
    ((6, 7), (6, 0), (6, 2), (6, 4), (6, 6)),
)
WORLD_FIRST = 11
SUN_INTERVAL = 25
# The relic slots identify their original art and Codex families, not a drop source.
RELICS = {3: 3_090_500, 4: 3_090_540}
RELIC_NAMES = {3: "Astronomer's Mantle", 4: "Unsetting Sun Pendant"}
# Keep old item IDs, recipes, duplicate exchanges and every grade. Deliberately
# remove their old source cards, so the gallery cannot advertise retired items.
_OLD_SLOTS = tuple(range(10, 21))
_OLD_FULL = tuple(range(8)) + _OLD_SLOTS
_OLD_LIMITED = (1, 2, 3, 4, 6) + _OLD_SLOTS
LEGACY_LINES = {
    (4, 0): _OLD_LIMITED, (4, 1): _OLD_FULL, (4, 2): tuple(range(7)) + _OLD_SLOTS,
    (5, 1): _OLD_FULL, (5, 2): _OLD_LIMITED, (6, 1): _OLD_LIMITED, (6, 2): _OLD_FULL,
    (5, 3): (20,), (6, 3): SETS[0] + (20,), (6, 4): SETS[1] + (20,),
}
# Alternate weapon IDs within existing class and Codex families.
VARIANTS = {(5, 8): 5, (6, 8): 4, (6, 9): 6}
# Includes the selected main material. Salvaging existing gear must not
# generate more fragments just because the recipe became more expensive.
ACCESSORY_COST = 100
ACCESSORY_SALVAGE = {4: (3, 6), 5: (5, 9), 6: (6, 12)}


def _gear_id(depth, tier, line, grade):
    return BASE + 20_000 * (depth - 4) + 2_000 * tier + 40 * line + grade


def main_gear(depth, profile):
    if profile >= 5:
        from . import return_gear
        return return_gear.main_gear(depth, profile)
    if profile not in range(5):
        raise ValueError("Unknown Rift profile")
    # Keep every historic Heroic/Legendary track. Each eligible family
    # also gets a lower-rarity version with its own ID and upgrade path.
    return [_gear_id(depth, tier, line, grade)
            for tier in range(MAIN[depth], 3 if depth==6 else MAIN[depth]+2)
            for line in PRIMARY[depth][profile] for grade in GRADES[depth]]


def common_slots(depth, profile, weapon_roll, weapon_grade, armor_grade):
    """At most one weapon and one armor piece, with supplies in spare slots.
    Return candidate pools, so each choice uses the same saved start packet."""
    from . import return_gear
    pools = {}
    for j in main_gear(depth, profile):
        if j >= return_gear.BASE:
            armor = return_gear.is_armor(j)
            tier = TIERS.index(return_gear.rarity(j))
        else:
            tier, offset = divmod((j-BASE)%20000, 2000)
            armor = offset//40 >= 10
        pools.setdefault((armor,tier),[]).append(j)
    for armor, roll in ((False,weapon_grade),(True,armor_grade)):
        if not armor and weapon_roll >= WEAPON_PERCENT[depth]:
            continue
        base = MAIN[depth]
        upper = pools.get((armor,base+1))
        lower = pools.get((armor,base))
        pool = upper if upper and (not lower or roll<UPPER_PERCENT) else lower
        if pool:
            yield pool


def world_gear(slot, grade):
    if grade < WORLD_FIRST:
        return []
    depth, line = WORLD_WEAPONS[slot][grade - WORLD_FIRST]
    reward = [_gear_id(depth, 1 if depth == 4 else 2, line, 16)]
    if slot == 2:
        reward.extend(_gear_id(6, 2, part, 16) for part in SETS[2])
    return reward


def bonus_tiers(depth,profile):
    return ("Mythical","Chaos") if (depth,profile)==(5,12) else BONUS_TIERS[depth]

def bonus_gear(depth, profile, rarity):
    if profile >= 5:
        from . import return_gear
        return return_gear.bonus_gear(depth, profile, rarity)
    if profile not in range(5) or rarity not in BONUS_TIERS[depth]:
        return []
    pool = [_gear_id(depth, TIERS.index(rarity), line, 16)
            for line in RARE_LINES[depth, rarity][profile]]
    if (depth, profile, rarity) == (6, 4, "Mythical"):
        # The Sun also carries Vow of Ash. Keep its original inventory ID.
        pool.append(_gear_id(5, 3, 6, 16))
    return pool


def signature_ids(depth, profile):
    if profile >= 5:
        return frozenset(main_gear(depth, profile))
    lines = PRIMARY[depth][profile]
    if not lines:
        return frozenset()
    chosen = lines if lines[0] >= 10 else lines[:1]
    return frozenset(j for j in main_gear(depth, profile)
                     if (j - BASE) % 2000 // 40 in chosen)


def preview(depth, profile, pickups):
    """Show the top reward first, then every eligible item exactly once."""
    from . import returns
    rewards = [[j for p in returns.members(depth, profile) for j in bonus_gear(depth, p, rarity)]
               for rarity in reversed(bonus_tiers(depth,profile))]
    result = [pool[0] for pool in rewards]
    result.extend(j for pool in rewards for j in pool[1:])
    if (depth, profile) == (6, 4):
        result.extend(SUN_CHAOS)
    result.extend(pickups)
    if len(result) != len(set(result)) or not all(result):
        raise ValueError(("Invalid Rift preview", depth, profile))
    return result


def mats(depth):
    """Splinter and Shred, respectively."""
    n = 3_090_000 + depth * 10
    return n, n+1


def jewel_boxes(depth):
    return tuple(v+100 for v in mats(depth))


def jewelry(depth):
    n = mats(depth)[0] + 200
    return (n, n+1, n+2), (n+3, n+4)


SEAL = 3090520
SEAL_BOX = 3090521
KERR_JEWELS = (3090530,3090531,3090532)
KERR_FINE = (3090560,3090561,3090562)
KERR_MYTH = (3090570,3090571,3090572)
# Retain all seven inventory IDs, including all three capes.
SUN_CHAOS = (*RELICS.values(), *jewelry(6)[0], *jewelry(6)[1])

def prefer_missing(pool, inventory):
    """Unlike armor, accessories use one ID per piece, even adjacent IDs."""
    owned = {row["item_index"] for row in inventory if row.get("item_count", 0) > 0}
    return tuple(j for j in pool if j not in owned) or pool

def is_regalia(index):
    if index in KERR_JEWELS + KERR_FINE + KERR_MYTH:
        return True
    return (3_090_240 <= index <= 3_090_264 and index % 10 < 5) or index in RELICS.values()


def craft_depth(index):
    """Only crafting from the new world materials requires a first win."""
    return next((depth for depth in MAIN if index in mats(depth)), None)


def _thread(depth, tier, set_index):
    return mats(depth)[0] + 300 + 2 * (tier - 3) + set_index


REWOVEN = {
    # A saved reliquary is bound to its suit, even after its boss changes.
    _thread(d, TIERS.index(r), s) + 100: tuple(_gear_id(d, TIERS.index(r), line, 16)
                                               for line in SETS[s])
    for d in (5, 6) for r in BONUS_TIERS[d] for s in range(2)
}
APPRAISALS = {
    SEAL_BOX: KERR_MYTH,
    **{box: pool for d in MAIN for box, pool in zip(jewel_boxes(d), jewelry(min(d,5)))},
    **REWOVEN,
}
EXCHANGES = {
    SEAL: (3600, SEAL_BOX, ACCESSORY_COST),
    # price, result, input count (including the selected material)
    **{m: (520*(min(d,5)-3), b, ACCESSORY_COST)
       for d in MAIN
       for m, b in zip(mats(d), jewel_boxes(d))},
    **{box-100: (1560, box, 3) for box in REWOVEN},
}


def choose_missing(pool, inventory):
    """Each armor line has a 40-ID block. Check all ranks and equipped copies."""
    owned = {row["item_index"] // 40 for row in inventory
             if row.get("item_count", 0) > 0}
    return tuple(j for j in pool if j // 40 not in owned) or pool


# The suit names, silhouettes, weaknesses and fixed skill choices reflect
# the corresponding boss. Slot order follows ItemType 100..104.
SLOTS = ("Helm", "Cuirass", "Cuisses", "Gauntlets", "Boots")
ACCESSORIES = ("Ring", "Necklace", "Bracelet", "Mantle", "Shroud")
FAMILIES = {
    4: ("Breakwater", "Undertow", "Drowned Bell", "Tideglass"),
    5: ("Crucible", "Cinder Bride", "Ashmouth", "Sunforge"),
    6: ("Hollow Crown", "Astronomer", "Unsetting Sun", "Eclipse"),
}
ARMOR_DESCRIPTIONS = {
    4: ("The Breakwater wore the iron gates of the harbor. Heavy plates brace against Wind.",
        "Vey stitched these fins with the hair of the drowned. Light fins ward off Night and Wind.",
        "Five bells in perfect tune. Their echoes dampen all four elements equally."),
    5: ("Each plate once lined the Last Crucible. Heavy brass stops blades and Flame.",
        "The Cinder Bride wore a veil of hammered flowers. Light petals turn Flame and Lightning.",
        "Vents in each plate let Ashmouth breathe. Their flues disperse Flame and Wind."),
    6: ("The wardens of the Empty Throne wore these heavy spires to ground Lightning.",
        "The Astronomer set a rivet for each star. Light mail wards off Night and Lightning.",
        "The Keeper of Noon wears a halo of gold. Its rays deflect Flame and Lightning."),
}
# Weapon rows contain a name, an item family to borrow the visual assets
# from, a new element and status, the share of elemental attack, and lore.
# Physical=-1, Fire=0, Wind=1, Lightning=2, Night=3.
# None=-1, Stun=0, Curse=1, Poison=2, Burst=3.
WEAPONS = {
    4: (
        ("Saltwind", 35994, 1, 1, .70, "Neris cut the glass from her lantern. A curse whispers on the salt wind."),
        ("Pearl Knuckles", 31100, 1, 0, .55, "Neris hid black pearls beneath her nails. Her first blow steals the breath."),
        ("Floodtide", 42250, 1, 0, .72, "Neris tied this harpoon to the last ship in the harbor. Its line sings in the gale."),
        ("The Two Shallows", 47300, 1, 1, .56, "Neris marked each reef with a coral knife. Both carry the curse of the drowned."),
        ("Stormwall", 755150, 2, 0, .67, "The lip of the Drowned Bell still rings with lightning."),
        ("Sounding Hammer", 50000, 2, 1, .56, "Torv sounded the hull three times. From the deep came a curse in answer."),
        ("Squall Tachi", 51150, 2, 3, .68, "Vey caught a storm in the fin of a ray. Sparks burst from its silver edge."),
        ("Keelbreaker", 36600, 2, 3, .44, "The Salt Collector split a wreck to prise the salt from its keel."),
    ),
    5: (
        ("Emberbrand", 35494, 0, 1, .82, "Serit marked her prisoners with a hot blade. The curse outlived the scar."),
        ("Kiln Fists", 30600, 0, 0, .72, "The Mother of Coals cast her fists in molten brass. A single blow leaves the head ringing."),
        ("Branding Lance", 40600, 0, 0, .85, "Serit burned her mark into the haft. Its touch sears flesh and numbs the limbs."),
        ("Coal and Clinker", 45494, 0, 2, .62, "Serit quenched these knives in the poisoned trough beneath his forge."),
        ("Hearthkeeper", 755100, 1, 1, .75, "Ashmouth breathed through this iron flue. A cursed wind still passes through its vents."),
        ("Nine Sparks", 50050, 0, 3, .54, "Mother of Coals set nine live embers into the head. Each holds a spark from the forge."),
        ("Cinder Tachi", 51250, 0, 2, .74, "The Bride dipped the hem of her burning gown in venom and drew this blade across it."),
        ("White Heat", 39050, 2, 2, .67, "Serit hid a thread of quicksilver in the fuller. A spark draws the poison out."),
    ),
    6: (
        ("Ophir's Blindfold", 38982, 3, 0, .65, "The Keeper took this strip of blackened silver from Ophir. The dark struck men senseless."),
        ("Pale Grasp", 31494, 2, 1, .68, "The Collector bound its hands with sea salt. Lightning wakes the ancient curse."),
        ("Long Night", 42100, 3, 3, .75, "The Keeper pierced the last star. Its light bursts from a wound in the night."),
        ("Perihelion", 46600, 2, 3, .70, "The Collector dug two splinters of ice from the surf. A bolt leaps between their edges."),
        ("Occultation", 755200, 3, 2, .84, "The Keeper wore this black disc over its heart. Poison seeps from the dark side."),
        ("Falling Star", 50200, 2, 2, .64, "The Mother caught a star in her kiln. Each spark leaves a trail of bitter dust."),
        ("Night Meridian", 51000, 3, 0, .78, "The Keeper drew this line across the sky. Beneath it the whole court stood still."),
        ("Afterimage", 36494, 2, 1, .58, "At noon the Keeper casts a second shadow. Its silver light carries a curse."),
    ),
}
APEX = {
    (5, 4): ("Door of the Kiln", 755050, 0, 3, 1., "Serit sealed a furnace in this shield. Pure Flame feeds the pressure behind its door."),
    (5, 5): ("The Ninth Thunder", 50150, 2, 3, .50, "Orren forged iron and lightning in equal measure. Thunder bursts from the fault between them."),
    (5, 6): ("Vow of Ash", 51100, 1, 2, .71, "The Unsetting Sun burned the last vow of the foundry. Its ashes ride a poisoned wind."),
    (6, 4): ("Veil of Totality", 755250, 3, 1, .78, "Ophir bound the curse of his blindness to this disc. Night spills from the rim."),
    (6, 5): ("Skyfall", 50250, 3, 2, .60, "At the heart of the Pale Comet sleeps a drop of poison as black as night."),
    (6, 6): ("Midnight Arc", 51200, 3, -1, 1., "A crescent cut from the broken rim of Ophir's crown. Its edge is pure Night."),
    (6, 0): ("Last Horizon", 37100, 3, 3, .80, "Ophir drew this sword across the sunrise. Night bursts through the wound."),
    (6, 1): ("The Broken Hours", 31600, 2, 2, .62, "Opals from the Pale Comet tick in the palms. Each spark releases a breath of venom."),
    (6, 2): ("Spindle of Dusk", 40994, 1, 1, .71, "The Astronomer spun the evening wind around this lance. Each gust carries her curse."),
    (6, 3): ("Dawn and Ruin", 45600, 0, 0, .63, "Two sparks from the heart of the Unsetting Sun. Their glare leaves the court stunned."),
    (5, 8): ("Furnace Jaw", 50100, 1, 1, .47, "The wind whistles between Ashmouth's teeth. Heavy blows build stagger and curse."),
    (6, 8): ("Split Gate", 755000, -1, 0, 0., "Two wardens held one gate. Guard behind the frozen half, then stun with the other."),
    (6, 9): ("Severed Halo", 51050, 0, 3, .91, "A sliver of the Unsetting Sun. Dodge farther through the flames and answer with Burst."),
}
# Saved rolls store physical and elemental values separately. Freeze their
# original split before the class floor, including on new drops, so changing
# the combat split above never invalidates a perfect roll on either channel.
ROLL_SHARES = {
    (5, 4): 1., (5, 5): .62, (5, 6): .80, (5, 8): .39,
    (6, 0): .88, (6, 1): .62, (6, 2): .84, (6, 3): .63,
    (6, 4): .55, (6, 5): .75, (6, 6): 1., (6, 8): 0., (6, 9): .81,
}
# Split the existing fixed points between an offensive skill and a technique.
# Keep the utility skill unique within a class, including the lower tiers.
# The indices come from SystemData_PlayerSkill, in WEAPONS / APEX order.
LINE_TECHNIQUES = {
    4: (32, 15, 37, 24, 38, 38, 3, 15),
    5: (6, 37, 15, 2, 1, 3, 24, 2),
    6: (35, 1, 6, 35, 14, 6, 32, 24),
}
TECHNIQUES = {
    (5, 4): 23, (5, 5): 37, (5, 6): 2, (5, 8): 15,
    (6, 0): 33, (6, 1): 3, (6, 2): 25, (6, 3): 32, (6, 4): 21,
    (6, 5): 33, (6, 6): 6, (6, 8): 25, (6, 9): 35,
}
# These seven lines were originally budgeted as direct damage only. They
# retain that exact curve and their zero status roll caps. A smaller fixed
# buildup replaces part of the old elemental passive, never a player roll.
LIGHT_BUILDUP = {(4, 2), (4, 4), (5, 0), (5, 4), (6, 4), (6, 7)}


# Balance same-origin comparisons against local IDs, not translated names.
# The published +0 benchmarks are rounded once, half up. The client stores
# TC coefficients as float32. Match the serialized numbers exactly.
def _fp(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def _round(value):
    return floor(value + .50000001)


def _raw(item):
    return item["Ability"]["Ability"]


def _power(item):
    return _raw(item)["AttackPower"] + _raw(item)["ElementPower"]


def _tc(item):
    return item["Ability"]["TcAttackPower"] + item["Ability"]["TcElementPower"]


def _attack(item, target, growth, share):
    total = _round(target)
    element = _round(total * share)
    _raw(item).update(AttackPower=float(total - element), ElementPower=float(element))
    item["Ability"].update(TcAttackPower=_fp(growth*(1-share)), TcElementPower=_fp(growth*share))


# OW 30 -> converted Common at OW 30. Match the 11 same-profile pairs.
OW_PAIRS = {
    32207: 30218, 32206: 30030, 39179: 35168, 37229: 35218, 37179: 35030,
    42229: 40218, 42179: 40030, 42279: 41024, 47229: 45218, 47179: 45030, 47279: 46024,
}
# The original 22 hybrids include different statuses and some pure elemental
# lines. Preserve their direct-attack tradeoff, scaling each by the change in
# its class's like-for-like Rifthound premium. The late classes have no
# matching pair and use the measured 4.30% median as the initial calibration.
OW_HYBRIDS = {
    32100, 30600, 31100, 31600, 37100, 35600, 36100, 36600, 38982, 42100,
    40600, 41100, 42300, 41600, 47100, 45600, 46100, 46600, 47500, 47300,
    51250, 755250,
}
MOT = (37400, 32400, 42400, 47400)
HERO_FAMILY = (39050, 34000, 43982, 47500, 755250, 50250, 51250, 39050)
OW_FAMILY = (37150, 32100, 42250, 47500, 755250, None, 51250, 37150)


def _rebalance(items, cell):
    # Apply only to the specified rarity. The same name at a different tier
    # is a separate reward. Keep every ID and native item type unchanged.
    paired = {int(items[own]["Localize"]): (items[own], items[ref])
              for own, ref in OW_PAIRS.items()}
    class_scale = {items[k]["Type"]: 1.05 * _power(items[OW_PAIRS[k]]) / _power(items[k])
                   for k in (32206, 37179, 42179, 47179)}
    factors = {family: 1.05*_power(ref) / _power(own)
               for family, (own, ref) in paired.items()}
    # Overwatch and Aker have direct matches. King's Sword trades Surge's
    # Stun for direct damage (12.5% allowance). For Vidar, estimate the
    # missing OW-origin benchmark using the matched median over Night Hammer.
    hero_refs = {
        34000: (31100, 1.05), 43982: (40600, 1.05),
        39050: (36600, 1.125*1.05), 50250: (50200, 1.043*1.05),
    }
    for item in items.values():
        if item["Category"] != 0 or not item["Localize"].isdigit():
            continue
        key, rarity, grade = int(item["Localize"]), item["Rarity"], item["Grade"]
        if rarity == TIERS[0] and key in paired:
            ref = paired[key][1]
            target = _power(ref)*1.05 if grade == 30 else _power(item)*factors[key]
            growth = _tc(ref)*1.05 if _tc(item) else 0.
        elif rarity == TIERS[0] and key in OW_HYBRIDS:
            scale = class_scale.get(item["Type"], 1.05/1.043)
            target, growth = _power(item)*scale, _tc(item)*scale
        elif rarity == TIERS[1] and key in hero_refs:
            family, scale = hero_refs[key]
            ref = cell[family, rarity, max(grade, 16)]
            fraction = _power(item)/_power(cell[key, rarity, 16]) if grade < 16 else 1.
            target = _power(ref)*scale*fraction
            growth = _tc(ref)*scale if _tc(item) else 0.
        elif rarity == TIERS[2] and key in MOT:
            pos = MOT.index(key)
            # No native Heroic Dual exists. Use the same-class Munin Dual
            # with one estimated 5% family step before the Mot step.
            ref = cell[HERO_FAMILY[pos], rarity, grade]
            scale = 1.05**(2 if pos == 3 else 1)
            target, growth = _power(ref)*scale, _tc(ref)*scale
        else:
            continue
        _attack(item, target, growth, _raw(item)["ElementPower"]/_power(item))

    # The large +0 Pale Sword correction can otherwise leave its Heroic
    # version weaker than OW. Preserve both tier boundaries.
    for grade in range(16,31):
        ow, hero, legend = (cell[39150, r, grade] for r in TIERS[:3])
        if _power(hero) < _power(ow)*1.05:
            _attack(hero, _power(ow)*1.05, _tc(ow)*1.05, 0.)
        assert _power(ow) < _power(hero) < _power(legend)


def _skill(item, pairs):
    if len(pairs) > 3:
        raise ValueError("Three intrinsic skills maximum")
    item["Lookup"]["SkillPoints"] = [
        dict(Type=k, Value=v) for k, v in list(pairs) + [(-1, 0)]*(3-len(pairs))
    ]


def _skin(item, source):
    if item["Type"] != source["Type"]:
        raise ValueError("Cannot mount a different weapon or armor slot")
    for key in ("IconName", "Prefab", "Texture", "Normal"):
        item[key] = source[key]


def _weapon(item, cell, depth, tier, line):
    name, skin, element, status, share, lore = (
        APEX[depth, line] if tier >= 3 else WEAPONS[depth][line])
    g = item["Grade"]
    if tier >= 3:
        # _apex_floor assigns the final split once every reference exists.
        share = ROLL_SHARES[depth, line]
    technique = TECHNIQUES[depth, line] if tier >= 3 else LINE_TECHNIQUES[depth][line]
    light = ((depth, line) == (5, 4) if tier >= 3 else (depth, line) in LIGHT_BUILDUP)
    direct_only = status < 0 or light
    line = VARIANTS.get((depth, line), line)
    _skin(item, cell[skin, "Legendary", 30])
    # Weapon class determines damage scale. For the four original classes
    # use Mot itself, and for the late three classes use an equivalent
    # Legendary of the same class with Mot's 5% family step.
    if tier == 4:
        ref = cell[MOT[line], "Legendary", g]
        scale = 1.05**2
    elif tier == 3:
        # Use a matching non-status shield or katana for pure elements.
        family = HERO_FAMILY[line]
        if line == 4 and direct_only:
            family = 755200
        elif line == 6 and status >= 0:
            family = 51050
        ref = cell[family, "Legendary", g]
        scale = 1.05**2
    elif depth == 4 and line == 2:
        # Keep the same Wind profile as the OW lance. Using Aker's
        # Fire/Burst profile here would make Heroic weaker than OW.
        ref = cell.get((42250, item["Rarity"], g))
        scale = 1.0 if ref else 1.21
        ref = ref or cell[42250, TIERS[0], g]
    else:
        ref = item
        # Grant an attack allowance for lines which trade away their
        # status. Conversely, adding one to a pure line costs raw attack.
        before = item["Ability"]["AbnormalType"]
        scale = .84 if before < 0 and not direct_only else 1.10 if direct_only and before >= 0 else 1.
    # Keep the matching class's native status buildup curve. The King's
    # Sword, Eastern Flame and several OW lines lack one, so source the
    # corresponding Surge or elemental class instead of faking a flat bonus.
    if status >= 0 and _raw(item)["AbnormalPower"] == 0:
        keys = (36600, 31100, 41100, 47500, 755250, 50250, 51050, 36600)
        source = cell.get((keys[line], item["Rarity"], g))
        if not source:
            source = cell.get((keys[line], TIERS[0], g))
        if source and _raw(source)["AbnormalPower"]:
            _raw(item)["AbnormalPower"] = _raw(source)["AbnormalPower"]
            item["Ability"]["TcAbnormalPower"] = source["Ability"]["TcAbnormalPower"]
        else:
            _raw(item)["AbnormalPower"] = float(_round(_power(item)*.36))
            item["Ability"]["TcAbnormalPower"] = _fp(_tc(item)*.36)
    if status < 0:
        _raw(item)["AbnormalPower"] = 0.
        item["Ability"]["TcAbnormalPower"] = 0.
    elif light:
        _raw(item)["AbnormalPower"] = float(_round(_raw(item)["AbnormalPower"]*.4))
        item["Ability"]["TcAbnormalPower"] = _fp(item["Ability"]["TcAbnormalPower"]*.4)
    _attack(item, _power(ref)*scale, _tc(ref)*scale, share)
    item["Ability"].update(ElementType=element, AbnormalType=status)
    # The saved bonus roll is additional to combat stats. Keep the same
    # cap proportions as the source tier with the original split.
    ratio = (.24, .25, .25, .25, .25)[tier]
    for field in ("AttackPower", "ElementPower", "AbnormalPower"):
        item["Lookup"]["Bonus"+field] = _round(_raw(item)[field]*ratio)
    if light:
        item["Lookup"]["BonusAbnormalPower"] = 0
        lore += " Light status buildup."
    # A tier-specific passive, distinct from the character's rolled skills.
    skill = (7+element) if direct_only else (16+status)
    points = 3+tier+g//6
    _skill(item, [(skill, points//2), (technique, points-points//2)])
    return name, lore


# Calibrate by five-piece totals against physical, elemental and hybrid
# endgame benchmarks. The fitted curve at earlier grades comes from the
# corresponding Rift shadow piece. Source A favors stability, B resistance.
_ARMOR_SHAPE = {
    4: ((31_600, 9_450, 9_200, 15_900, 6_300, 10_100),
        (17_700, 7_100, 9_200, 21_300, 6_500, 27_000),
        (24_500, 8_600, 12_200, 12_200, 12_200, 12_200)),
    5: ((32_750, 9_100, 14_400, 5_500, 11_100, 9_300),
        (17_450, 7_650, 27_200, 6_000, 20_300, 10_600),
        (22_600, 8_200, 22_400, 21_800, 6_200, 7_600)),
    6: ((32_000, 9_500, 6_800, 8_800, 14_500, 11_200),
        (17_600, 7_350, 10_900, 5_800, 21_900, 26_700),
        (21_300, 8_450, 26_500, 8_200, 18_400, 6_300)),
}
_ARMOR_SKIN = {
    4: (56500, 57200, 56000), 5: (56450, 57000, 56700), 6: (55100, 55750, 56400),
}
_ARMOR_SKILLS = {
    4: ((38, 5, 1, 25, 3), (14, 12, 22, 20, 32), (22, 2, 12, 13, 14)),
    5: ((5, 38, 25, 37, 1), (11, 13, 23, 20, 35), (23, 39, 11, 12, 37)),
    6: ((25, 5, 38, 37, 3), (13, 14, 21, 20, 24), (21, 33, 11, 13, 38)),
}
_FIELDS = ("DefensePower", "Stability", "FireResist", "WindResist", "ElectronicResist", "DarknessResist")


def _armor_family(line):
    kind, slot = divmod(line-10, 5)
    return (57000, 57200, 57000 if slot else 57100)[kind] + slot*5000


def _armor(item, cell, depth, tier, line):
    kind, slot = divmod(line-10, 5)
    _skin(item, cell[_ARMOR_SKIN[depth][kind]+slot*5000, "Legendary", 30])
    weight = (0.19, 0.31, 0.23, 0.12, 0.15)[slot]
    scale = (1/1.21**2, 1/1.21, 1., 1.10, 1.10**2)[tier]
    max_grade = cell[_armor_family(line), item["Rarity"], 30]
    for key, total in zip(_FIELDS, _ARMOR_SHAPE[depth][kind]):
        at_max = _raw(max_grade)[key]
        target = total*scale*weight
        ratio = target / at_max
        value = _round(_raw(item)[key]*ratio)
        # The original Rector helm curve drops abruptly at B MAX → A 1.
        # Continue the rising A-rank sequence backwards for our new helm.
        if line == 15 and item["Grade"] < 16 and key == "Stability":
            anchor = cell[_armor_family(line), item["Rarity"], 16]
            value = _round(_raw(anchor)[key]*ratio*(item["Grade"]+14)/30)
        _raw(item)[key] = value if key == "Stability" else float(value)
        item["Ability"]["Tc"+key] = _fp(item["Ability"]["Tc"+key]*ratio)
    skills = _ARMOR_SKILLS[depth][kind]
    g = item["Grade"]
    fixed = [(skills[slot], 4+tier+g//5)]
    if g >= 21:
        fixed.append((skills[(slot+1)%len(skills)], 3+tier))
    _skill(item, fixed)
    name = FAMILIES[depth][kind] + " " + SLOTS[slot]
    lore = ARMOR_DESCRIPTIONS[depth][kind]
    if tier >= 3 and kind < 2:
        reward = _thread(depth, tier, kind)
        item.update(Disassemble=1, DisassemblePrice=0,
                    DisassembleRewardIndex=reward, DisassembleRewardAmount=1)
        lore += " Salvage for thread of this set and tier."
    return name, lore


def _emit(tables, csvs, source, item, name, lore, emitted):
    j = item["Index"]
    item["Lookup"]["Index"] = j
    if item["Ability"]["Index"]:
        item["Ability"]["Index"] = j
    item.update(ShopBuyIndex=[], BuyType=-1, BuyPrice=0)
    row = source.copy()
    for key, val in item.items():
        if key in row and key not in ("Category", "Type", "BuyType", "SellType"):
            row[key] = ",".join(map(str, val)) if isinstance(val, list) else str(val)
    row.update(Name=name, BuyType="None", ShopBuyIndex="0",
               DropQuestIndex=row["DropQuestIndex"] or "0_0",
               DisassembleFixRewardIndex=str(item["DisassembleRewardIndex"]),
               DisassembleFixRewardAmount=str(item["DisassembleRewardAmount"]),
               DisassembleRandomRewardIndex="0")
    tables["Item"].append(item)
    csvs["Item"].append(row)
    key = item["Localize"]
    if key not in emitted:
        _localize(tables, csvs, key, name, lore)
        emitted.add(key)


def _localize(tables, csvs, key, name, lore):
    entry = dict(Keyword=key, Name=name, Contents=lore, Tooltip=lore)
    tables["Localize_EN"].append(entry)
    csvs["Localize_EN"].append(entry.copy())


def _recipe(tables, item, output, material, count, gold):
    j = 3_600_000 + item["Index"] - BASE
    item.update(ComposeIndex=j)
    row = dict(Index=j, Price=gold, UnlockPrice=0, MakeNeedLevel=1,
               Materials=[dict(Index=material, Value=count)], ResultIndex=output,
               ResultCount=1, ResultType=0)
    tables["Recipe"].append(row)


def _exchange(tables, csvs, items, rows, emitted, mat, title, name, lore, icon):
    gold, box, cost = EXCHANGES[mat]
    item = deepcopy(items[97250+icon])
    item.update(Index=mat, Localize=str(mat), DropQuestIndex=[], Compose=1)
    _recipe(tables, item, box, mat, cost-1, gold)
    _emit(tables, csvs, rows[97250+icon], item, title, lore, emitted)
    template = 164300 + 2*icon
    item = deepcopy(items[template])
    item.update(Index=box, Localize=str(box), DropQuestIndex=[])
    _emit(tables, csvs, rows[template], item, name, lore, emitted)


def _crafts(tables, csvs, items, rows, emitted, depth):
    tier = depth-2
    prefix = FAMILIES[depth][3]
    quality = TIERS[tier]
    for k, (mat, pool) in enumerate(zip(mats(depth), jewelry(depth))):
        cost = EXCHANGES[mat][2]
        title = prefix + (" Shred" if k else " Splinter")
        name = prefix + (" Cloak Box" if k else " Jewel Box")
        target = "cloak" if k else "ring, necklace or bracelet"
        lore = f"Clear Rift depth {depth}. Compose {cost} pieces for one {quality} {target}."
        if depth == 6:
            lore = f"Clear Rift VI. Compose {cost} pieces for a Mythical Sunforge {target}. Missing pieces first."
        _exchange(tables, csvs, items, rows, emitted, mat, title, name, lore, k)
        for pos, j in enumerate(pool):
            slot = k*3+pos
            source = (81000, 86000, 91000, 25004, 25011)[slot]
            item = deepcopy(items[source])
            if k:
                cape = {4: (25309, 25307), 5: (25310, 25302), 6: (25212, 25306)}[depth][pos]
                _skin(item, items[cape])
            refund = ACCESSORY_SALVAGE[depth][k]
            item.update(Index=j, Localize=str(j), Rarity=quality, DropQuestIndex=[],
                        Group=f"Abyss{depth}_{rows[source]['Type']}_{pos}",
                        SubGroup="Special", Disassemble=1, DisassemblePrice=0,
                        DisassembleRewardIndex=mat, DisassembleRewardAmount=refund)
            _skill(item, [((4, 0, 6, 32, 2)[slot], 4+3*tier)])
            name = prefix + " " + ACCESSORIES[slot]
            detail = ("Attack", "Vitality", "Precision", "Swiftness", "Stamina recovery")[slot]
            source_text = "Only from the Unsetting Sun in Rift VI" if depth == 6 else f"Found in the {prefix} cache"
            lore = f"{detail}. {source_text}. Salvage for {refund} fragments."
            _emit(tables, csvs, rows[source], item, name, lore, emitted)
    for rarity in BONUS_TIERS[depth]:
        t = TIERS.index(rarity)
        if t < 3:
            continue
        for kind, set_name in enumerate(FAMILIES[depth][:2]):
            mat = _thread(depth, t, kind)
            title = set_name + " Thread"
            name = set_name + " Reliquary"
            lore = f"Weave 3 threads into one {rarity} {set_name} piece. Missing slots are chosen first."
            _exchange(tables, csvs, items, rows, emitted, mat, title, name, lore, 1)


def _relics(tables, csvs, items, rows, emitted):
    from . import returns
    for profile, j in RELICS.items():
        cloak = profile == 3
        source = 25004 if cloak else 86000
        item = deepcopy(items[source])
        name = RELIC_NAMES[profile]
        if cloak:
            _skin(item, items[25209])
            lore = "A map of the night sky. Night attack and a longer dodge. Salvage for 12 Eclipse Shreds."
            _skill(item, [(10, 10), (35, 6)])
        else:
            lore = "A bead of noon held in a golden ring. Flame and Burst power. Salvage for 6 Eclipse Splinters."
            _skill(item, [(7, 8), (19, 8)])
        lore = "Only from the Unsetting Sun in Rift VI. " + lore
        item.update(Index=j, Localize=str(j), Rarity="Chaos",
                    DropQuestIndex=[f"{returns.SUN}_0"], SubGroup="Special",
                    Group="Abyss6_" + ("Cape_0" if cloak else "Necklace_1"),
                    Disassemble=1, DisassemblePrice=0,
                    DisassembleRewardIndex=mats(6)[int(cloak)],
                    DisassembleRewardAmount=12 if cloak else 6)
        _emit(tables, csvs, rows[source], item, name, lore, emitted)


def _paths(depth):
    """Track ownership from actual sources, including cross-depth rewards."""
    lines = {}
    def record(j, quest):
        origin, offset = divmod(j - BASE, 20_000)
        if origin + 4 != depth:
            return
        tier, offset = divmod(offset, 2_000)
        line, grade = divmod(offset, 40)
        old, previews = lines.setdefault((tier, line), (grade, []))
        lines[tier, line] = (min(old, grade), previews)
        if quest not in previews:
            previews.append(quest)
    for d in MAIN:
        for profile in range(5):
            quest = 175000 + 100*(d-1) + profile
            picks = main_gear(d, profile)
            for rarity in BONUS_TIERS[d]:
                picks += bonus_gear(d, profile, rarity)
            for j in picks:
                record(j, quest)
    for slot in range(len(WORLD_WEAPONS)):
        for grade in range(WORLD_FIRST, 16):
            for j in world_gear(slot, grade):
                record(j, 176050 + slot*10)
    for (d, tier), old_lines in LEGACY_LINES.items():
        if depth == d:
            for line in old_lines:
                start = 11 if d == 4 and tier < 2 else 16
                active, previews = lines.get((tier, line), (start, []))
                lines[tier, line] = (min(start, active), previews)
    return lines


def apply(tables, csvs):
    """Extend the paired Unity/CSV views in memory. Called once per clean build."""
    items = {v["Index"]: v for v in tables["Item"]}
    if any(BASE <= j < LIMIT for j in items):
        raise ValueError("Expansion item range already populated")
    rows = {int(v["Index"]): v for v in csvs["Item"]}
    cell = {}
    for v in items.values():
        if v["Localize"].isdigit():
            cell.setdefault((int(v["Localize"]), v["Rarity"], v["Grade"]), v)
    _rebalance(items, cell)
    emitted = set()
    for rarity in TIERS[3:]:
        _localize(tables, csvs, "Rarity"+rarity, rarity, "")
    for depth in MAIN:
        _crafts(tables, csvs, items, rows, emitted, depth)
        for (tier, line), (start, quests) in sorted(_paths(depth).items(), key=lambda pair: (not pair[1][1], pair[0])):
            group = VARIANTS.get((depth, line), line)
            family = (_armor_family(line) if line >= 10 else
                      (OW_FAMILY if tier == 0 else HERO_FAMILY)[group])
            quality = TIERS[tier]
            root = _gear_id(depth, tier, line, 0)
            for g in range(start, 31):
                source = cell[family, TIERS[min(tier, 2)], g]
                item = deepcopy(source)
                item.update(Index=root+g, Localize=str(root), Group=f"Abyss{depth}_{group}",
                            DropQuestIndex=[str(q)+"_0" for q in quests],
                            UpgradeIndex=0, Compose=0, ComposeIndex=0)
                if g < 30 and g%5:
                    if item["UpgradeExp"] <= 0:
                        raise ValueError(("Empty upgrade cost", source["Index"]))
                    item["UpgradeIndex"] = root+g+1
                elif g < 30:
                    item["Compose"] = 2
                    _recipe(tables, item, root+g+1, 97200, g//5, 4*max(1,item["SellPrice"]))
                if line >= 10:
                    name, lore = _armor(item, cell, depth, tier, line)
                else:
                    name, lore = _weapon(item, cell, depth, tier, line)
                item.update(Rarity=quality, SubGroup=quality)
                _emit(tables, csvs, rows[source["Index"]], item, name, lore, emitted)
    # The Codex takes the first item at each grade. Keep the craftable
    # cache piece first so a rare alternative is never shown as required.
    _relics(tables, csvs, items, rows, emitted)
    _apex_floor(tables["Item"])


def _apex_floor(catalog):
    """Use the full class ladder when a reference undershoots it.

    A matching physical + elemental total is compared at the same grade.
    Keep the earned bonus caps fixed so existing perfect rolls stay perfect.
    Mythical gets one 5% step, Chaos two. Retain higher existing values.
    """
    from math import ceil
    ladder = {}
    def cap(w):
        return w["Lookup"]["BonusAttackPower"] + w["Lookup"]["BonusElementPower"]
    for w in catalog:
        if w["Category"] == 0 and w["Rarity"] == "Legendary":
            ladder.setdefault((w["Type"],w["Grade"]),[]).append(w)
    for w in catalog:
        if w["Category"] != 0 or w["Rarity"] not in TIERS[3:] or not BASE <= w["Index"] < LIMIT:
            continue
        refs = ladder[w["Type"],w["Grade"]]
        scale = 1.05 ** (TIERS.index(w["Rarity"])-2)
        # Both unrolled and max-rolled endpoints. The two transcendence
        # channels floor separately on Android, losing <2 in total.
        raw = max(_power(r) for r in refs) * scale
        perfect = max(_power(r)+cap(r) for r in refs) * scale - cap(w)
        attack = max(_power(w),ceil(max(raw,perfect))+2)
        growth = max(_tc(w),max(_tc(r) for r in refs)*scale)
        depth, offset = divmod(w["Index"] - BASE, 20_000)
        share = APEX[depth+4, (offset % 2000)//40][4]
        _attack(w,attack,growth,share)
