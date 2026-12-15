"""Solo Bridge milestones, appraisal pools and the character's one Despair slot."""
from copy import deepcopy
from random import choice

from . import gear, returns, rifts

LEAGUES = {6: "Abyssal", 7: "Infernal", 8: "Eclipse"}
BASE = 3_220_000
OW_WEAPON, OW_ARMOUR, OW_SHARD, HERO_WEAPON, HERO_ARMOUR, HERO_SHARD = range(BASE + 1, BASE + 7)
OFFERINGS = {d: BASE + 10 + d for d in (4, 5, 6)}
CHESTS = tuple(range(BASE + 25, BASE + 29))
SCROLLS = {BASE + 36: 110_000, BASE + 37: 150_000, BASE + 38: 190_000}
# Relative to level 95, 105 and 115, each scroll is worth one level.
# Appraisal weights use per-thousand cutoffs, just like other portable boxes.
ODDS = ((950, 50, 0), (800, 190, 10), (500, 470, 30), (200, 730, 70))
RARITIES = ("OtherWorldly", "Hero", "Legendary")
PASSIVES = ("Bloodlust", "Retaliation", "Last Stand", "Executioner",
            "Momentum", "Second Wind", "Predator", "Phantom")

MILESTONES = {}
for _league in LEAGUES:
    _n = _league - 6
    _offering = OFFERINGS[_league - 2]
    _prizes = (
        ((OW_WEAPON, 1), (OW_WEAPON, 2), (HERO_WEAPON, 1))[_n],
        ((OW_ARMOUR, 1), (HERO_ARMOUR, 1), (HERO_ARMOUR, 2))[_n],
        ((OW_SHARD, 1), (OW_SHARD, 2), (HERO_SHARD, 1))[_n],
        (97400, (2, 3, 5)[_n]), (97202, _n + 1),
        (_offering, 1), (_offering, 2), (BASE + 36 + _n, 1),
        (CHESTS[_n], 1), (CHESTS[_n + 1], 1),
    )
    for _floor, _prize in enumerate(_prizes, 1):
        MILESTONES[_league, 5 * _floor] = _prize


def status(player):
    """Do not create a partial Despair state on login or reset weekly unlocks."""
    st = player.get("despair", {})
    owned = st.get("passives", 0) & 255
    equipped = st.get("equipped", 0)
    if not 1 <= equipped <= 8 or not owned & (1 << (equipped - 1)):
        equipped = 0
    return st.get("fragments", 0), owned, equipped


def exchange(player, action, expected_balance=None):
    """Within the journal's save transaction. Only this function spends fragments."""
    if type(action) is not int or not 0 <= action <= 17:
        raise ValueError("Unknown Despair action")
    st = player.get("despair")
    if not st:
        return "Enter the Bridge first."
    if player.get("battle") or player.get("quests", {}).get("active") or st.get("active"):
        return "Finish your battle first."
    balance, owned, active = status(player)
    if action >= 9:
        selected = action - 9
        if selected and not owned & (1 << (selected - 1)):
            return "Unlock this shard first."
        st["equipped"] = selected
        return (PASSIVES[selected - 1] + " equipped.") if selected else "Despair slot cleared."
    if expected_balance is not None and (type(expected_balance) is not int or balance != expected_balance):
        return "Fragment balance changed. Try again."
    missing = [i for i in range(1, 9) if not owned & (1 << (i - 1))]
    if not missing:
        return "All eight shards unlocked."
    if action and action not in missing:
        return "Already unlocked."
    cost = 200 if action else 100
    if balance < cost:
        return f"Need {cost - balance} more fragments."
    selected = action or choice(missing)
    st.update(fragments=balance - cost, passives=owned | (1 << (selected - 1)))
    if not active:
        st["equipped"] = selected
        return PASSIVES[selected - 1] + " unlocked and equipped."
    return PASSIVES[selected - 1] + " unlocked."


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


def apply(tables, csvs):
    """Bake matching client and server items, preview packages and tooltips."""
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
                 f"Appraise for {detail}. Earned on the Bridge of Despair.")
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
    existing = {int(t["Index"]) for t in tables["Package"] + csvs["Package"]}
    for (league, floor), (item, quantity) in MILESTONES.items():
        index = 140000 + 1000 * (league - 1) + floor
        if index in existing or item not in rows:
            raise ValueError(f"Invalid Bridge milestone {index}")
        tables["Package"].append(dict(Index=index, RewardType=4, ItemIndex=item, RewardAmount=quantity))
        csvs["Package"].append(dict(Index=str(index), Name=f"Bridge {LEAGUES[league]} {floor}", RewardType="Item",
                                    RewardAmount=str(quantity), ItemIndex=str(item), LevelUp="0"))
