"""Joint Unity / offline promotion rules.

The 251 guide (187110), item groups, Compose counts, part descriptions and
98760..63 rank transitions survive. The source server's quantities do not.
Keep all economy choices here, independent of the order of the item table.
"""
from . import gear, rift_forge

# World Boss carvings with a corresponding normal equipment line. The Rift
# versions of Lyrius and Munin have their own distinct parts.
WORLD_PARTS = {176010: 98771, 176020: 98772, 176030: 98773}
ARMOR_PARTS = {
    "MorganSet": 97350, "LostKnightSet": 97351, "EasternAdvocateSet": 97352,
    "RectorSet": 97353, "SantaSet": 3160030, "LyriusSet": WORLD_PARTS[176010],
    "DainnSet": WORLD_PARTS[176020], "BloodwedSet": WORLD_PARTS[176030],
}
NAMED = {
    "DainnAxe": WORLD_PARTS[176020], "MorganHammer": 97350,
    "FalseGodBlade": 97370, "FalseGod_Head": 97370, "FalseGod_Gloves": 97370,
    "FalseGodLance": 97371, "FalseGod_Lower": 97371, "FalseGod_Boots": 97371,
    "FalseGodGauntlet": 97372, "FalseGodDual": 97372, "FalseGod_Upper": 97372,
}
for stem in ("Physical", "Fire", "Wind", "Electronic", "Darkness"):
    if stem != "Physical":
        NAMED[stem + "Hammer"] = 97350
    NAMED[stem + "Tachi"] = 97352
    NAMED[stem + "OneHand"] = 97353


def routes(row):
    for route in (row.get("RecipeRoutes") or row["DropQuestIndex"]).split(","):
        if route and route != "0_0":
            yield int(route.split("_")[0])


def families(items):
    # The MAX row usually has no route. Resolve the boss on the drop row
    # and carry it through higher ranks, including blank-Group Legendaries.
    by_key, by_group = {}, {}
    for idx, row in items.items():
        if idx >= gear.BASE or row["Category"] not in ("Weapon", "Armor"):
            continue
        group = row["Group"]
        if not group or group.startswith("MemoryOf"):
            continue
        if by_key.setdefault(row["Localize"], group) != group:
            raise ValueError(("Ambiguous equipment family", idx, group))
        for quest in routes(row):
            part = rift_forge.native_part(quest)
            if part and by_group.setdefault(group, part) != part:
                raise ValueError(("Conflicting Rift parts", idx, group))
    return by_key, by_group


def part_for(idx, row, by_key, by_group):
    if idx >= gear.BASE:
        if row["Group"] == "AwakenedBreakwater":
            return rift_forge.BREAKS[175602]
        for card in routes(row):
            if card in rift_forge.rifts.ALL_CARDS or 175600 <= card <= 175602:
                return rift_forge.part_for(card, idx)
        # Collections, statue-only and retired tracks have no farmable owner.
        return None
    group = row["Group"] or by_key[row["Localize"]]
    return by_group.get(group) or NAMED.get(group) or ARMOR_PARTS.get(group.split("_")[0])


# Promotion costs. Rarity follows the actual piece in the main slot, even
# when the ingredient comes from an earlier version of the same boss.
UNITS = {10: 1, 15: 3, 20: 6, 25: 9, 30: 2}
# Amber scales are in halves and boss parts in quarters. Round upward.
# Store Wounds as whole units because every equipment recipe needs at least one.
#                     Amber / 2, part / 4, Wounds
PROMOTION = {
    "Normal":         (1,  2, 1),
    "OtherWorldly":   (2,  4, 1),
    "Hero":           (4,  5, 2),
    "Legendary":      (6,  6, 3),
    "Mythical":       (8,  7, 4),
    "Chaos":          (10, 12, 5),
}


def promotion_cost(rarity, rank, boss):
    amber, parts, wounds = PROMOTION[rarity]
    if boss:
        return (UNITS[rank] * parts + 3) // 4, wounds
    base = 3 if rank == 25 else UNITS[rank]
    return (base * amber + 1) // 2, wounds


def requirements(idx, row, families_by_key):
    """Return the extra ingredients only. Compose includes the main item."""
    category = row["Category"]
    if category not in ("Weapon", "Armor", "Accessory", "Shard"):
        return None
    if category == "Shard" and row["Rarity"] != "Normal":
        return None  # 3 identical Otherworldly shards -> 1 Heroic shard
    rank = int(row["Grade"])
    if rank not in (5, 10, 15, 20, 25, 30):
        raise ValueError(("Unexpected composite grade", idx, rank))
    if rank == 5 or int(row["Compose"]) == 4:
        return []  # 4 inputs already fill the original ComposeConfirm panel.
    tier = min(3, rank // 5 - 2)
    count = UNITS[rank]
    amber = 97200 + tier
    part = part_for(idx, row, *families_by_key) if category in ("Weapon", "Armor") else None
    # S+ rarity conversions, skill shards and four-piece recipes keep
    # their previous ingredients. A normal accessory has no Wound slot.
    wounds = 1
    if rank != 30 and category != "Shard":
        count, wounds = promotion_cost(row["Rarity"], rank, bool(part))
    materials = [dict(Index=part or amber, Value=count)]
    if category in ("Accessory", "Shard"):
        return materials
    if rank == 30 and part:
        # Boss equipment keeps its two parts alongside the Refined Amber.
        materials.append(dict(Index=amber, Value=count))
    materials.append(dict(Index=98760 + tier, Value=wounds))
    return materials


def apply(items, recipes):
    """Apply after every content pack. Shared keys must have one exact cost."""
    indexed = {r["Index"]: r for r in recipes}
    known = families(items)
    costs = {}
    for idx, row in items.items():
        key = int(row["ComposeIndex"])
        if not key:
            continue
        recipe = indexed[key]
        cost = requirements(idx, row, known)
        if cost is not None:
            if costs.setdefault(key, cost) != cost:
                raise ValueError(("Conflicting shared recipe", idx, key))
            recipe["Materials"] = cost
        mats = recipe["Materials"]
        if int(row["Compose"]) + len(mats) > 4:
            raise ValueError(("ComposeConfirm slot overflow", idx, key))
        if any(m["Index"] not in items or m["Value"] < 1 for m in mats):
            raise ValueError(("Unavailable material", idx, key, mats))
        if len({m["Index"] for m in mats}) != len(mats):
            raise ValueError(("Duplicate material", idx, key))
        if recipe["ResultIndex"] not in items:
            raise ValueError(("Unknown result", idx, key))


def bake(tables, csvs):
    # Correct the two Morgan entries on the Advocate's preview and rolls.
    # Other ranks, other encounters and saved attempts use their own lists.
    advocate = {97350: 97352, 50200: 51200}
    for data in (tables, csvs):
        for q in data["Quest"]:
            if 215011 <= int(q["Index"]) <= 215013:
                if data is tables:
                    q["DropItems"] = [advocate.get(i, i) for i in q["DropItems"]]
                else:
                    q["DropItems"] = ",".join(str(advocate.get(int(i), i))
                                                for i in q["DropItems"].split(",") if i)
    items = {int(r["Index"]): r for r in csvs["Item"]}
    apply(items, tables["Recipe"])
    for unity in tables["Item"]:
        row = items[unity["Index"]]
        for key in ("Compose", "ComposeIndex", "Grade"):
            if unity[key] != int(row[key]):
                raise ValueError(("Client/server composition mismatch", unity["Index"], key))
