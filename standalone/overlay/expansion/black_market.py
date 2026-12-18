"""Shared Black Market catalogue and per-rotation draw rules."""
HERO_OFFERS = (203100, 203101)
HERO_INTERVAL = 200


def draw(pool, count, previous, rng):
    """Roll once for the full shop. Never roll once per slot."""
    regular = [i for i in pool if i not in HERO_OFFERS]
    rare = [i for i in HERO_OFFERS if i in pool]
    rng.shuffle(regular)
    offers = regular[:count]
    if rare and offers and rng.randrange(HERO_INTERVAL) == 0:
        offers[rng.randrange(len(offers))] = rng.choice(rare)
    if set(offers) == set(previous) and len(regular) > count:
        slot = next(k for k, i in enumerate(offers) if i not in HERO_OFFERS)
        offers[slot] = regular[count]
    return offers


def bake(tables, csvs):
    from . import bridge_rewards, rift_forge

    unity, server = tables["PremiumShop"], csvs["PremiumShop"]
    client = {r["Index"]: r for r in unity}
    data = {int(r["Index"]): r for r in server}
    labels = {r["Keyword"]: r["Name"] for r in tables["Localize_EN"]}
    keys = {r["Index"]: str(r["Localize"]) for r in tables["Item"]}
    order = max(r["Order"] for r in unity)

    def add(index, template, item, qty, price):
        nonlocal order
        if index in client or index in data or item not in keys:
            raise ValueError(("Invalid Black Market offer", index, item))
        order += 1
        values = dict(Index=index, RewardAmount=qty, RewardIndex=item, BuyPrice=price)
        row = dict(client[template], **values, Order=order)
        row["BuyPrice"] = float(price)
        client[index] = row
        unity.append(row)
        name = labels[keys[item]]
        if item in (97027, 97127):
            name = "S+ " + name
        data[index] = dict(data[template], Name=name,
                           **{k: str(v) for k, v in values.items()})
        server.append(data[index])

    add(203000, 202050, 97027, 3, 350000)
    add(203001, 202065, 97127, 3, 350000)
    # Derive stable product IDs from the part, independent of boss order.
    for card, (part, _, _) in sorted(rift_forge.PARTS.items(), key=lambda kv: kv[1][0]):
        depth = (card - 175000) // 100 + 1
        price = 150 if card == 175508 else {4: 60, 5: 90, 6: 120}[depth]
        add(203010 + part - 3160000, 201075, part, 3, price)
    add(HERO_OFFERS[0], 201061, bridge_rewards.HERO_WEAPON, 1, 500)
    add(HERO_OFFERS[1], 201061, bridge_rewards.HERO_ARMOUR, 1, 500)
