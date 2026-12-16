"""Rift part drops, accessory/armour progression and encounter tuning, Edition 33."""
from copy import deepcopy

from . import gear, rifts, returns, bosses, return_gear

# Each new part uses an existing material icon. A returning creature keeps
# its original ingredient, including across depths. Western is not Eastern.
PARTS = {
    175300: (3160000, "Neris's Lantern Glass", 97321),
    175301: (3160001, "Torv's Sounding Pin", 97318),
    175302: (3160002, "Breakwater Plate", 97306),
    175303: (3160003, "Vey's Silver Fin", 97303),
    175304: (3160004, "Drowned Bell Clapper", 97312),
    175400: (3160010, "Serit's Brand", 97309),
    175401: (3160011, "Orren's Sparkstone", 97321),
    175402: (3160012, "Crucible Slag", 97306),
    175403: (3160013, "Cinder Bride's Petal", 97327),
    175404: (3160014, "Ashmouth's Fang", 97300),
    175500: (3160020, "Ophir's Crown Shard", 97309),
    175501: (3160021, "Pale Comet Core", 97321),
    175502: (3160022, "Throne Seal", 97306),
    175503: (3160023, "Astronomer's Lens", 97330),
    175504: (3160024, "Unsetting Sun's Halo", 97312),
    175310: (3160030, "Klaus's Frost Seal", 97306),
    175507: (3160031, "Western Shadow's Edge", 97324),
    175508: (3160032, "Mot's Death Sigil", 97330),
}
BREAKS = {card: spec[0] for card, spec in PARTS.items()}
BREAKS.update({
    175305: 97300, 175311: 98772, 175312: 98773, returns.KERR: gear.SEAL,
    175405: 97309, 175407: 97315, 175412: 97350,
    175411: 3160030, 175505: 97318, 175506: 97321,
    # Restored challenge and the two old cards with a shard-only pool.
    175050: 3160030, 175150: 3160030, 175250: 3160030, 175003: 97309, 175004: 97312,
    # The introductory fights use the first three Drowned City models.
    175600: 3160000, 175601: 3160001, 175602: 3160002,
})


WING_PARTS = {(4,6):97303, (4,7):97306, (5,6):97312}


def native_part(card):
    # Every rank of the original eleven Rift families uses the same part.
    if 175000 <= card <= 175210 and card % 100 <= 10:
        return 97300 + 3 * (card % 100)
    return None


def part_for(card, item):
    return WING_PARTS.get(return_gear.family(item), BREAKS[card])


def _materials(tables, csvs, items, rows):
    emitted = set()
    for card, (ident, title, source) in PARTS.items():
        d, p = rifts.ALL_CARDS[card]
        boss = returns.ROSTER[d, p].name if p >= 5 else bosses.rift(d, p)[1]
        routes = [f"{c}_0" for c, mat in BREAKS.items() if mat == ident]
        assert ident not in items and str(ident) not in emitted
        part = deepcopy(items[source])
        part.update(Index=ident, Group="", Localize=str(ident), DropQuestIndex=routes)
        lore = f"Break a part of {boss}. Pair with the Wound for your current rank to promote matching equipment from C MAX onward."
        gear._emit(tables, csvs, rows[source], part, title, lore, emitted)
    # The preview and the regular pool both list the part. This gives an
    # alternative to carving if a player kills the boss before a break.
    for db in (tables, csvs):
        for q in db["Quest"]:
            key = int(q["Index"])
            if key not in BREAKS or int(q["QuestLevel"]) != 1:
                continue
            parts = [BREAKS[key]]
            if key in rifts.RETURNS:
                d,p = rifts.RETURNS[key]
                parts.extend(WING_PARTS[d,k] for k in returns.members(d,p)[1:])
            for ingredient in parts:
                if db is tables:
                    if ingredient not in q["DropItems"]:
                        q["DropItems"].append(ingredient)
                elif str(ingredient) not in q["DropItems"].split(","):
                    q["DropItems"] += "," + str(ingredient)
    recipes = {recipe["Index"]: recipe for recipe in tables["Recipe"]}
    used = set()
    for j, item in items.items():
        if not gear.BASE <= j < return_gear.LIMIT or item["Category"] not in (0, 1) or item["Grade"] != 25:
            continue
        cards = [int(x.split("_")[0]) for x in item["DropQuestIndex"]]
        owners = [c for c in cards if c in rifts.ALL_CARDS]
        if not owners:  # retired equipment and statue-only pieces retain amber
            continue
        card, = owners
        recipe = recipes[item["ComposeIndex"]]
        assert recipe["ResultIndex"] == j+1 and recipe["Materials"] == [dict(Index=97200, Value=5)]
        recipe["Materials"] = [dict(Index=part_for(card,j), Value=1)]
        used.add(card)
    assert used == set(rifts.ALL_CARDS) - {returns.KERR}


def _gear(items, rows):
    # The 39 S+ jewelry pairs have 32/34 intrinsic points. Carry +2 per
    # tier forward. Heroic accessories themselves use random bonuses.
    for d, points in ((4, 38), (5, 40), (6, 42)):
        jewels, _ = gear.jewelry(d)
        for j, skill in zip(jewels, (4, 0, 6)):
            gear._skill(items[j], [(skill, points)])
    gear._skill(items[gear.RELICS[4]], [(7, 21), (19, 21)])
    for j, item in items.items():
        if not gear.BASE <= j < return_gear.LIMIT or item["Category"] not in (0, 1, 2):
            continue
        tier = gear.TIERS.index(item["Rarity"])
        extra = max(0, tier-2)
        if gear.is_regalia(j):
            # Cloaks retain their smaller utility passives and up to three
            # rolls. Both cloaks and jewelry pick up a built-in slot per tier.
            n = 4+tier
            item.update(MinShardSlot=n, MaxShardSlot=n, LimitShardSlot=n)
        elif extra:
            assert item["LimitShardSlot"] == 8
            for field in ("MinShardSlot", "MaxShardSlot"):
                item[field] = min(8, item[field]+extra)
            if item["Category"] == 1 and j >= return_gear.BASE:
                # Returning sets inherited exactly the Legendary passives.
                active = [s for s in item["Lookup"]["SkillPoints"] if s["Type"] >= 0]
                if active:
                    for k in range(extra*2):
                        active[k % len(active)]["Value"] += 1
        for key in ("MinShardSlot", "MaxShardSlot", "LimitShardSlot"):
            rows[j][key] = str(item[key])


# These are the actors resolved by the server at each recommended level,
# not the low-depth species IDs reused in the quest columns.
BASE = {
    175600:182000, 175601:182001, 175602:182002,
    175000:179000, 175001:179010, 175002:179020, 175003:179030, 175004:179040, 175050:179120,
    175100:179003, 175101:179013, 175102:179023, 175103:179033, 175104:179043, 175105:179053, 175150:179121,
    175206:179066, 175207:179076, 175208:179086, 175209:179096, 175210:179136, 175250:179122,
}


def curve():
    # Percent increases, deliberately leaving stagger thresholds and
    # susceptibility alone. Depth II steps up when the king appears.
    for card, actor in BASE.items():
        if card >= 175600:
            pair = 3, 1
        elif card < 175100:
            pair = (3, 1) if card < 175003 else (4, 2)
        elif card < 175200:
            pair = {175103:(7, 3), 175104:(8, 3), 175105:(9, 3), 175150:(8, 3)}.get(card, (5, 2))
        else:
            pair = (10 if card in (175206, 175250) else 11 if card < 175209 else 12), 4
        yield card, actor, pair
        if card == 175103:
            yield card, 179034, pair
    for d, order in returns.ORDER.items():
        for pos, p in enumerate(order):
            card = rifts.index(d, p)
            actor = returns.actor(d, p) if p >= 5 else bosses.rift(d, p)[0]
            pair = (13 + 3*(d-4) + 3*pos//len(order), min(5, d+1))
            yield card, actor, pair
            for _,guard,_ in returns.SPAWNS.get(card,()):
                yield card, guard, pair
            if card in returns.NATIVE_EXTRA:
                yield card, returns.NATIVE_EXTRA[card][1], pair


def apply(tables, csvs):
    items = {t["Index"]: t for t in tables["Item"]}
    rows = {int(t["Index"]): t for t in csvs["Item"]}
    _gear(items, rows)
    _materials(tables, csvs, items, rows)
    mobs = {t["Index"]:t for t in tables["Monster"]}
    export = {int(t["Index"]):t for t in csvs["Monster"]}
    assert {card for card, _, _ in curve()} == {int(t["Index"]) for t in tables["Crack"]}
    seen = set()
    for _, idx, (hp, power) in curve():
        assert idx not in seen
        seen.add(idx)
        for key, pct in (("MaxHP", hp), ("AttackPower", power), ("ElementPower", power)):
            target = mobs[idx] if key == "MaxHP" else mobs[idx]["Ability"]
            value = target[key]
            assert int(export[idx][key]) == value, (idx, key)
            result = (int(value)*(100+pct)+50)//100
            target[key] = type(value)(result)
            export[idx][key] = str(result)


# Each power stat is independent. At 30 basis points per point, point
# 334 is limited to 10 basis points by PowerLimit.Normalize. Defence, critical rate, status immunity,
# stagger, rewards and timed buffs keep their original skill definitions.
POWER_CAP = 334
POWER_CHANNELS = {
    4: "AddAttackPower", 7: "AddFirePower", 8: "AddWindPower",
    9: "AddElectronicPower", 10: "AddDarknessPower", 16: "AddStunPower",
    17: "AddWeakPower", 18: "AddPoisonPower", 19: "AddExplosionPower",
}


def power_caps(tables, csvs):
    client = {s["Type"]:s for s in tables["PlayerSkill"]}
    export = {s["Type"]:s for s in csvs["PlayerSkill"]}
    for kind, name in POWER_CHANNELS.items():
        row, data = client[kind], export[name]
        assert row["IconName"] == name and data["Category"] == "Skill"
        assert row["MaxValue"] == int(data["MaxValue"]) == 150
        assert row["Ability"]["SkillValues"][kind] == int(data[name]) == 30
        row["MaxValue"] = POWER_CAP
        data["MaxValue"] = str(POWER_CAP)
    # The equipped and inactive tabs each have a separate localized limit.
    new_limit = "max 100%"
    for catalog in (tables, csvs):
        labels = {x["Keyword"]:x for x in catalog["Localize_EN"]}
        for name in POWER_CHANNELS.values():
            for key in (name, name+"Deactivate"):
                text = labels[key]
                for field in ("Contents", "Tooltip"):
                    text[field] = text[field].replace("max 45%", new_limit)
                assert new_limit in text["Contents"], key
