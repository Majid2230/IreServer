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
MAIN = {4: (1, 0), 5: (1, 2), 6: (2, 1)}
GRADES = {4: (11, 16), 5: (16, 21), 6: (16, 21)}
# Weapon A, weapon B, physical set, elemental set, helm.
BONUS = {
    "Legendary": ((0, 1, 2, 3), (4, 5, 6)),
    "Mythical": ((4, 6), (5,)),
    "Chaos": ((0, 2), (1, 3)),
}
BONUS_TIERS = {4: ("Legendary",), 5: ("Mythical",), 6: ("Mythical", "Chaos")}
SETS = ((10, 11, 12, 13, 14), (15, 16, 17, 18, 19), (20,))
JEWELRY_COST = {4: 10, 5: 14, 6: 18}
CLOAK_COST = {4: 22, 5: 32, 6: 42}


def _gear_id(depth, tier, line, grade):
    return BASE + 20_000 * (depth - 4) + 2_000 * tier + 40 * line + grade


def main_gear(depth, profile):
    """Ordered entries only. Append six jewelry boxes and two materials."""
    if profile not in range(5):
        raise ValueError("Unknown Rift profile")
    out = []
    for side, tier in enumerate(MAIN[depth]):
        # Only the four older classes are used in the OW weapon-only pools.
        # Hammer first appears at Heroic in the new tracks.
        tracks = (
            ((0, 1, 2, 3), (4, 5, 6, 7)) if side == 0 else ((2,), (3,))
        ) + tuple((w,) + slots for w, slots in zip((1, 6, 4), SETS))
        out.extend(_gear_id(depth, tier, line, grade)
                   for line in tracks[profile] for grade in GRADES[depth])
    return out


def bonus_gear(depth, profile, rarity):
    if profile not in range(5) or rarity not in BONUS_TIERS[depth]:
        return []
    return [_gear_id(depth, TIERS.index(rarity), line, 16)
            for line in (BONUS[rarity] + SETS)[profile]]


def mats(depth):
    """Splinter and Shred, respectively."""
    n = 3_090_000 + depth * 10
    return n, n+1


def jewel_boxes(depth):
    return tuple(v+100 for v in mats(depth))


def jewelry(depth):
    n = mats(depth)[0] + 200
    return (n, n+1, n+2), (n+3, n+4)


def is_regalia(index):
    return 3_090_240 <= index <= 3_090_264 and index % 10 < 5


def craft_depth(index):
    """Only crafting from the new world materials requires a first win."""
    return next((depth for depth in MAIN if index in mats(depth)), None)


def _thread(depth, tier, set_index):
    return mats(depth)[0] + 300 + 2 * (tier - 3) + set_index


REWOVEN = {
    _thread(d, TIERS.index(r), s) + 100: tuple(bonus_gear(d, s+2, r))
    for d in (5, 6) for r in BONUS_TIERS[d] for s in range(2)
}
APPRAISALS = {
    **{box: pool for d in MAIN for box, pool in zip(jewel_boxes(d), jewelry(d))},
    **REWOVEN,
}
EXCHANGES = {
    # price, result, input count (including the selected material)
    **{m: (520*(d-3), b, cost)
       for d in MAIN
       for m, b, cost in zip(mats(d), jewel_boxes(d), (JEWELRY_COST[d], CLOAK_COST[d]))},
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
    4: ("Breakwater", "Undertow", "Bell Diver", "Tideglass"),
    5: ("Crucible", "Cinder Bride", "Ashmouth", "Sunforge"),
    6: ("Hollow Crown", "Astronomer", "Unsetting Sun", "Eclipse"),
}
ARMOR_DESCRIPTIONS = {
    4: ("Iron from the pilings of a flooded gate. Its weight holds the wearer against a gale.",
        "Thread spun from the pale hair of the drowned. It tightens in the dark.",
        "A green bell with the clapper removed. Something inside still rings."),
    5: ("The furnace walls remember every blow of the smith's hammer.",
        "Born white as linen, this hammered veil drank the last fires of the court.",
        "Ash sifts from its teeth whenever a lie is spoken."),
    6: ("The royal guard stood and waited long after the throne went cold.",
        "Each silver rivet marks a star visible only during the eclipse.",
        "An empty crown of light. Its shadow points toward the vanished sun."),
}
# Weapon rows contain a name, an item family to borrow the visual assets
# from, a new element and status, the share of elemental attack, and lore.
# Physical=-1, Fire=0, Wind=1, Lightning=2, Night=3.
# None=-1, Stun=0, Curse=1, Poison=2, Burst=3.
WEAPONS = {
    4: (
        ("Saltwind", 35994, 1, 2, .70, "The glass edge is clear enough to watch the tide turn inside it."),
        ("Pearl Knuckles", 31100, 1, 2, .55, "The stones inside rattle like teeth shaken loose by the sea."),
        ("Floodtide", 42250, 1, -1, .72, "Still bound with a rope from the last ship to enter the harbor."),
        ("The Two Shallows", 47300, 1, 3, .56, "Twins named for the reefs where Neris gathered her first pearls."),
        ("Stormwall", 755150, 2, -1, .67, "Its copper face carries the scorch marks of a thousand storms."),
        ("Sounding Hammer", 50150, 2, 0, .56, "A sounding weight, raised from the floor of a drowned city."),
        ("Squall Tachi", 51150, 2, 1, .68, "The first stroke calls the clouds. The second sets them loose."),
        ("Keelbreaker", 36600, 2, 0, .44, "Its tip leaves a wake of blue sparks."),
    ),
    5: (
        ("Emberbrand", 35494, 0, -1, .82, "A newborn blade bearing the thumbprint of its maker."),
        ("Kiln Fists", 30600, 0, 3, .72, "The furnace breathes through the seams of the iron."),
        ("Branding Lance", 40600, 0, 3, .85, "Serit's mark is burned into its haft, too hot to touch."),
        ("Coal and Clinker", 45600, 0, 3, .62, "Two knives quenched in the same drop of blood."),
        ("Hearthkeeper", 755050, 0, -1, .75, "Carried through the foundry before the coals were lit."),
        ("Nine Sparks", 50150, 2, 0, .54, "A smith died for each of its nine brass studs."),
        ("Cinder Tachi", 51050, 0, 1, .74, "The train of a wedding gown smolders along the edge."),
        ("White Heat", 36600, 2, 0, .67, "A filament of molten silver hums down the fuller."),
    ),
    6: (
        ("Ophir's Blindfold", 38982, 3, 2, .65, "Ophir cut away the dawn with a strip of blackened silver."),
        ("Pale Grasp", 31600, 2, 0, .68, "The last light of the comet runs between the knuckles."),
        ("Long Night", 42100, 3, 1, .75, "At sunset its shadow reaches all the way to the throne."),
        ("Perihelion", 46600, 2, 0, .70, "One edge follows the other in the orbit of a vanished star."),
        ("Occultation", 755200, 3, -1, .84, "Raise the black disk to hide the stars."),
        ("Falling Star", 50250, 2, 0, .64, "Three smiths pulled a living star from the ice and gave it weight."),
        ("Night Meridian", 51200, 3, 1, .78, "A line drawn in the dark for the lost to follow."),
        ("Afterimage", 36494, 2, -1, .58, "A streak of silver hangs in the air long after each cut."),
    ),
}
APEX = {
    (5, 4): ("Door of the Kiln", 755050, 0, -1, 1., "A shield cut from the door that sealed the first flame."),
    (5, 5): ("The Ninth Thunder", 50150, 2, 0, .62, "After the ninth blow, Orren waited in vain for the echo."),
    (5, 6): ("Vow of Ash", 51250, 0, 1, .80, "The last vow the bride spoke before she turned to cinders."),
    (6, 4): ("Veil of Totality", 755250, 3, 1, .55, "At the instant of totality the shield becomes as light as smoke."),
    (6, 5): ("Skyfall", 50150, 2, 0, .75, "A meteor pinned to the end of a staff of ironwood."),
    (6, 6): ("Midnight Arc", 51200, 3, -1, 1., "Its edge follows the curve of an invisible moon."),
    (6, 0): ("Last Horizon", 37100, 3, 2, .88, "A seam between day and night. The horizon bleeds when it opens."),
    (6, 1): ("The Broken Hours", 31600, 2, 0, .62, "Opals from the comet's heart tick in the palms."),
    (6, 2): ("Spindle of Dusk", 42100, 3, 1, .84, "Upon this point the heavens turned."),
    (6, 3): ("Dawn and Ruin", 46600, 2, 3, .63, "Forged a heartbeat apart on either side of the eclipse."),
}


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
        if line == 4 and status < 0:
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
        scale = .84 if before < 0 <= status else 1.10 if status < 0 <= before else 1.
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
    _attack(item, _power(ref)*scale, _tc(ref)*scale, share)
    item["Ability"].update(ElementType=element, AbnormalType=status)
    # The saved bonus roll is additional to combat stats. Keep the same
    # cap proportions as the source tier with the new split.
    ratio = (.24, .25, .25, .25, .25)[tier]
    for field in ("AttackPower", "ElementPower", "AbnormalPower"):
        item["Lookup"]["Bonus"+field] = _round(_raw(item)[field]*ratio)
    # A tier-specific passive, distinct from the character's rolled skills.
    _skill(item, [((16+status) if status >= 0 else (7+element), 3+tier+g//6)])
    return name, lore


# Calibrate by five-piece totals against physical, elemental and hybrid
# endgame benchmarks. The fitted curve at earlier grades comes from the
# corresponding Rift shadow piece. Source A favors stability, B resistance.
_ARMOR_SHAPE = {
    4: ((31_600, 9_450, 9_200, 15_900, 6_300, 10_100),
        (17_700, 7_100, 9_200, 21_300, 6_500, 27_000),
        (3_400, 1_700, 1_600, 4_900, 1_300, 4_700)),
    5: ((32_750, 9_100, 14_400, 5_500, 11_100, 9_300),
        (17_450, 7_650, 27_200, 6_000, 20_300, 10_600),
        (3_900, 1_560, 4_800, 5_100, 1_250, 1_800)),
    6: ((32_000, 9_500, 6_800, 8_800, 14_500, 11_200),
        (17_600, 7_350, 10_900, 5_800, 21_900, 26_700),
        (3_600, 1_800, 5_000, 1_700, 3_900, 1_800)),
}
_ARMOR_SKIN = {
    4: (56500, 57200, 57100), 5: (56450, 57000, 56700), 6: (55100, 55750, 56400),
}
_ARMOR_SKILLS = {
    4: ((38, 5, 1, 25, 3), (14, 12, 22, 20, 32), (22, 2)),
    5: ((5, 38, 25, 37, 1), (11, 13, 23, 20, 35), (23, 39)),
    6: ((25, 5, 38, 37, 3), (13, 14, 21, 20, 24), (21, 33)),
}
_FIELDS = ("DefensePower", "Stability", "FireResist", "WindResist", "ElectronicResist", "DarknessResist")


def _armor_family(line):
    kind, slot = divmod(line-10, 5)
    return (57000, 57200, 57100)[kind] + slot*5000


def _armor(item, cell, depth, tier, line):
    kind, slot = divmod(line-10, 5)
    _skin(item, cell[_ARMOR_SKIN[depth][kind]+slot*5000, "Legendary", 30])
    weight = (0.19, 0.31, 0.23, 0.12, 0.15)[slot] if kind != 2 else 1.
    scale = (1/1.21**2, 1/1.21, 1., 1.05, 1.05**2)[tier]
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
        _exchange(tables, csvs, items, rows, emitted, mat, title, name, lore, k)
        for pos, j in enumerate(pool):
            slot = k*3+pos
            source = (81000, 86000, 91000, 25004, 25011)[slot]
            item = deepcopy(items[source])
            if k:
                cape = {4: (25309, 25307), 5: (25310, 25302), 6: (25212, 25306)}[depth][pos]
                _skin(item, items[cape])
            refund = _round(cost*(2/7 if k else 1/3))
            item.update(Index=j, Localize=str(j), Rarity=quality, DropQuestIndex=[],
                        Group=f"Abyss{depth}_{rows[source]['Type']}_{pos}",
                        SubGroup="Special", Disassemble=1, DisassemblePrice=0,
                        DisassembleRewardIndex=mat, DisassembleRewardAmount=refund)
            _skill(item, [((4, 0, 6, 32, 2)[slot], 4+3*tier)])
            name = prefix + " " + ACCESSORIES[slot]
            detail = ("Attack", "Vitality", "Precision", "Swiftness", "Stamina recovery")[slot]
            lore = f"{detail}. Found in the {prefix} cache. Salvage for {refund} fragments."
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


def _paths(depth):
    """Collect reachable grade starts and previews, without orphan tracks."""
    lines = {}
    for profile in range(5):
        quest = 175000 + 100*(depth-1) + profile
        picks = main_gear(depth, profile)
        for rarity in BONUS_TIERS[depth]:
            picks += bonus_gear(depth, profile, rarity)
        for j in picks:
            offset = j-BASE-(depth-4)*20_000
            tier, offset = divmod(offset, 2_000)
            line, grade = divmod(offset, 40)
            old, previews = lines.setdefault((tier, line), (grade, []))
            lines[tier, line] = (min(old, grade), previews)
            if quest not in previews:
                previews.append(quest)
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
        for (tier, line), (start, quests) in sorted(_paths(depth).items()):
            family = (_armor_family(line) if line >= 10 else
                      (OW_FAMILY if tier == 0 else HERO_FAMILY)[line])
            quality = TIERS[tier]
            root = _gear_id(depth, tier, line, 0)
            for g in range(start, 31):
                source = cell[family, TIERS[min(tier, 2)], g]
                item = deepcopy(source)
                item.update(Index=root+g, Localize=str(root), Group=f"Abyss{depth}_{line}",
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
