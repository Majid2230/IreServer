"""Offline pickup odds. The client supplies item definitions without enemy weights."""
from random import Random, choice, randrange


# Absolute chances per stage. Grade is the first upgrade step in each rank.
# Never synthesize a missing variant or add a second roll for a second boss.
CAMPAIGN_GRADES = (1, 6, 11, 16)  # D, C, B, A
CAMPAIGN_ODDS = {
    1: (60, 10,  0,  0),
    2: (50, 20,  5,  0),
    3: (40, 25, 15,  0),
    4: (30, 30, 15,  5),
    5: ( 0, 40, 30, 10),
    6: ( 0, 35, 30, 15),
}


def campaign_pools(cycle, offers, catalog):
    """Return (percentage, eligible IDs) pairs. An empty group means no drop."""
    ranks = {g: [] for g in CAMPAIGN_GRADES}
    supplies = []
    for index in dict.fromkeys(offers):
        item = catalog.info(index)
        if not item or not catalog.exists_in_items(index):
            continue
        if item["category"] in ("Weapon", "Armor"):
            grade = int(item["grade"])
            if grade in ranks:
                ranks[grade].append(index)
        else:
            supplies.append(index)

    weights = CAMPAIGN_ODDS[cycle]
    pools = []
    for grade, chance in zip(CAMPAIGN_GRADES, weights):
        if not chance:
            continue
        if ranks[grade]:
            pools.append((chance, ranks[grade]))
        elif pools:
            # Some specific maps stop at C or B before the rest of the cycle.
            weight, group = pools[-1]
            pools[-1] = (weight + chance, group)
    pools.append((100 - sum(w for w, _ in pools), supplies))
    return pools


def campaign_drop(cycle, offers, catalog):
    roll = randrange(100)
    for weight, pool in campaign_pools(cycle, offers, catalog):
        if roll < weight:
            return choice(pool) if pool else None
        roll -= weight


def campaign_prize(cycle, offers, catalog):
    if cycle != 6:
        return campaign_drop(cycle, offers, catalog)
    # One joint draw. All 62 regular NG+5 stages have C, B, A and supplies.
    # Pair weights yield 70/60/30/40% inclusion, no duplicate grade.
    pools = campaign_pools(cycle, offers, catalog)
    if [w for w, _ in pools] != [35,30,15,20] or not all(pool for _,pool in pools):
        raise ValueError("Incomplete NG+5 stage rewards")
    roll = randrange(100)
    for stop,i,j in ((35,0,1),(50,0,2),(60,1,2),(80,0,3),(95,1,3),(100,2,3)):
        if roll < stop:
            return [choice(pools[i][1]), choice(pools[j][1])]


def ore(cycle):
    """Six ore ranks, D through S+. Quantity and rank mapping are local choices."""
    if not 1 <= cycle <= 6:
        raise ValueError("Invalid ore tier")
    return 96500 + cycle - 1


def dungeon_ore(pool):
    # Match the highest Amber grade in the room preview (C, B, A).
    amber = max((i for i in pool if 97200 <= i <= 97202), default=None)
    if amber is None:
        raise ValueError("Dungeon missing Amber tier")
    return ore(2 + amber - 97200)


# Keep material placement independent of boss, chest and character RNG.
_materials = Random()


def ordinary_ids(points):
    """Scene roles are authoritative, including the protected actor in 5-11."""
    return {p["guid"] for p in points if p["type"] == "Monster" and
            not p.get("name", "").startswith("[Boss]") and
            not p.get("parent", "").startswith("KeyMother")}


def _shards(actors, rank, entry):
    # One carrier per five normal spawns, stochastically round the remainder.
    # Keep small rooms worthwhile and avoid filling the bag on large maps.
    if not actors:
        return
    count = min(4, max(1, (len(actors) + _materials.randrange(5)) // 5))
    for mob in _materials.sample(actors, count):
        # Same stackable reinforcement items as disassembly. No skill gems.
        family = _materials.choice((97002, 97102))
        mob["drop_items"].append(entry(family + 5 * rank()))


# Per stage, in basis points. One draw for a weapon, independent of
# the Lesser Amber and the existing shard, boss and chest placement.
PATROL_WEIGHTS = {
    1: (500,   0,   0,  0),
    2: (  0, 500,  25,  0),
    3: (  0, 500,  50,  0),
    4: (  0, 500,  50,  0),
    5: (  0, 500, 100,  0),
    6: (  0,1000, 200, 20),
}
_patrol = Random()
_dungeon = Random()


def patrol_weapon(row, catalog):
    roll = _patrol.randrange(10000)
    for grade, chance in zip(CAMPAIGN_GRADES, PATROL_WEIGHTS[row["level"]]):
        if roll < chance:
            # Some stages list armour only. Never borrow from another
            # difficulty or synthesize a rank missing from this preview.
            candidates = []
            for idx in dict.fromkeys(row["drop_items"]):
                item = catalog.info(idx)
                if (item and item["category"] == "Weapon" and item["rarity"] == "Normal"
                        and int(item["grade"]) == grade and catalog.exists_in_items(idx)):
                    candidates.append(idx)
            return _patrol.choice(candidates) if candidates else None
        roll -= chance
    return None


def campaign_materials(actors, points, row, catalog, entry):
    eligible = ordinary_ids(points)
    guards = [mob for mob in actors if mob["uid"] in eligible]
    if not guards:
        return
    cycle = row["level"]
    # D, D/C, C, C/B, B, B/A across NG through NG+5.
    _shards(guards, lambda: (cycle - 1 + _materials.randrange(2)) // 2, entry)
    amber = 97200 if _patrol.randrange(100) < (20 if cycle == 6 else 10) else None
    weapon = patrol_weapon(row, catalog)
    for idx in (amber, weapon):
        if idx is not None:
            # Spread pickups over different enemies. A two-enemy wave can
            # carry three items in its native per-enemy ItemData arrays.
            fewest = min(len(mob["drop_items"]) for mob in guards)
            carrier = _patrol.choice([mob for mob in guards if len(mob["drop_items"]) == fewest])
            carrier["drop_items"].append(entry(idx))


def dungeon_rank_weights(level):
    # D, C, B, A. UI grade increases every six player levels.
    if level <= 5:
        return (80, 20, 0, 0)
    if level <= 11:
        return (55, 35, 10, 0)
    return (0, 65, 30, 5)


def rank_dungeon_equipment(row, bosses, catalog, entry):
    """Change only the equipment slots of the saved dungeon reward.

    The first draw still selects materials and equipment categories. Keep
    its family wherever possible. A repeated family may have already won
    that exact rank, so use another available piece from the same category.
    """
    if not bosses:
        return
    weights = dungeon_rank_weights(row["level"])
    pools = {"Weapon": {}, "Armor": {}}
    for idx in dict.fromkeys(row["drop_items"]):
        item = catalog.info(idx)
        if item and item["category"] in pools and catalog.exists_in_items(idx):
            pools[item["category"]].setdefault(int(item["grade"]), []).append(idx)
    for boss in bosses:
        used = set()
        for slot, drop in enumerate(boss["drop_items"]):
            item = catalog.info(drop["item_index"])
            if not item or item["category"] not in pools:
                continue
            group = pools[item["category"]]
            # Rector's first armour band has no C variant. Normalize over
            # available grades, keeping the material outcome untouched.
            bands = [(grade, weight) for grade, weight in zip(CAMPAIGN_GRADES, weights)
                     if weight and any(i not in used for i in group.get(grade, ()))]
            if not bands:
                raise ValueError("Dungeon equipment has no eligible rank")
            roll = _dungeon.randrange(sum(weight for _, weight in bands))
            for grade, weight in bands:
                if roll < weight:
                    choices = [idx for idx in group[grade] if idx not in used]
                    same = [idx for idx in choices if catalog.info(idx)["localize"] == item["localize"]]
                    won = _dungeon.choice(same or choices)
                    boss["drop_items"][slot] = entry(won)
                    used.add(won)
                    break
                roll -= weight


def expedition_ambers(row):
    amber = [i for i in (97200,97201,97202) if i in row["drop_items"]]
    if not amber:
        raise ValueError("Dungeon missing Amber tier")
    return amber


def dungeon_materials(actors, points, row, entry):
    """Two patrol rooms per route. Budget units, then merge each carrier's stacks."""
    room = row["index"] % 10
    if room not in (1, 2):
        return
    eligible = ordinary_ids(points)
    guards = [mob for mob in actors if mob["uid"] in eligible]
    if not guards:
        raise ValueError("Missing expedition patrol")
    amber = expedition_ambers(row)
    weights = {1:(100,), 2:(75,25), 3:(60,35,5)}[len(amber)]
    _materials.shuffle(guards)
    # Stacks on one carrier always have the same ID, including in small maps.
    count = 12 if room == 1 else 13
    carriers = min(len(guards), count, _materials.randint(7,10))
    for j,item in enumerate(_materials.choices(amber, weights, k=carriers)):
        guards[j]["drop_items"].append(entry(item, count//carriers + int(j<count%carriers)))
    shard_count = _materials.randint(4,6)
    for j in range(shard_count):
        family = _materials.choice((97002,97102))
        guards[(carriers+j)%len(guards)]["drop_items"].append(entry(family + 5*(len(amber)-1)))


def personal_drops(actors, points, row, catalog, entry):
    """Each named knight has one personal pickup. Chaplains carry Rector materials."""
    labels = {p["guid"]:p.get("name","") for p in points}
    amber = expedition_ambers(row)[-1]
    for mob in actors:
        role = labels[mob["uid"]].removeprefix("[Boss] ").split(" (")[0]
        if role not in ("LostKnight", "GiantNocturn"):
            continue
        roll = _dungeon.randrange(100)
        if role=="GiantNocturn":
            mob["drop_items"]=[entry(97353 if roll < 65 else amber, 2)]
        elif roll >= 40:
            mob["drop_items"]=[entry(97351 if roll < 90 else amber, 2)]
        else:
            items=[i for i in row["drop_items"] if 56500 <= i <= 76515 and (i-56500)%5000 in (0,5,10,15)]
            if not items:
                raise ValueError("Sunken Knight without armour table")
            mob["drop_items"]=[entry(_dungeon.choice(items))]
            rank_dungeon_equipment(dict(row,drop_items=items),[mob],catalog,entry)
