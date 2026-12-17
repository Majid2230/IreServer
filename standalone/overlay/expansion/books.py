"""Rift Codex pages and goals shared by the Android and solo catalogs."""
from bisect import bisect_right
from . import gear, rifts, returns

FIRST_BOOK = 738000
FORGOTTEN_BOOK = 740000
VETERAN, ENEMIES, CONTRACT, BOUNTIES = 123700, 123710, 123720, 123730
GOALS = (VETERAN, ENEMIES, CONTRACT, BOUNTIES)
STATUES = (176050, 176060, 176070)
BOUNTY_BOARD = 176080
STEPS = ((16, 40), (20, 50), (25, 60), (30, 70))
PAIRS = {
    4: ("Saltwind", "Soundings", "Pearl and Keel", "Stormwall"),
    5: ("The Brand", "Nine Sparks", "White Heat", "Hearthkeeper"),
    6: ("The Blind King", "Falling Star", "Afterimage", "Night Meridian"),
}


def pages(depth):
    pairs = ((0, 3), (2, 5)) if depth == 4 else ((0, 2), (3, 5))
    for title, lines in zip(PAIRS[depth], pairs + ((1, 7), (4, 6))):
        yield 0, title, lines, STEPS
    for title, lines in zip(gear.FAMILIES[depth], gear.SETS):
        yield 1, title + (" Helm" if len(lines) == 1 else ""), lines, STEPS
    prefix = gear.FAMILIES[depth][3]
    yield 2, prefix + " Jewels", ("Ring_0", "Necklace_1", "Bracelet_2"), ((30, 60),)
    yield 2, prefix + " Cloaks", ("Cape_0", "Cape_1"), ((30, 60),)


def apply(tables, csvs):
    def pair(key, row, server=None):
        tables[key].append(row)
        if tables[key] is not csvs[key]:
            csvs[key].append(dict(row) if server is None else server)

    def label(key, title, body=""):
        pair("Localize_EN", dict(Keyword=str(key), Name=title, Contents=body, Tooltip=body))

    # The original control takes the first matching exact-grade icon. Claims
    # accept any rarity in that group at or above the displayed grade.
    previews = {}
    for item in tables["Item"]:
        previews.setdefault((item["Group"], item["Grade"]), item)
    if any(row["Index"] >= FIRST_BOOK for row in tables["Collection"]):
        raise ValueError("Codex range already occupied")
    server_items = {int(r["Index"]): r for r in csvs["Item"]}
    words = {r["Keyword"]: r for r in tables["Localize_EN"]}
    for key, name in (("STEPNUMBER", "Floor {0}"), ("STEPSUCCESS", "Floor {0} cleared")):
        words[key]["Name"] = name
    for floor in range(1, 51):
        if str(270000+floor) not in words:
            label(270000+floor, f"Floor {floor}")
    native_items = {r["Index"]: r for r in tables["Item"]}
    for depth, roman in zip((4, 5, 6), ("IV", "V", "VI")):
        # The Eclipse Codex groups and existing claims keep their IDs.
        for kind, pool in enumerate(gear.jewelry(depth)):
            material = gear.mats(depth)[kind]
            amount = gear.EXCHANGES[material][2]
            for pos, ident in enumerate(pool):
                source = returns.SUN if depth == 6 else rifts.index(depth, kind * 3 + pos)
                route = f"{source}_0"
                native_items[ident]["DropQuestIndex"] = [route]
                server_items[ident]["DropQuestIndex"] = route
                text = words[str(ident)]
                recipe = f"Clear Rift {roman}. Compose {amount} {words[str(material)]['Name']}s for a box."
                if depth == 6:
                    recipe = f"Chaos accessory every {gear.SUN_INTERVAL}th Unsetting Sun win."
                for field in ("Contents", "Tooltip"):
                    text[field] = recipe + " " + text[field]
        for order, (category, title, lines, steps) in enumerate(pages(depth)):
            index = FIRST_BOOK + (depth - 4) * 9 + order
            zone = roman
            name = zone + " " + title + " ({0})"
            label(index, name)
            groups = [f"Abyss{depth}_{line}" for line in lines]
            for grade, (rank, gems) in enumerate(steps, 1):
                for group in groups:
                    example = previews[group, rank]
                    if not example["DropQuestIndex"]:
                        raise ValueError(("Missing Rift source", group, rank))
                pair("Collection", dict(Index=index, Name=name, Category=category, Grade=grade,
                                        CollectItemGroup=groups, CollectItemGrade=rank,
                                        InfoGrade=rank, GemAmount=gems))

    # The native Codex accepts one category and one minimum grade per
    # page. Every weapon line reaches A1 and each armor slot drops at D1.
    from . import forgotten
    if forgotten.FANG in native_items:
        for category, title, lines, grade, gems in (
                (0, "Forgotten Relics", (0, 2, 4), 16, 40),
                (1, "Old Breakwater", (5, 6, 7, 8, 9), 1, 10)):
            index = FORGOTTEN_BOOK + category
            name = title + " ({0})"
            groups = [forgotten.GROUPS[line] for line in lines]
            for line, group in zip(lines, groups):
                expected = forgotten.BASE + line*100 + grade
                if previews[group, grade]["Index"] != expected:
                    raise ValueError(("Relic preview collision", group, grade))
            label(index, name)
            pair("Collection", dict(Index=index, Name=name, Category=category, Grade=1,
                                    CollectItemGroup=groups, CollectItemGrade=grade,
                                    InfoGrade=grade, GemAmount=gems))

    def goal(index, title, objective, awards, item=0):
        label(index, title)
        label(f"{index}_1", title + (" {0}" if len(awards) > 1 else ""), objective)
        for grade, (count, amount) in enumerate(awards, 1):
            # None is inert in AchievementSet. The server sends authoritative
            # counts in the same achievement packet as all native objectives.
            shared = dict(Index=index, Grade=grade, SubjectType=0, SubjectGroup="",
                          SubjectIndex=0, SubjectGrade=0, SubjectCount=count, RewardIndex=item,
                          RewardAmount=amount, ID="", NextID="")
            native = dict(shared, Type=2, Subject=4 if index == VETERAN else 0,
                          RewardType=4 if item else 2)
            server = dict(shared, Name=title, Type="Permanent", SubjectType="None",
                          Subject="LevelUp" if index == VETERAN else "None",
                          RewardType="Item" if item else "Gem", ClientCheck=0, NeedLevel=1)
            pair("Achievement", native, {k: str(v) for k, v in server.items()})

    goal(VETERAN, "Veteran", "Reach Lv{0}", ((100, 300), (110, 330), (120, 360)))
    goal(ENEMIES, "Know the Enemy", "Defeat {0} different Rift IV-VI or new world bosses",
         ((5, 50), (10, 75), (15, 100), (18, 150)))
    goal(BOUNTIES, "The Black List", "Defeat {0} different bounties", ((3, 30), (6, 45), (9, 60), (12, 90)))
    goal(CONTRACT, "Weekly - Choose two", "Bridge checkpoint / 2 bounties / Rift IV+", ((2, 1),), item=97400)


def _mail(p, item, amount, now, title):
    # Mail keeps the game's cached inventory and the server in sync on claim.
    posts = p.setdefault("posts", [])
    sn = max((a["post_sn"] for a in posts), default=1000) + 1
    posts.append(dict(post_sn=sn, title=title, message=title, created_at=now, expire_at=0,
                      is_attach_received=False, items=[dict(item_index=item, item_count=amount)]))


def contract_count(player, record):
    # Honor Scout credit from a save made this week before the update.
    scout = player.get("crossroads", {}).get("scout_week") == record["week"]
    return sum((bool(record.get("rift")) or scout, bool(record.get("bridge")),
                len(set(record["bounties"])) >= 2))


def weekly(player, day, store):
    """Monday UTC, like the solo Bridge. Old client reports cannot revive a week."""
    season = (day + 3) // 7
    record = player.get("weekly_contract")
    if not record or record["week"] < season:
        # A finished objective still awaiting pickup on Monday must survive
        # rollover. Bank one attachment only when the saved wins prove it.
        state = store.pop(str(CONTRACT), {})
        if record and not state.get("finished") and contract_count(player, record) >= 2:
            _mail(player, 97400, 1, day * 86400, "Weekly contract")
        record = player["weekly_contract"] = dict(week=season, bounties=[])
    return record


def progress(player, day, store, pid=None, request=None, response=None):
    """Read confirmed clears, never unlocks, starts or client progress reports."""
    from player_db import _level_starts
    record = weekly(player, day, store)
    if pid == 82015 and response.get("crack_index") in rifts.ALL_CARDS:
        record["rift"] = True
    elif pid == 82710 and response.get("boss_index") == BOUNTY_BOARD:
        grade = response["boss_level"]
        if grade not in record["bounties"]:
            record["bounties"].append(grade)
    elif pid == 83105:
        floor = int(request["despair_index"]) - 270000
        if 1 <= floor <= 50 and floor % 5 == 0:
            record["bridge"] = True
    wins = player.get("exp_cards", {})
    bosses = player.get("world_bosses", {})

    def clears(index):
        return bosses.get(str(index), {}).get("cleared", [])

    return {
        VETERAN: bisect_right(_level_starts(), player.get("character_exp", 0)),
        ENEMIES: sum(wins.get(str(i), 0) > 0 for i in rifts.CARDS)
                 + sum(bool(clears(i)) for i in STATUES),
        BOUNTIES: len(set(clears(BOUNTY_BOARD)).intersection(range(1, 13))),
        CONTRACT: contract_count(player, record),
    }
