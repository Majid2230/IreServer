"""Generate the sixth campaign, the caravan's bounty trail and three statues.

All active stages keep an authored room, its navigation and the original UID
set. Numeric actor IDs are reserved in world_rules. Attack and behavior
bindings use the template's internal Name, Resource, and Group unchanged.
"""
from copy import deepcopy

from . import bosses
from .world_rules import (RIFT_ARMOR, RIFT_WEAPONS, SCENES, SEALS, campaign_id)

# Two support roles followed by ordered key opponents. Names are local clues
# and honor the game's original English tone. For three-seal encounters, the
# marked opponents below are guardians. Breaking the seals wins those fights.
ROSTER = (
    # The drowned sentries. Introduce the archer, then its escort.
    (10332, 13116, 15320),
    (10332, 13166, 16515),
    (13166, 10133, 15714),
    (13116, 10730, 16615),
    (13116, 13166, 16515, 16615),
    # The road of teeth. Hunt the outriders before the pack arrives.
    (10432, 10332, 15714),
    (11128, 10432, 16109),
    (10133, 11128, 15526),
    (10432, 13116, 15409, 16109),
    (10332, 11128, 15115, 15714),
    (13116, 10583, 16205),
    (10432, 10332, 15409, 15115),
    (10583, 11029, 16515),
    (11128, 10432, 15464),
    # Glass hills. A formation of golems closes in behind the bowmen.
    (10630, 13116, 15807),
    (10730, 13116, 15320, 15714, 16515),
    (10332, 10730, 15907, 15526),
    (10583, 10630, 16515),
    (10432, 10630, 16109, 15609),
    (10630, 10332, 15907),
    (13166, 10828, 16715),
    (10730, 10927, 16615),
    (13166, 10630, 15807, 16615, 15714),
    (10927, 13116, 15526, 15609),
    (10828, 13116, 19566),
    # A procession of stolen saints.
    (11304, 10583, 16404),
    (10332, 11404, 16309),
    (11128, 10828, 15229, 16515, 16404),
    (11029, 10927, 16004),
    (11304, 11029, 15807, 15115, 16309),
    (13166, 11404, 16515, 16309),
    (11304, 10927, 19404, 15526),
    (11304, 10583, 15115, 16309, 15907),
    (11404, 10332, 15714, 16404),
    (11029, 13116, 16515),
    (10332, 10730, 16615),
    (13166, 11404, 16004),
    (10332, 11304, 16404),
    (11304, 11404, 19354),
    # The court of the burning crown.
    (11029, 11128, 16109),
    (10927, 10133, 15464),
    (10828, 13166, 16615, 15907),
    (10133, 11029, 19304),
    (10432, 10133, 15229, 15714),
    (13116, 10730, 15807, 16109),
    (11029, 10432, 15409, 16004, 16715),
    (11128, 10730, 15609, 15115),
    (10927, 10630, 16404, 16309),
    (10828, 11029, 16615, 16515),
    (11029, 13166, 19204, 19054),
    # The dark tide. The naked cliff faces favor paired threats.
    (11227, 13116, 16715),
    (11404, 11227, 15320, 15807, 16615),
    (10133, 11404, 16109, 16404),
    (13116, 10927, 19404),
    (11304, 11227, 15464, 16715),
    (13166, 13116, 16515, 16615, 16309),
    (11404, 10927, 19566, 19304),
    # The debt of night. Leave both final camera and warp roles intact.
    (13166, 13116, 16615),
    (10828, 10630, 16515, 16715),
    (11029, 11128, 19054),
    (10730, 11227, 19566),
    (13116, 13166, 19354, 19204),
    (13166, 11404, 11128, 179114, 19670),
)

OATHS = {
    5: ("The Chainbearer", "The ferry took his shield and left the blade."),
    14: ("Hound of Salt", "He followed the drowned past the last milepost."),
    25: ("The Glass Marshal", "His lantern shines through ten thousand shards."),
    39: ("The Hollow Saint", "A stolen voice sings from every empty shrine."),
    50: ("Fire of the Crown", "The crown glows brightest on a borrowed head."),
    57: ("Last of the Tide", "The dark tide returns what the sea refused."),
    63: ("Kerr of the Long Night", "The last toll is owed to the dawn."),
}

# Each hunt uses a WorldBoss-prefab opponent with a tested breakable rig.
# One clear per quarry, except the final grade which uses the client's
# ordinary three-clear maximum. The next hunt changes species and gear type.
HUNTS = (
    (179504, "Mirefang", "The first pawprint was found in a grave."),
    (179554, "The Widow's Escort", "He brings the rings back, one by one."),
    (179604, "The Quarryman", "The hill still echoes with his plea."),
    (179654, "Candlekeeper", "She knows the hour of every passing."),
    (179704, "The Thorn Reader", "He read your fate in a broken branch."),
    (179512, "Briar", "Each thorn bears the name of a hunter."),
    (179562, "The Sable Watch", "A watchman keeps a gate without a wall."),
    (179614, "The Bronze Judge", "He weighs a life against a single tear."),
    (179664, "The Red Veil", "She sings the song that stilled the sea."),
    (179716, "The Bell Thief", "He stole the bells and left the ringing."),
    (179524, "Morrow", "It took the sun from the mouth of the night."),
    (179576, "The First Hunter", "He wrote the list. His own name came last."),
)
ELEMENTS = ("FIRE", "WIND", "ELECTRONIC", "DARKNESS")
# These three authored rooms have two key mothers and no patrol spawn points.
DUELS = {20032, 20055, 20057}


def _cycle_variants(cat):
    """Restore the supplied level variants in this edition's NG+1..4 only.

    NormalQuestMgr imports the exact actor ID. MonsterController.SetAbility
    copies that definition's HP and ability with no difficulty multiplier.
    Each campaign family is a 50-ID block. Pick the closest in-cycle level
    only among identical rigs, action bindings, display and damage types.
    Preserve special seal rigs which have no such variants. Never change
    the prologue, ending, map objects, rewards or timings. The first
    campaign has two out-of-band references corrected below.
    """
    binding = ("Name", "Group", "Localize", "Icon", "Resource", "Tribe",
               "ElementType", "AbnormalType", "BackAttackable")
    # The first cycle's seal guard and Dainn use level 98 and level 48
    # definitions. Both are ordinary UID-bound MonsterSpawners. Retain
    # their authored prefabs and actions while selecting levels 18 and 21.
    for index, old, new in ((20038, 16200, 16206), (20050, 19116, 19100)):
        row = cat.q[index, 1]
        raw = cat.qcsv[index, 1]
        if (raw["QuestType"] != "Normal" or row["Boss"] != old or old not in row["Monsters"]
                or any(cat.mob[old][f] != cat.mob[new][f] for f in binding)
                or abs(cat.mob[new]["Level"] - row["RecommendLevel"]) > 1):
            raise ValueError(("Unexpected first-cycle spawn", index))
        row["Monsters"] = [new if k == old else k for k in row["Monsters"]]
        row["Boss"] = new
        raw["Monsters"] = _string(row["Monsters"])
    for index in range(20001, 20063):
        for cycle in range(2, 6):
            row = cat.q[index, cycle]
            raw = cat.qcsv[index, cycle]
            if raw["QuestType"] != "Normal":
                continue
            lower = 30 + 20*(cycle-2)
            target = row["RecommendLevel"]
            variants = {0: 0}
            for key in row["Monsters"]:
                if not key:
                    continue
                original = cat.mob[key]
                family = key - (key % 50)
                candidates = [k for k in range(family, family+50)
                              if k in cat.mob and lower < cat.mob[k]["Level"] <= lower + 20
                              and all(cat.mob[k][f] == original[f] for f in binding)]
                if not candidates:
                    if key not in (19350, 19400):
                        raise ValueError(("Unresolved campaign variant", index, cycle, key))
                    variants[key] = key
                    continue
                variants[key] = min(candidates, key=lambda k: (abs(cat.mob[k]["Level"] - target), k))
            row["Monsters"] = [variants[k] for k in row["Monsters"]]
            row["Boss"] = variants[row["Boss"]]
            raw["Monsters"] = _string(row["Monsters"])


def _string(v):
    if isinstance(v, list):
        return ",".join(map(str, v)) or "0"
    return str(int(v)) if isinstance(v, bool) else str(v)


class Catalog:
    def __init__(self, tables, csvs):
        self.tables, self.csvs = tables, csvs
        self.keys = set(str(x["Keyword"]) for x in tables["Localize_EN"])
        self.mob = {x["Index"]: x for x in tables["Monster"]}
        self.raw = {int(x["Index"]): x for x in csvs["Monster"]}
        self.q = {(x["Index"],x["QuestLevel"]): x for x in tables["Quest"]}
        self.qcsv = {(int(x["Index"]),int(x["QuestLevel"])): x for x in csvs["Quest"]}
        self.w = {(x["Index"],x["BossGrade"]): x for x in tables["WorldBoss"]}
        self.wcsv = {(int(x["Index"]),int(x["BossGrade"])): x for x in csvs["WorldBoss"]}
        self.items = {x["Index"]: x for x in tables["Item"]}

    def label(self, key, title, detail):
        if str(key) in self.keys:
            raise ValueError("Duplicate world label %s" % key)
        self.keys.add(str(key))
        data = dict(Keyword=str(key), Name=title, Contents=detail, Tooltip=detail)
        self.tables["Localize_EN"].append(data)
        if "Localize_EN" in self.csvs and self.csvs["Localize_EN"] is not self.tables["Localize_EN"]:
            self.csvs["Localize_EN"].append(data.copy())

    def actor(self, template, identity, level, hp, damage=None, label=None, parts=False):
        if identity in self.mob or identity in self.raw:
            raise ValueError("Actor ID in use %d" % identity)
        base = self.mob[template]
        out = deepcopy(base)
        raw = self.raw[template].copy()
        out.update(Index=identity, Level=level, MaxHP=hp)
        raw.update(Index=str(identity), Level=str(level), MaxHP=str(hp))
        if label:
            self.label(identity, *label)
            out["Localize"] = raw["Localize"] = str(identity)
        if damage is not None:
            # Constrain the total incoming power while retaining the source
            # damage channels, resistances, animation events and status type.
            ability = out["Ability"]
            physical = ability["AttackPower"]
            magic = ability["ElementPower"]
            total = max(1, physical + magic)
            attack = round(damage * physical / total)
            for key, amount in (("AttackPower", attack), ("ElementPower", damage - attack)):
                ability[key] = float(amount)
                raw[key] = str(amount)
        if parts:
            for n in (1, 2, 3):
                raw["Parts%dDropLoopCount" % n] = "1"
        self.tables["Monster"].append(out)
        self.csvs["Monster"].append(raw)
        self.mob[identity], self.raw[identity] = out, raw
        return identity

    def encounter(self, source, name, **changes):
        key = changes["Index"], changes["QuestLevel"]
        if key in self.q:
            raise ValueError("Quest already present %r" % (key,))
        row = deepcopy(self.q[source])
        csv_row = self.qcsv[source].copy()
        row.update(changes)
        actor = self.mob[row["Boss"]]
        a = actor["Ability"]
        channels = ["DefensePower", "FireResist", "WindResist", "ElectronicResist", "DarknessResist"]
        weakest = min(range(len(channels)), key=lambda i: a[channels[i]])
        attack = "ATTACKPOWER" if weakest == 0 else ELEMENTS[weakest-1]+"ELEMENTAL"
        defense = "DEFENSEPOWER"
        if actor["ElementType"] >= 0 and a["ElementPower"] >= a["AttackPower"]:
            defense = ELEMENTS[actor["ElementType"]]+"RESIST"
        row.update(RecommendAttack=[attack], RecommendDefense=[defense],
                   EventGold=round(1.2 * row["Gold"]), EventExp=round(1.2 * row["EXP"]))
        if 176050 <= row["Index"] <= 176080:
            row["RecommendAttack"], row["RecommendDefense"] = bosses.counters(actor)
        if any(k not in self.items for k in row["DropItems"] if k):
            raise ValueError(("Unresolved quest items", key, row["DropItems"]))
        csv_row.update({k:_string(v) for k,v in row.items() if k in csv_row and k not in ("QuestType","CorruptBuff","CompanionBuff")})
        csv_row.update(Name=name, Earn_GuildFame=str(row["EarnGuildFame"]),
                       RewardItemCount="0", RewardItemTable="0")
        self.q[key] = row
        self.tables["Quest"].append(row)
        self.csvs["Quest"].append(csv_row)

    def world(self, template, stage, title, level, bonusdays, **changes):
        if (stage, changes["BossGrade"]) in self.w:
            raise ValueError("World boss grade already present")
        row = deepcopy(self.w[template])
        row.update(Index=stage, **changes)
        plain = self.wcsv[template].copy()
        plain.update({k:_string(v) for k, v in row.items() if k in plain})
        plain.update(BonusDays=bonusdays, Name=title, BossLevel=str(level),
                     LevelupRewardGem=str(row["LevelUpRewardGem"]))
        self.tables["WorldBoss"].append(row)
        self.csvs["WorldBoss"].append(plain)


def _chapter_packages(cat):
    """Give the seven NG+4 chapter packages their own NG+5 counterparts."""
    boxes = ((163025, 1), (163125, 1), (163225, 1), (163325, 3), (163025, 2), (163125, 2))
    chapters = [(box, (97027, count), (97127, count))
                for box, count in zip(boxes, (12, 14, 17, 20, 23, 26))]
    # The two Rift icons describe direct equipment rolls on the results screen.
    chapters.append(((163075, 1), (163175, 1), (97203, 15)))
    chapters = [tuple((item, count * 2) for item, count in pack) for pack in chapters]
    used = {int(row["Index"]) for row in cat.tables["Package"] + cat.csvs["Package"]}
    upgrades = {}
    for offset, rewards in enumerate(chapters):
        package = 135500 + 5 * offset
        if package in used:
            raise ValueError(("Chapter package already exists", package))
        upgrades[135400 + 5 * offset] = package
        for item, amount in rewards:
            if item not in cat.items:
                raise ValueError(("Missing chapter prize", item))
            cat.tables["Package"].append(dict(Index=package, RewardType=4, ItemIndex=item, RewardAmount=amount))
            cat.csvs["Package"].append(dict(Index=str(package), Name=f"NG+5 Chapter {offset + 1}",
                                           RewardType="Item", RewardAmount=str(amount),
                                           ItemIndex=str(item), LevelUp="0"))
    return upgrades


def _campaign(cat):
    cat.label("QUESTLEVEL6", "NG+5", "NG+5 Complete")
    if len(ROSTER) != 63:
        raise ValueError("Expected one roster per stage")
    upgrades = _chapter_packages(cat) if "Package" in cat.tables else {}
    for n, roster in enumerate(ROSTER, 1):
        index = 20000 + n
        original = cat.q[index, 5]
        level = 101 + (n-1) // 4
        stage = original["Act"]
        slots = []
        for seat, model in enumerate(roster):
            if index in DUELS and seat < 2:
                slots.append(0)
                continue
            if model == 179114:
                slots.append(model)
                continue
            identity = campaign_id(index, seat)
            if seat < 2 or n == 63 and seat == 2:
                # Respawning seal guards are lighter than finite patrols.
                pressure = .72 if index in SEALS else 1.
                hp = round((7100 + 67*n)*pressure)
                power = round((6500 + 55*n)*pressure)
                if model == 13116:
                    hp = round(.75*hp)
                    power = round(.56*power)
            else:
                group = len(roster)-2
                if n == 63:
                    hp, power = 319000, 21000
                elif n in OATHS:
                    hp = round((131000 + 1750*n) / (1.48 if group > 1 else 1))
                    power = 14300 + 84*n
                else:
                    hp = round((44700 + 468*n) * (1.22 if model >= 19000 else 1))
                    power = 12900 + 73*n
                    if group > 1 or index in SEALS:
                        hp = round(hp * .76)
                        power = round(power * .86)
            label = OATHS.get(n) if seat == len(roster)-1 else None
            slots.append(cat.actor(model, identity, level, hp, power, label=label))
        if index in SEALS:
            template = 19804 + min(7, SEALS.index(index))*5
            cat.actor(template, campaign_id(index, 9), level, 52400 + 128*n)
        # Supplemental endgame materials come from the original campaign.
        # No world materials or new Rift equipment can leak into old boxes.
        drops = list(dict.fromkeys(x for x in original["DropItems"] if x))
        if n != 63:
            extra = (96200, 98762 if stage <= 3 else 98763, 97201 if stage <= 4 else 97202)
            drops.extend(x for x in extra if x not in drops)
        leader = slots[-1]
        cat.encounter((index, 5), cat.qcsv[index, 5]["Name"],
                      Index=index, QuestLevel=6, PrevIndex=20063 if n == 1 else index-1,
                      PrevLevel=5 if n == 1 else 6, RecommendLevel=level,
                      EXP=round(original["EXP"] * 1.2), Gold=round(original["Gold"] * 1.28),
                      Monsters=slots+[0]*(5-len(slots)), Boss=leader, DropItems=drops,
                      FirstClearReward=upgrades.get(original["FirstClearReward"], original["FirstClearReward"]),
                      EventFlow=0)
    for category, candidates in enumerate((RIFT_WEAPONS, RIFT_ARMOR)):
        for key in candidates:
            item = cat.items[key]
            if (item["Rarity"], item["Category"], item["Grade"]) != ("OtherWorldly", category, 30):
                raise ValueError("Bad first-clear prize %s" % key)


# Each five-grade route starts with a shard tied to the statue. The Salt
# Collector leads to the shoals, the brand and the ice crystal. The twin
# furnaces lead to the gate, the anvil and the Sun. The Keeper leads to the
# bell, the Bride and the Astronomer. Every route still cycles through all
# five break rewards, including on grades without the timed bonus.
SHARD_ROUTES = {
    4: (0, 1, 2, 3, 4),
    5: (0, 2, 1, 4, 3),
    6: (1, 2, 4, 0, 3),
}


def statue_loot(slot, grade):
    from . import gear, rifts
    bosses.world(slot, grade)  # Validate the roster and grade.
    depth = 4 + (grade-1)//5
    start = 2*slot + (grade-1) % 5
    profiles = SHARD_ROUTES[depth]
    fragments = [rifts.offering(depth, profiles[(start+offset) % 5]) for offset in range(4)]
    # Only the first three materials are available from a part break.
    common = [*gear.mats(depth), *fragments[:3]]
    extra = gear.world_gear(slot, grade)
    return common + [98763] + extra, common + [fragments[3]] + extra


def _statues(cat):
    for slot, index in enumerate((176050, 176060, 176070)):
        for grade in range(1, 16):
            actor, title, detail, room = bosses.world(slot, grade)
            level = bosses.world_level(slot, grade)
            if room != SCENES[index] or level != cat.mob[actor]["Level"]:
                raise ValueError(("World grade mismatch", index, grade))
            if grade == 1:
                cat.label(index, title, detail)
            regular, timed = statue_loot(slot, grade)
            seed = min((k for k in cat.w if k[0] == room),
                       key=lambda k: abs(cat.q[k]["RecommendLevel"] - level))
            base = cat.q[seed]
            cat.encounter(seed, title, Index=index, QuestLevel=grade, PrevIndex=0, PrevLevel=0,
                          LimitTime=600, Monsters=[actor,0,0,0,0], Boss=actor, DropItems=regular,
                          RecommendLevel=level, EXP=round(base["EXP"] * 1.04),
                          Gold=round(base["Gold"] * 1.08), EarnGuildFame=level//3)
            price = 100 + 5*(grade-1)
            cat.world(seed, index, title, level, ("Tue,Sat","Wed,Sun","Mon,Fri")[slot],
                      BossGrade=grade, LevelUpClearCount=3, StartPrice=price,
                      EventStartPrice=(price+1)//2, LevelUpRewardGem=200 if grade < 15 else 0,
                      LevelDownPrice=0, BonusDropItems=timed)


# Bounty grade order. HP, combined direct power, weak and normal defense,
# then status power. The five original families have different growth rates.
# Preserve their damage mix, status identities and existing weak channels.
# At 16% status buildup per unguarded hit, most bars take about five hits
# to fill against an unmodified hero at the recommended level.
_BOUNTY_STATS = (
    (22000, 5800, 180, 500, 1440),
    (26500, 6200, 0, 750, 1750),
    (32000, 7000, 0, 970, 2070),
    (38000, 7900, 0, 1280, 2380),
    (46000, 8300, 0, 1500, 2690),
    (55000, 13300, 1220, 1930, 2940),
    (66000, 10000, 0, 2100, 3250),
    (80000, 12100, 0, 2890, 3940),
    (96000, 13700, 0, 3660, 4250),
    (119000, 14200, 1650, 3600, 4940),
    (137000, 27200, 3000, 4860, 5570),
    (165000, 20300, 1630, 5100, 7940),
)


def _bounty_actor(cat, grade, template, level, label):
    hp, power, weak, normal, buildup = _BOUNTY_STATS[grade-1]
    actor = cat.actor(template, 182900+grade, level, hp, damage=power,
                      label=label, parts=True)
    monster = cat.mob[actor]
    ability = monster["Ability"]
    plain = cat.raw[actor]
    channels = ("DefensePower", "FireResist", "WindResist", "ElectronicResist", "DarknessResist")
    lowest = min(ability[k] for k in channels)
    for key in channels:
        value = weak if ability[key] == lowest else normal
        ability[key] = float(value)
        plain[key] = str(value)
    ability["AbnormalPower"] = float(buildup)
    plain["AbnormalPower"] = str(buildup)
    ability["CriticalRate"] = 500 + 50 * grade
    plain["CriticalRate"] = str(ability["CriticalRate"])
    monster["GroggyResist"] = round(hp * .6)
    plain["GroggyResist"] = str(monster["GroggyResist"])
    return actor


def _hunts(cat):
    # Different species on successive grades, beginning when the first
    # statue appears. Low-tier material rewards stay separated from the Rifts.
    index = 176080
    cat.label(index, "Bounties", "Twelve names scratched into the mast of a ship above the high-water mark.")
    for grade, (template, title, clue) in enumerate(HUNTS, 1):
        source = next(key for key,row in cat.q.items() if 176000 <= key[0] <= 176040 and row["Boss"] == template)
        base = cat.q[source]
        level = cat.mob[template]["Level"]
        actor = _bounty_actor(cat, grade, template, level, (title, clue))
        seed = min((k for k in cat.w if k[0] == SCENES[index]),
                   key=lambda k: abs(cat.q[k]["RecommendLevel"] - level))
        tier = min(2, (grade-1)//4)
        regular = [96200, 98760+tier, 97200+tier, 98980+tier, 98985+tier, 98990+tier]
        timed = [96200, 98761+tier, 97200+tier, 98980+tier, 98985+tier, 98990+tier]
        cat.encounter(seed, title, Index=index, QuestLevel=grade, PrevIndex=0, PrevLevel=0,
                      LimitTime=base["LimitTime"], Monsters=[actor,0,0,0,0], Boss=actor, DropItems=regular,
                      RecommendLevel=level, EXP=base["EXP"], Gold=base["Gold"],
                      EarnGuildFame=base["EarnGuildFame"])
        price = int(cat.w[source]["StartPrice"])
        final = grade == len(HUNTS)
        cat.world(seed, index, title, level, "Thu,Sun", BossGrade=grade,
                  LevelUpClearCount=3 if final else 1, StartPrice=price, EventStartPrice=(price+1)//2,
                  LevelUpRewardGem=0 if final else 50, LevelDownPrice=5, BonusDropItems=timed)


def apply(tables, csvs):
    """Called after the original catalog and the three new world actors."""
    cat = Catalog(tables, csvs)
    _cycle_variants(cat)
    _campaign(cat)
    _statues(cat)
    _hunts(cat)
