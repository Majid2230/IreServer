"""Boss encounters for the solo expansion.

A row's Name and Resource bind real client action lists and animation events.
Display identities are localized separately. Keep these rows in the order of
the choreography in BossDance.cs. No existing Unity or server row is edited.
"""
from copy import deepcopy
from typing import NamedTuple


class Encounter(NamedTuple):
    model: int
    scene: int
    name: str
    clue: str
    hp: int
    physical: int
    magic: int
    element: str
    ailment: str
    weakness: str
    susceptible: str


# The two RaidbossMap scenes have a single key boss. Avoid Lyrius's second
# spawn, the inactive cards, and rigs with unbound action groups or capped AI.
RIFTS = (
    # The Drowned City
    Encounter(179053, 175105, "Neris of the Shoals",
              "She brought the drowned home by lantern. Leave the line of lights before the tide turns.",
              768000, 14700, 29600, "Wind", "Explosion", "Fire", "Stun"),
    Encounter(179066, 175206, "Torv the Sounder",
              "Three knocks on the hull. The middle of the sounding ring is quiet.",
              793000, 18900, 35800, "Electronic", "Stun", "Darkness", "Poison"),
    Encounter(19570, 175210, "The Breakwater",
              "All that remains of the harbor guard. Slip between the two gates as they fall.",
              834000, 48000, 0, "None", "Stun", "Electronic", "Weak"),
    Encounter(179046, 175104, "Vey of the Undertow",
              "Vey walks the old riverbed backwards. Step off your own reflection.",
              825000, 24100, 26000, "Darkness", "Poison", "Defense", "Explosion"),
    Encounter(179122, 175209, "The Drowned Bell",
              "Who still pulls the rope beneath the sea? The bell leaves one silent circle under its lip.",
              876000, 11200, 23200, "Wind", "Poison", "Fire", "Weak"),

    # The Last Foundry
    Encounter(179086, 175208, "Serit the Brand",
              "Her mark once freed a prisoner. Now it burns the long road between you.",
              901000, 9200, 37800, "Fire", "Explosion", "Wind", "Stun"),
    Encounter(179066, 175206, "Orren Nine Sparks",
              "Orren lost count of his apprentices. He still lays out three places at the anvil.",
              929000, 19600, 37800, "Electronic", "Stun", "Darkness", "Poison"),
    Encounter(19570, 175210, "The Last Crucible",
              "A thousand helms went into that shell. Stand inside the molten rim when it falls.",
              987000, 51900, 0, "None", "Explosion", "Wind", "Weak"),
    Encounter(179689, 175207, "The Cinder Bride",
              "A bridal train of sparks follows her. Watch the floor on both sides of her path.",
              982000, 9300, 35500, "Fire", "Explosion", "Defense", "Poison"),
    Encounter(179545, 175209, "Ashmouth",
              "It breathes through the broken chimneys. Sidestep the row of cooling embers.",
              1035000, 51500, 6300, "Wind", "Weak", "Electronic", "Stun"),

    # The Vanished Sun
    Encounter(179053, 175105, "Ophir the Blind",
              "Ophir hunts by the shadows of the living. Follow the gap through the broken crown.",
              1074000, 17200, 34800, "Darkness", "Weak", "Electronic", "Explosion"),
    Encounter(220018, 175207, "The Pale Comet",
              "A falling star followed the king home. Cross its path before the light returns.",
              1095000, 13600, 36800, "Electronic", "Stun", "Fire", "Weak"),
    Encounter(179066, 175206, "The Empty Throne",
              "The realm still kneels. First the court burns around you, then the seat itself.",
              1163000, 64500, 0, "None", "Stun", "Darkness", "Poison"),
    Encounter(179737, 175209, "The Astronomer",
              "She keeps a map of stars that never rose. Read the changing triangle at your feet.",
              1168000, 7900, 32900, "Darkness", "Poison", "Defense", "Explosion"),
    Encounter(179086, 175208, "The Unsetting Sun",
              "It is always noon at the end of the world. The dark heart of the halo will not stay safe.",
              1230000, 8100, 45300, "Fire", "Explosion", "Wind", "Weak"),
)

# Grade 1 values before the fifteen-step progression.
WORLDS = (
    Encounter(179545, 176000, "The Salt Collector",
              "It scrapes the names from drowned headstones. Cut across the white wake.",
              400000, 33700, 0, "None", "Weak", "Fire", "Stun"),
    Encounter(179689, 176030, "Mother of Coals",
              "The foundry calls its children home. Keep clear of the twin furnaces.",
              353000, 5450, 22900, "Fire", "Explosion", "Wind", "Weak"),
    Encounter(179737, 176040, "Keeper of Noon",
              "A bell rings for a sun no one can see. The first halo shelters those inside it.",
              292000, 3940, 16600, "Darkness", "Poison", "Electronic", "Explosion"),
)

# Unity serializes the enums numerically. The server tables use their names.
_ELEMENTS = {"None": -1, "Fire": 0, "Wind": 1, "Electronic": 2, "Darkness": 3}
_AILMENTS = {"None": -1, "Stun": 0, "Weak": 1, "Poison": 2, "Explosion": 3}
_RESIST = {"Defense": "DefensePower", "Fire": "FireResist", "Wind": "WindResist",
           "Electronic": "ElectronicResist", "Darkness": "DarknessResist"}


def _rift_no(depth, profile):
    if depth not in (4, 5, 6) or profile not in range(5):
        raise ValueError("Expected a depth 4-6 card and a profile in 0-4")
    return 5 * (depth - 4) + profile


def rift(depth, profile):
    n = _rift_no(depth, profile)
    enc = RIFTS[n]
    return 181000 + n, enc.name, enc.clue, enc.scene


def rift_level(depth, profile):
    return 173 + 2 * _rift_no(depth, profile)


def world(slot, grade):
    if slot not in range(len(WORLDS)) or grade not in range(1, 16):
        raise ValueError("Expected world 0-2 and grade 1-15")
    enc = WORLDS[slot]
    return 181100 + 20 * slot + grade, enc.name, enc.clue, enc.scene


def world_level(slot, grade):
    world(slot, grade)
    return 146 + 3 * (grade - 1)


def _stats(enc, step, level, is_world):
    if is_world:
        # A continuous ramp. Most of the increase comes from HP, avoiding a
        # sudden armor wall or an attack spike at the two reward boundaries.
        vitality = 1 + step * .051
        damage = 1 + step * .028
        hp = round(enc.hp * vitality)
        weak, middle, strong = 12900 + 370 * step, 25300 + 720 * step, 45600 + 980 * step
        fragile, sturdy = 49900 + 2180 * step, 171000 + 7650 * step
        stability = 57700 + step * 1820
        force = 2610 + step * 65
    else:
        hp = enc.hp
        damage = 1.0
        weak, middle, strong = 15600 + 220 * step, 30200 + 540 * step, 56700 + 650 * step
        fragile, sturdy = 100000 + 3150 * step, 433000 + 13000 * step
        stability = 51600 + step * 1520
        force = 2370 + step * 55
    values = dict(Level=level, MaxHP=hp, GroggyResist=round(hp * (.64 if is_world else .87)),
                  AttackPower=round(enc.physical * damage), ElementPower=round(enc.magic * damage),
                  AbnormalPower=round((10800 if is_world else 12400) * damage),
                  Stability=stability, Force=force)
    # Two ways in for each fight. The main weakness changes by identity.
    # The secondary opening preserves a useful neutral/physical route.
    second = "Fire" if enc.weakness == "Defense" else "Defense"
    if is_world and enc.model == 179545:
        second = "Defense"
    for kind, key in _RESIST.items():
        values[key] = weak if kind == enc.weakness else middle if kind == second else strong
    for kind in ("Stun", "Weak", "Poison", "Explosion"):
        values[kind + "Resist"] = fragile if kind == enc.susceptible else sturdy
    return values


def _actors():
    for n, enc in enumerate(RIFTS):
        depth, profile = 4 + n // 5, n % 5
        actor, name, clue, _ = rift(depth, profile)
        yield actor, enc, _stats(enc, n, rift_level(depth, profile), False)
    for slot, enc in enumerate(WORLDS):
        for grade in range(1, 16):
            actor, name, clue, _ = world(slot, grade)
            yield actor, enc, _stats(enc, grade - 1, world_level(slot, grade), True)


def apply(tables, csvs):
    """Append synchronized actors and localizations to both build inputs."""
    src = {int(x["Index"]): x for x in tables["Monster"]}
    dbsrc = {int(x["Index"]): x for x in csvs["Monster"]}
    locales = [tables["Localize_EN"]]
    if "Localize_EN" in csvs and csvs["Localize_EN"] is not locales[0]:
        locales.append(csvs["Localize_EN"])
    occupied = {str(row["Keyword"]) for loc in locales for row in loc}
    generated = []
    for actor, enc, values in _actors():
        if actor in src or actor in dbsrc or str(actor) in occupied:
            raise ValueError("Actor or text key already in use: %s" % actor)
        unity = deepcopy(src[enc.model])
        dbrow = dbsrc[enc.model].copy()
        for key in ("Name", "Resource", "Group", "Icon"):
            if unity[key] != dbrow[key]:
                raise ValueError("Incompatible actor template: %s" % enc.model)
        unity.update(Index=actor, Localize=str(actor),
                     ElementType=_ELEMENTS[enc.element], AbnormalType=_AILMENTS[enc.ailment])
        dbrow.update(Index=str(actor), Localize=str(actor),
                     ElementType=enc.element, AbnormalType=enc.ailment)
        for key, value in values.items():
            dst = unity if key in unity else unity["Ability"]
            dst[key] = type(dst[key])(value)
            dbrow[key] = str(value)
        generated.append((unity, dbrow, {"Keyword": str(actor), "Name": enc.name,
                                         "Contents": enc.clue, "Tooltip": enc.clue}))
    # The local Rift resolver expects a unique (resource, level) pair.
    used = [(row["Resource"], row["Level"]) for row in src.values()]
    used.extend((row["Resource"], row["Level"]) for row, _, _ in generated)
    for record, _, _ in generated[:len(RIFTS)]:
        if used.count((record["Resource"], record["Level"])) != 1:
            raise ValueError("Ambiguous Rift spawn: %s" % record["Index"])
    for unity, dbrow, words in generated:
        tables["Monster"].append(unity)
        csvs["Monster"].append(dbrow)
        for loc in locales:
            loc.append(words.copy())

