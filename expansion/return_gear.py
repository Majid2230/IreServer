"""The native equipment families carried by the returning Rift encounters.

The ID block is separate from the first fifteen expansion encounters. A track
is 40 IDs wide, with one ID per grade. Each boss has two 400-ID banks so it
can grant the same item in different rarities without sharing upgrade paths.
"""
from copy import deepcopy
from math import ceil
from typing import NamedTuple

from . import gear


BASE = 3_120_000
LIMIT = 3_150_000


class Armory(NamedTuple):
    # Native specimen IDs, NOT localization keys. Some are different, e.g.
    # Rifthound Burst Gauntlet 32300 uses localization key 32133.
    lower: tuple
    top: tuple


def _suit(helm):
    return tuple(helm + slot*5000 for slot in range(5))


FAINT = _suit(56088)
KING = _suit(56400)
KLAUS = _suit(56550)
GATE = _suit(56700)
DEATHLY = gear.MOT + _suit(56800)

# Each encounter has one top weapon or five matching pieces. Mot is the
# exception and carries the four Deathly weapons and all five armor pieces
# in both tiers. No part of a set is assigned to another encounter.
HOUND = Armory((32300, 37200, 42200, 47200), (37150,))
SOLDIER = Armory((42250, 47250, 47300), (42300,))
DUST = Armory((36600, 41600, 46600), (31600,))
_ORIGINAL = {
    (4, 5): HOUND,
    (4, 6): SOLDIER,
    (4, 7): Armory(FAINT, FAINT),
    (4, 8): Armory(KING, (38982,)),
    (4, 9): DUST,
    (4, 10): Armory((), KLAUS),
    (5, 5): Armory(KING, (39050,)),
    (5, 6): DUST,
    (5, 7): Armory(GATE, (43982,)),
    (5, 8): HOUND,
    (5, 9): SOLDIER,
    (5, 10): Armory((), FAINT),
    (5, 11): Armory((), KLAUS),
    (6, 5): Armory((50250,), (50250,)),
    (6, 6): Armory((34000,), (34000,)),
    (6, 7): Armory((51250,), (51250,)),
    (6, 8): Armory(DEATHLY, DEATHLY),
}

# Archive the old tracks under their existing IDs. Keep their forge paths
# available to owners without offering the retired fights or their rewards.
_RETIRED = {(4,8):(5,5), (4,9):(5,6), (5,8):(4,5), (5,9):(4,6), (5,10):(4,7)}
PROFILES = {key:pool for key,pool in _ORIGINAL.items() if key not in _RETIRED}
PROFILES.update({
    (4,11):Armory(_suit(55900), (39100,)),
    (4,12):Armory(_suit(56050), (180070,)),
    (5,13):Armory((), ()),
    (5,12):Armory(_suit(56450), (50000,)),
})
CHAOS_HAMMER = 3139200
_NEW = {(4,11):3136000,(4,12):3136800,(5,12):3138400}
_WEAPONS = {
    39100:"Dainn's Giant Axe", 180070:"Bloodwed's Blade", 50000:"Morgan's Hammer",
    32300: "Rifthound Burst Gauntlet", 37200: "Rifthound Burst Sword",
    42200: "Rifthound Burst Lance", 47200: "Rifthound Dual Burst",
    37150: "Rifthound Sword", 42250: "Shadow Wind Lance",
    47250: "Shadow Dual Wind", 47300: "Shadow Dual Fume",
    42300: "Shadow Fume Lance", 31600: "Surge Gauntlet",
    36600: "Surge Sword", 41600: "Surge Lance", 46600: "Dual Surge",
    38982: "Tarnished Sword", 39050: "King's Sword", 43982: "Aker's Spear",
    50250: "Vidar's Mace", 34000: "Overwatch Gauntlet", 51250: "Western Dusk",
    37400: "Deathly Sword", 32400: "Deathly Gauntlet",
    42400: "Deathly Lance", 47400: "Deathly Dual",
}
_SUITS = {55900:"Dainn's",56050:"Bloodwed's",56450:"Morgan's",56088: "The Faint's", 56400: "King's", 56550: "Klaus's",
          56700: "Gatekeeper's", 56800: "Deathly"}
_SLOTS = ("Helm", "Cuirass", "Cuisses", "Gloves", "Boots")


def _name(specimen):
    if specimen in _WEAPONS:
        return _WEAPONS[specimen]
    slot, rest = divmod(specimen - 55000, 5000)
    return _SUITS[55000 + rest] + " " + ("Crown" if specimen == 56800 else _SLOTS[slot])


def signature(depth, profile):
    if (depth, profile) == (6, 8):
        return "Deathly Arsenal"
    if (depth,profile)==(5,13): return "Breaker Jewels"
    first = PROFILES[depth, profile].top[0]
    return _SUITS[first] + " Set" if first in _SUITS else _name(first)


def _bank(depth, profile, top):
    if (depth,profile) in _NEW:
        return _NEW[depth,profile]+int(top)*400
    return BASE + (depth-4)*6000 + (profile-5)*800 + int(top)*400


def _picks(depth, profile, top):
    bank = _bank(depth, profile, top)
    return [bank + i*40 + 16 for i in range(len(PROFILES[depth, profile][int(top)]))]


# Additional lower rarities use disjoint blocks. Never reinterpret an
# item already carried by an existing character or a suspended attempt.
_LOWER = {(4,5):3140000,(4,6):3140400,(4,7):3140800,(4,10):3141200,
          (4,11):3141600,(4,12):3142000,(5,5):3142400,(5,6):3142800,
          (5,7):3143200,(5,11):3143600,(5,12):3144000,
          (6,5):3144400,(6,6):3144800,(6,7):3145200,(6,8):3145600}


def _common(depth,profile):
    armory=PROFILES[depth,profile]
    pool=armory.lower or armory.top
    if (depth,profile)==(5,5): pool=pool+(38982,)
    return pool


def main_gear(depth, profile):
    if (depth,profile)==(5,13):
        return []
    pool=_picks(depth, profile, False) if depth < 6 else []
    # The old King's Tarnished Sword keeps its own Codex page and ID.
    if (depth,profile)==(5,5): pool.append(_bank(4,8,True)+16)
    root=_LOWER[depth,profile]
    return pool+[root+40*k+16 for k in range(len(_common(depth,profile)))]


def bonus_gear(depth, profile, rarity):
    if (depth,profile)==(5,13):
        return list(gear.KERR_MYTH) if rarity=="Mythical" else []
    if (depth,profile)==(5,12) and rarity=="Chaos": return [CHAOS_HAMMER+16]
    if (depth, profile) not in PROFILES or rarity not in gear.BONUS_TIERS[depth]:
        return []
    return _picks(depth, profile, rarity == gear.BONUS_TIERS[depth][-1])


def _tracks():
    yield CHAOS_HAMMER,5,12,"Chaos",50000
    for (depth,profile),root in _LOWER.items():
        for i,specimen in enumerate(_common(depth,profile)):
            yield root+40*i,depth,profile,gear.TIERS[depth-4],specimen
    for (depth, profile), armory in {**_ORIGINAL,**PROFILES}.items():
        for top, pool in enumerate(armory):
            rarity = gear.TIERS[depth - 3 + top]
            for line, specimen in enumerate(pool):
                root = _bank(depth, profile, top) + 40*line
                dest = _RETIRED.get((depth,profile),(depth,profile))
                yield root, dest[0], dest[1], rarity, specimen


_TRACKS = {root: specimen for root, _, _, _, specimen in _tracks()}


# Family lookup stays independent of the shared card's primary character.
_FAMILY = {root:(d,p) for root,d,p,_,_ in _tracks()}


_RARITIES = {root:tier for root,_,_,tier,_ in _tracks()}


def rarity(index):
    return _RARITIES[index - index % 40]


def family(index):
    return _FAMILY.get(index - index % 40)


def title(index):
    return _name(_TRACKS[index - index % 40])


def is_armor(index):
    return _TRACKS[index - index % 40] not in _WEAPONS


def _floor(value, tier):
    # The client floors physical and elemental growth separately. Apply the
    # two-point headroom at *each* step so Chaos also beats the corresponding
    # Mythical at every shared plus level, even after rounding.
    for _ in range(tier - 2):
        value = ceil(value*1.05) + 2
    return value


def _weapon(item, family, tier, ladder):
    """Keep the native split, status and silhouette while matching the class floor."""
    ability = item["Ability"]
    raw = gear._raw(item)
    lookup = item["Lookup"]
    if family == 51250:
        # Western Shadow mirrors the Eastern Advocate's pure Flame with pure Night.
        ability["ElementType"] = 3
        gear._skill(item, [(10, 5 + tier + item["Grade"]//5), (35, 3 + tier)])
    if tier < 3:
        return
    scale = 1.05 ** (tier - 2)
    refs = ladder[item["Type"], item["Grade"]]
    share = raw["ElementPower"] / gear._power(item)
    total = _floor(max(gear._power(r) for r in refs), tier)
    growth = max(gear._tc(r) for r in refs)*scale
    gear._attack(item, total, growth, share)
    # Separate bonus caps must survive Android's two-channel rounding. Keep
    # both bare and maximum-roll totals one full rarity step above Legendary.
    best = max(gear._power(r) + r["Lookup"]["BonusAttackPower"] +
               r["Lookup"]["BonusElementPower"] for r in refs)
    cap = _floor(best, tier) - total
    lookup["BonusElementPower"] = gear._round(cap*share)
    lookup["BonusAttackPower"] = cap - lookup["BonusElementPower"]
    raw["AbnormalPower"] = float(gear._round(raw["AbnormalPower"]*scale))
    ability["TcAbnormalPower"] = gear._fp(ability["TcAbnormalPower"]*scale)
    lookup["BonusAbnormalPower"] = gear._round(lookup["BonusAbnormalPower"]*scale)


def _armor(item, tier, neighbors=None, fallback=False):
    scale = 1/1.21 if fallback else 1.10 ** max(0, tier - 2)
    raw = gear._raw(item)
    for field in gear._FIELDS:
        # Every stock Faint slot loses defenses at A3. Interpolate only
        # the returning version between A2 and A4, preserving the originals.
        base = (sum(gear._raw(v)[field] for v in neighbors)/2
                if neighbors else raw[field])
        value = gear._round(base*scale)
        raw[field] = value if field == "Stability" else float(value)
        key = "Tc" + field
        item["Ability"][key] = gear._fp(item["Ability"][key]*scale)


def apply(tables, csvs):
    """Create only obtainable equipment, with paired server and Unity rows."""
    from . import rifts, returns
    if set(PROFILES) != set(returns.ROSTER):
        raise ValueError("Every rematch must have its own armory")
    items = {row["Index"]: row for row in tables["Item"]}
    if any(BASE <= j < LIMIT for j in items):
        raise ValueError("Returning Rift equipment already present")
    rows = {int(r["Index"]): r for r in csvs["Item"]}
    cells, ladder = {}, {}
    for j, item in items.items():
        rarity, grade = item["Rarity"], item["Grade"]
        if j < gear.BASE:
            cells.setdefault((item["Localize"], rarity, grade), item)
        if item["Category"] == 0 and rarity == "Legendary":
            ladder.setdefault((item["Type"], grade), []).append(item)
    emitted = set()
    gear._exchange(tables,csvs,items,rows,emitted,gear.SEAL,"Broken Seal","Breaker's Reliquary",
                   f"Collect {gear.EXCHANGES[gear.SEAL][2]} Broken Seals from Kerr for one Mythical accessory.",0)
    seal = tables["Item"][-2]
    seal["DropQuestIndex"]=[f"{returns.KERR}_0"]
    csvs["Item"][-2]["DropQuestIndex"]=seal["DropQuestIndex"][0]
    # A little less direct power than a pure jewel. Each gains a second
    # matching passive. Keep the old variants intact for existing saves.
    for tier,pool in enumerate((gear.KERR_JEWELS,gear.KERR_FINE,gear.KERR_MYTH),1):
        for pos,j in enumerate(pool):
            source=(81000,86000,91000)[pos]
            item=deepcopy(items[source])
            item.update(Index=j, Localize=str(j), Group="Breaker_"+str(pos), Rarity=gear.TIERS[tier],
                        DropQuestIndex=[f"{returns.KERR}_0"] if tier==3 else [], SubGroup="Special", Disassemble=1,
                        DisassemblePrice=0,DisassembleRewardIndex=gear.SEAL,DisassembleRewardAmount=1+tier)
            name=("Breaker Ring","Void Necklace","Dusk Bracelet")[pos]
            first,second=((4,10),(0,5),(6,2))[pos]
            gear._skill(item,[(first,30+2*tier),(second,6+2*tier)])
            lore=("Physical and Night attack.","Vitality and defence.","Critical rate and stamina recovery.")[pos]
            lore += f" Defeat Kerr in Rift V or compose {gear.ACCESSORY_COST} Broken Seals." if tier==3 else " Legacy item. Kerr now drops the Mythical version in Rift V."
            gear._emit(tables,csvs,rows[source],item,name,lore,emitted)

    for root, depth, profile, rarity, specimen in _tracks():
        tier = gear.TIERS.index(rarity)
        # Native axe and Memory blade lack Legendary data. Use same-grade
        # dual-channel blade budgets with the original assets and channels.
        template={39100:36600,180070:36100}.get(specimen,specimen)
        source_key = items[template]["Localize"]
        source_tier = gear.TIERS[min(tier, 2)]
        route = f"{rifts.index(depth, profile)}_0"
        name = _name(specimen)
        lore = f"Depth {depth} / {rifts.return_name(depth, profile)}."
        if specimen == 51250:
            lore += " The sun has set on the western edge. Its blade strikes with pure Night."
        for grade in range(16, 31):
            # Dainn, Bloodwed and Klaus lack OW versions. Preserve the
            # suit's appearance and resistance split using its Heroic donor,
            # and take the upgrade cost/slots from the corresponding OW slot.
            fallback = tier==0 and (source_key, source_tier, 16) not in cells
            source = cells[source_key, "Hero" if fallback else source_tier, grade]
            item = deepcopy(source)
            if fallback:
                slot=(specimen-55000)//5000
                assert 0<=slot<5 and item["Category"]==1
                native=cells[str(gear._armor_family(10+slot)),source_tier,grade]
                for k in ("UpgradeExp","SellPrice","MinShardSlot","MaxShardSlot","LimitShardSlot",
                          "TranscendenceIndex","TranscendenceEXP","TranscendenceGold"):
                    item[k]=native[k]
            item.update(Index=root+grade, Localize=str(root), Group=f"Return_{specimen}",
                        Rarity=rarity, SubGroup=rarity, DropQuestIndex=[route],
                        UpgradeIndex=0, Compose=0, ComposeIndex=0)
            if grade < 30 and grade % 5:
                if item["UpgradeExp"] <= 0:
                    raise ValueError(("Empty returning upgrade cost", source["Index"]))
                item["UpgradeIndex"] = root + grade + 1
            elif grade < 30:
                item["Compose"] = 2
                gear._recipe(tables, item, root + grade + 1, 97200,
                             grade//5, 4*max(1, item["SellPrice"]))
            if item["Category"] == 0:
                if specimen in (39100,180070):
                    orig=items[specimen]
                    gear._skin(item,orig)
                    # Keep the equippable Wind icon when the actor-only icon is a placeholder.
                    if specimen==180070: item["IconName"]=source["IconName"]
                    ability=item["Ability"]
                    for key in ("ElementType","AbnormalType"):ability[key]=orig["Ability"][key]
                    share=.4 if specimen==39100 else .5
                    gear._attack(item,gear._power(source),gear._tc(source),share)
                    lookup=item["Lookup"]
                    cap=lookup["BonusAttackPower"]+lookup["BonusElementPower"]
                    lookup["BonusElementPower"]=gear._round(cap*share)
                    lookup["BonusAttackPower"]=cap-lookup["BonusElementPower"]
                _weapon(item, specimen, tier, ladder)
            else:
                neighbors = None
                if specimen in FAINT and grade == 18:
                    neighbors = (cells[source_key, source_tier, 17],
                                 cells[source_key, source_tier, 19])
                _armor(item, tier, neighbors, fallback)
            gear._emit(tables, csvs, rows[source["Index"]], item, name, lore, emitted)
