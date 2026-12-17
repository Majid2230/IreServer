"""Original Bridge roster corrections and compatibility for legacy prize items."""
from copy import deepcopy

from . import gear, returns, rifts

BASE = 3_220_000
OW_WEAPON, OW_ARMOUR, OW_SHARD, HERO_WEAPON, HERO_ARMOUR, HERO_SHARD = range(BASE + 1, BASE + 7)
OFFERINGS = {d: BASE + 10 + d for d in (4, 5, 6)}
CHESTS = tuple(range(BASE + 25, BASE + 29))
SCROLLS = {BASE + 36: 110_000, BASE + 37: 150_000, BASE + 38: 190_000}
# Relative to level 95, 105 and 115, each scroll is worth one level.
# Appraisal weights use per-thousand cutoffs, just like other portable boxes.
ODDS = ((950, 50, 0), (800, 190, 10), (500, 470, 30), (200, 730, 70))
RARITIES = ("OtherWorldly", "Hero", "Legendary")

# Use the shared family localization keys. The original Legendary variants
# often have empty Group fields, so blacklisting named bosses would leak them.
# These are the common physical/status and single-element families of the four
# original weapons and the Ranger, Gladiator and four resistance armour sets.
_WEAPONS = {str(start + offset) for start in (30000, 35000, 40000, 45000)
            for offset in (0, 38, 88, 138, 188, 494, 994, 1494, 1994)}
_ARMOUR = {str(start + offset) for start in (55000, 60000, 65000, 70000, 75000)
           for offset in (0, 50, 150, 350, 550, 750)}


def appraisals(by_id):
    """Return an empty mapping for prior catalogs that lack the Bridge items."""
    if OW_WEAPON not in by_id:
        return {}
    # Ordinary equipment has only one Otherworldly variant at S+.
    # Heroic and Legendary pieces start at S and A, preserving the upgrade path.
    grades = {"OtherWorldly": 30, "Hero": 21, "Legendary": 16}
    gear_pools = {(rarity, category): [] for rarity in RARITIES for category in ("Weapon", "Armor")}
    shards = {"OtherWorldly": [], "Hero": []}
    for key, row in by_id.items():
        rarity, category = row["Rarity"], row["Category"]
        if category == "Shard" and rarity in shards:
            if key < gear.BASE or 3150100 <= key < 3150200:
                shards[rarity].append(key)
        elif (key < gear.BASE and (rarity, category) in gear_pools
              and int(row["Grade"]) == grades[rarity]
              and row["Localize"] in (_WEAPONS if category == "Weapon" else _ARMOUR)
              and row["Prefab"] not in ("", "None") and "Dummy" not in row["Prefab"]):
            gear_pools[rarity, category].append(key)
    pools = {}
    for rarity, ids in (("OtherWorldly", (OW_WEAPON, OW_ARMOUR, OW_SHARD)),
                        ("Hero", (HERO_WEAPON, HERO_ARMOUR, HERO_SHARD))):
        for key, prizes in zip(ids, (gear_pools[rarity, "Weapon"], gear_pools[rarity, "Armor"], shards[rarity])):
            pools[key] = [(1000, tuple(prizes))]
    for depth, key in OFFERINGS.items():
        # One ticket per selectable encounter. Group fights have a single card.
        pools[key] = [(1000, tuple(rifts.offering(depth, p) for p in returns.ORDER[depth]))]
    for key, weights in zip(CHESTS, ODDS):
        pools[key] = [(weight, tuple(gear_pools[tier, "Weapon"] + gear_pools[tier, "Armor"]))
                      for tier, weight in zip(RARITIES, weights) if weight]
    for key, options in pools.items():
        if (key not in by_id or sum(w for w, _ in options) != 1000
                or any(not pool or any(i not in by_id for i in pool) for _, pool in options)):
            raise ValueError(f"Invalid Bridge appraisal {key}")
    return pools


def restore_roster(tables, csvs):
    """Floor 30 points at Bronze Lyrius in every league in the supplied data."""
    for key, rows, index in (("Quest", tables["Quest"], "Index"),
                             ("Despair", tables["Despair"], "QuestIndex"),
                             ("CSV", csvs["Quest"], "Index")):
        for row in rows:
            league = int(row["QuestLevel"])
            if int(row[index]) != 270030 or not 2 <= league <= 5:
                continue
            boss = 300306 + 10000 * (league - 1)
            if key == "CSV":
                row["Monsters"] = row["Monsters"].replace("300306", str(boss))
            else:
                row["Monsters"] = [boss if i == 300306 else i for i in row["Monsters"]]
                row["Boss"] = boss


def apply(tables, csvs):
    """Keep old scrolls and unopened boxes usable without adding prize packages."""
    restore_roster(tables, csvs)
    items = {t["Index"]: t for t in tables["Item"]}
    rows = {int(t["Index"]): t for t in csvs["Item"]}
    emitted = set()

    def emit(idx, donor, name, description, **updates):
        if idx in rows:
            raise ValueError(f"Bridge item already exists {idx}")
        item = deepcopy(items[donor])
        item.update(Index=idx, Localize=str(idx), DropQuestIndex=[], **updates)
        gear._emit(tables, csvs, rows[donor], item, name, description, emitted)
        rows[idx] = csvs["Item"][-1]

    for start, tier, grade in ((OW_WEAPON, "Otherworldly", "S+"), (HERO_WEAPON, "Heroic", "S")):
        for offset, kind in enumerate(("Weapon", "Armour", "Skill Shard")):
            label = f"{tier} {kind}"
            detail = f"one {label}" if offset == 2 else f"one {grade} {label}"
            emit(start + offset, 163025 + 100 * offset, label + " Box",
                 f"Appraise for {detail}.")
    for (depth, key), number in zip(OFFERINGS.items(), ("IV", "V", "VI")):
        emit(key, 164002, "Rift " + number + " Offering",
             f"Appraise for one random Depth {number} summon shard. Campaign unlocks still apply.", Grade=25)
    for key, number, odds in zip(CHESTS, ("V", "VI", "VII", "VIII"), ODDS):
        chances = ", ".join(f"{name} {chance // 10}%" for name, chance in
                            zip(("Otherworldly", "Heroic", "Legendary"), odds) if chance)
        emit(key, 98865, "Unknown Chest " + number,
             f"Appraise for one weapon or armour piece. {chances}. Excludes boss equipment.", Grade=30)
    for (key, xp), number in zip(SCROLLS.items(), ("VI", "VII", "VIII")):
        emit(key, 96562, "Soldier's Scroll " + number,
             f"Use in Inventory to gain {xp:,} XP.", Grade=30, UpgradeExp=xp)
    appraisals(rows)
