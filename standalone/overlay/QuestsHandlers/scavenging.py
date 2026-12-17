"""Solo campaign and chest odds. The client supplies item IDs without weights."""
from random import choice, randrange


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
