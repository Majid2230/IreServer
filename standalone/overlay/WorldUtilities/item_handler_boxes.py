"""Local box appraisal and forge pools for build 251.

The archive supplies item definitions and localized descriptions but no original
drop tables. Use the advertised probabilities where listed. Where noted,
mixed prizes use local tier weights. Draw uniformly within each tier.
No default reward for an unknown box.
"""
import csv
from functools import lru_cache
from pathlib import Path

from expansion import bridge_rewards, festival, forgotten, gear, return_gear, salvage


WEAPONS = ("Gauntlet", "Blade", "Lance", "Dual")
ARMOR = ("Head", "Upper", "Lower", "Gloves", "Boots")
JEWELRY = ("Ring", "Necklace", "Bracelet")
STONES = ("WeaponUpgrade", "ArmorUpgrade")
EQUIPMENT = ("Weapon", "Armor")
# Localize_EN 128320, 128330 and 128340 name the included sets explicitly.
DUST = ("FireExposion", "WindPoison", "ElectronicStun", "DarknessWeak")
RIFT_WEAPON = DUST + ("Rifthound", "ShadowSoldier", "LyriusBlade", "OldKing'sBlade",
                      "AkerLance", "VidarHammer", "OverwatchGauntlet", "MuninDual",
                      "FireOnlyTachi", "RectorOneHand")
EXPANSION_WEAPON = ("MorganHammer", "PhysicalTachi", "PhysicalOneHand")
RIFT_ARMOR = ("FaintSet_", "LyriusShadowSet_", "OldKingSet_", "GateKeeperSet_",
              "EasternAdvocateShadowSet_", "MuninShadowSet_", "RectorShadowSet_")
EXPANSION_ARMOR = ("MorganSet_", "LostKnightSet_", "EasternAdvocateSet_", "RectorSet_")
RARE_ARMOR = ("GoldenDarknessResistSet_", "BloodDarknessResistSet_")
AMBER = (97200, 97201, 97202, 97203)
FERONIA = (97250, 97251)
RIFT_MATERIALS = tuple(range(97300, 97331, 3))
EXPANSION_MATERIALS = tuple(range(97350, 97354))


@lru_cache(maxsize=1)
def pools(path):
    """Return box and shop pools with integer probability weights per thousand."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    by_id = {int(row["Index"]): row for row in rows}
    with Path(path).with_name("SystemData_Localize_EN.csv").open(encoding="utf-8-sig", newline="") as f:
        labels = {row["Keyword"]: row["Name"] for row in csv.DictReader(f) if row["Name"]}
    from expansion import relic_gear
    candidates = []
    # Follow real upgrade links backwards. IDs need not be consecutive, and
    # some rarities only exist at one grade. Never cross a rank or rarity.
    predecessor = {}
    for idx, row in by_id.items():
        # Grade-only boxes would otherwise include the new gear.
        # Expansion rewards use explicit tables below and in the Rift handler.
        if (relic_gear.BASE <= idx < relic_gear.LIMIT or 3150000 <= idx < 3151000 or gear.BASE <= idx < gear.LIMIT
                or return_gear.BASE <= idx < return_gear.LIMIT or forgotten.BASE <= idx < forgotten.LIMIT):
            continue
        if row["Type"] == "Box" or row["Localize"] not in labels:
            continue
        if row["Category"] == "Expendable" and row["Type"] not in STONES:
            continue
        if "Dummy" in row["Prefab"]:
            continue  # broken gear is a recipe material, never a normal prize
        if row["Group"] in ("MemoryOfTheDainn", "MemoryOfTheUdaeus"):
            continue  # unsellable memory actors, not the playable armor
        if row["Category"] in EQUIPMENT and row["Prefab"] not in ("", "None"):
            grade, destination = int(row["Grade"]), int(row["UpgradeIndex"] or 0)
            target = by_id.get(destination)
            if (grade % 5 and target and int(target["Grade"]) == grade + 1
                    and all(row[k] == target[k] for k in ("Category", "Type", "Group", "Rarity", "Localize"))):
                predecessor[destination] = min(idx, predecessor.get(destination, idx))
        candidates.append((idx, row["Category"], row["Type"], row["Group"],
                           row["Rarity"], int(row["Grade"]), row["Prefab"]))

    def rank_start(idx):
        while idx in predecessor:
            idx = predecessor[idx]
        return idx

    @lru_cache(maxsize=None)
    def select(category, low, high=None, *, types=(), groups=(), rarity="", exclude=()):
        # Util.GetItemGradeColor uses 1–5 D, 6–10 C, ... 26–30 S+.
        # Keep one ticket per original endpoint, awarding its first legal
        # upgrade step. Explicit prizes, broken gear and non-gear stay as listed.
        caps = range(low, (high or low) + 1, 5)
        categories = (category,) if isinstance(category, str) else category
        return tuple(rank_start(idx) for idx, cat, kind, group, quality, grade, prefab in candidates
                     if cat in categories and grade in caps
                     and (not types or kind in types) and (not rarity or quality == rarity)
                     and (not groups or group.startswith(groups)) and not group.startswith(exclude)
                     and (cat not in EQUIPMENT or (prefab and prefab != "None")))

    boxes, products = {}, {}

    def put(key, base, *special, target=boxes):
        weights = [(1000 - sum(w for w, _ in special), base), *special]
        if any(not pool or weight <= 0 or any(i not in by_id for i in pool)
               for weight, pool in weights):
            raise ValueError(f"Empty or invalid appraisal pool for {key}")
        target[key] = weights

    def shop(key, base, *special):
        put(key, base, *special, target=products)

    def common(category, low, high=None, types=()):
        return select(category, low, high, types=types, rarity="Normal",
                      exclude=EXPANSION_WEAPON + EXPANSION_ARMOR + RARE_ARMOR)

    def special_weapon(grade):
        return select("Weapon", grade, groups=RIFT_WEAPON + EXPANSION_WEAPON)

    def jewelry(low, high=None):
        return select("Accessory", low, high, types=JEWELRY)

    def stones(low, high, types=STONES):
        return select("Expendable", low, high, types=types)

    # Fixed-grade inventory boxes and the specialized set boxes.
    for n, grade in enumerate(range(5, 31, 5)):
        put(163000 + 5*n, common("Weapon", grade))
        put(163050 + 5*n, select("Weapon", grade, groups=RIFT_WEAPON))
        put(163080 + 2*n, select("Weapon", grade, groups=EXPANSION_WEAPON))
        put(163100 + 5*n, common("Armor", grade))
        put(163150 + 5*n, select("Armor", grade, groups=RIFT_ARMOR + EXPANSION_ARMOR))
        put(163200 + 5*n, jewelry(grade))
        put(163300 + 5*n, select("Shard", grade))
        put(164200 + 5*n, tuple(i for i, row in by_id.items()
                                if "Dummy" in row["Prefab"] and int(row["Grade"]) == grade))
        for start, kind in zip((98950, 98960, 98970), JEWELRY):
            put(start + n, select("Accessory", grade, types=(kind,)))
        if n < 3:
            for start, kind in zip((98980, 98985, 98990),
                                   ("ShardOffensive", "ShardDefensive", "ShardAssisted")):
                put(start + n, select("Shard", grade, types=(kind,)))
    if 163226 in by_id:
        put(163226, select("Accessory", 30, types=JEWELRY, rarity="Normal"))
        put(163326, select("Shard", 30, rarity="Normal"))
    for n, kind in enumerate(WEAPONS):
        put(163030 + n, common("Weapon", 30, types=(kind,)),
            (100, select("Weapon", 30, types=(kind,), rarity="OtherWorldly",
                         groups=("Physical", "Fire", "Wind", "Electronic", "Darkness"),
                         exclude=DUST)))
    put(163079, select(EQUIPMENT, 30, groups=RIFT_WEAPON + RIFT_ARMOR))
    put(163099, select(EQUIPMENT, 30, groups=EXPANSION_WEAPON + EXPANSION_ARMOR))

    # Variable-grade equipment and material boxes.
    for category, ranges in (
        ("Weapon", ((164005, 5, 15), (164007, 10, 20), (164010, 10, 25), (164011, 10, 25),
                    (164012, 20, 25), (164140, 10, 15), (164150, 15, 20), (164160, 20, 25))),
        ("Armor", ((164015, 5, 15), (164017, 10, 20), (164020, 10, 25), (164021, 10, 25),
                   (164022, 20, 25), (164170, 10, 15), (164180, 15, 20), (164190, 20, 25))),
        (EQUIPMENT, ((164030, 20, 25), (164032, 10, 25), (164033, 10, 25))),
    ):
        for key, low, high in ranges:
            put(key, common(category, low, high))
    for key, grade in ((164031, 25), (164034, 30), (164039, 20)):
        put(key, common(EQUIPMENT, grade), (30, special_weapon(grade)))
    if festival.NEW_YEAR_BOX in by_id:
        normal_s_plus=common(EQUIPMENT,30)
        if not normal_s_plus or any(by_id[i]["Rarity"]!="Normal" or
                                    not 26<=int(by_id[i]["Grade"])<=30 for i in normal_s_plus):
            raise ValueError("Invalid New Year equipment pool")
        put(festival.NEW_YEAR_BOX, normal_s_plus)
    for n, low, high in ((0, 5, 15), (5, 10, 20), (10, 10, 25), (11, 10, 25)):
        put(164040 + n, jewelry(low, high))
        put(164060 + n, select("Shard", low, high))
        put(164080 + n, stones(15, 20) if n == 11 else stones(low, high))
    put(164092, stones(15, 30))
    put(164093, stones(10, 25, ("WeaponUpgrade",)))
    put(164096, stones(10, 25, ("ArmorUpgrade",)))
    for start, element in ((164100, "Fire"), (164110, "Wind"), (164120, "Electronic"), (164130, "Darkness")):
        for n, grade in enumerate((15, 20)):
            put(start + n, select("Weapon", grade, groups=(element,), rarity="Normal"))
    put(164300, (81000, 86000, 91000))
    put(164301, (81001, 86001, 91001))
    put(164302, (25004, 25011))
    put(164000, common(EQUIPMENT, 5, 15) + jewelry(5, 15) + select("Shard", 5, 15) + stones(5, 15))
    put(164003, RIFT_MATERIALS)
    put(164004, EXPANSION_MATERIALS)
    for key, start in ((164001, "Deep "), (164002, "Deeper "), (164006, "Deepest ")):
        offerings = {key for key, name in labels.items() if name.startswith(start)}
        put(key, tuple(i for i, row in by_id.items() if 97510 <= i <= 97610 and row["Localize"] in offerings))

    # Named boxes from crafting and events.
    for n, kind in enumerate(ARMOR):
        put(97385 + n, select("Armor", 15, groups=("Animus_",), types=(kind,), rarity="Normal"))
    for n, (quality, low) in enumerate((("Normal", 10), ("OtherWorldly", 15), ("Hero", 20), ("Legendary", 20))):
        put(97760 + n, select(EQUIPMENT, low, 30, rarity=quality))
    for key, grade in ((98800, 10), (98801, 15)):
        put(key, select("Armor", grade, groups=("SantaSet_",), rarity="Normal"))
    put(98810, (96200,) + AMBER + FERONIA)
    for n in range(4):
        put(98850 + 5*n, common(EQUIPMENT, 10 + 5*n))
    for key, group in ((160000, ("Rifthound",)), (160003, ("ShadowSoldier",)),
                       (160006, ("FaintSet_",)), (160009, ("LyriusBlade",)), (160012, DUST)):
        put(key, select(EQUIPMENT, 10, 20, groups=group))
    # The catalog calls Heroic/Legendary Deathly results rare. Rolling
    # individual rows equally gave each one a 20% chance per appraisal.
    def deathly(key, types):
        def tier(rarity):
            return select(EQUIPMENT, 10, 20, groups=("FalseGod",), types=types, rarity=rarity)
        put(key, tier("OtherWorldly"), (30, tier("Hero")), (10, tier("Legendary")))

    for n, types in enumerate((("Blade", "Head", "Gloves"), ("Lance", "Lower", "Boots"),
                               ("Gauntlet", "Dual", "Upper"))):
        deathly(160020 + n, types)
    put(160040, AMBER + FERONIA + (97370, 97371, 97372, 97400, 96200))
    for n, kind in enumerate(WEAPONS + ARMOR):
        deathly(160050 + n, (kind,))
    # Roll the tier before the item so adding variants doesn't make the
    # special prize practically guaranteed. 10% event, 3% complimentary.
    for key in (160100, 160101):
        put(key, AMBER + FERONIA + (96200,), (100, select(EQUIPMENT, 30,
            groups=EXPANSION_WEAPON + RIFT_WEAPON + RIFT_ARMOR + EXPANSION_ARMOR)))

    # Shop products can reference a portable box but promise different
    # quantities, equipment ranges and chances in Localize_EN.
    shop(126300, common(EQUIPMENT, 15, 20) + jewelry(15, 20) + select("Shard", 15, 20)
         + stones(15, 20) + AMBER + (97250, 96200, 98760, 96520, 96521, 96523, 96524),
         (30, select(EQUIPMENT, 15, 20, groups=RIFT_WEAPON + EXPANSION_WEAPON + RIFT_ARMOR + EXPANSION_ARMOR)))
    shop(126301, boxes[164000][0][1] + (97250, 98810) + RIFT_MATERIALS + EXPANSION_MATERIALS)
    shop(126302, (97200,))
    shop(126303, (97400,))
    shop(126310, common("Weapon", 15, 25))
    shop(126330, common("Armor", 15, 30))
    for key in (126320, 126321, 126322):
        shop(key, common("Weapon", 15, 30), (30, special_weapon(15)))
    for key in (126340, 126341, 126342):
        shop(key, common("Armor", 15, 30), (30, special_weapon(15)),
             (100, select("Armor", 15, 30, groups=RARE_ARMOR, rarity="Normal")))
    for key in (126350, 126360, 126361, 126362):
        shop(key, stones(20, 30, ("WeaponUpgrade",)))
    for key in (126355, 126365, 126366, 126367):
        shop(key, stones(20, 30, ("ArmorUpgrade",)))
    for key in (126370, 126371, 126380):
        shop(key, select("Shard", 15, 25))
    for key, low, high, special_grade, ow, hero in ((126390, 10, 25, 15, 5, 0), (126391, 15, 30, 15, 30, 0),
                                                    (126392, 20, 30, 20, 50, 10), (126393, 25, 30, 20, 100, 30)):
        extras = [(ow, select(EQUIPMENT, special_grade, rarity="OtherWorldly"))]
        if hero:
            extras.append((hero, select(EQUIPMENT, special_grade, rarity="Hero")))
        shop(key, common(EQUIPMENT, low, high), *extras)
    shop(129041, common("Armor", 15, 30))
    for n, kind in enumerate(WEAPONS):
        shop(129045 + n, common("Weapon", 15, 30, (kind,)),
             (30, select("Weapon", 15, groups=RIFT_WEAPON, types=(kind,))))
    for key, targets in gear.APPRAISALS.items():
        if key in by_id:
            put(key, targets)
    boxes.update(bridge_rewards.appraisals(by_id))
    boxes.update(salvage.appraisals(by_id))
    from expansion.field_parcel import CHESTS
    for key, pool in CHESTS.items():
        if key in by_id:
            put(key, pool)
    return boxes, products


def draw(path, drop_idx, rng, product=None, *, inventory=()):
    boxes, shop = pools(path)
    weights = shop.get(product, boxes.get(drop_idx))
    if not weights:
        return None
    roll = rng.randrange(1000)
    for weight, pool in weights:
        if roll < weight:
            amount = 1
            if product == 126302:
                amount = rng.randint(50, 300)
            elif product == 126303:
                amount = rng.randint(3, 15)
            elif product in (126350, 126355, 126360, 126361, 126362, 126365, 126366, 126367):
                amount = 3
            if drop_idx in salvage.RELICS and product is None:
                return salvage.prize(drop_idx,pool,inventory,rng)
            if product is None and drop_idx in gear.REWOVEN:
                pool = gear.choose_missing(pool, inventory)
            if drop_idx in gear.jewel_boxes(6) and product is None:
                pool = gear.prefer_missing(pool, inventory)
            return rng.choice(pool), amount
        roll -= weight
    raise ValueError(f"Invalid box weights for {drop_idx}")
