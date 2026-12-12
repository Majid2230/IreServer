"""Optional offline data layout compatible with the 2.5.1 five-cycle UI.

Use apply() after world.apply and before sorting/writing the two catalogs.
The server always reads the canonical campaign rows. Only the appropriate
five-level window is exposed to Android. World grade numbers are identical
in both windows. No aliasing is active on the six-cycle build.
"""
import os
from copy import deepcopy

# Newly authored routes use these chambers' original boss-spawner UIDs.
# Keep the bounty progression in the chamber where its actors were authored.
CHAINS = {176000: 176050, 176030: 176060, 176040: 176070}
BASE = {176000: 30, 176010: 29, 176020: 28, 176030: 27, 176040: 26}
TOTAL = {176000: 57, 176010: 29, 176020: 28, 176030: 42, 176040: 41}
FIRST = {176000: 38, 176030: 23, 176040: 22}


def installed(worldboss):
    return (176000, TOTAL[176000]) in worldboss.by_grade


def alternate(worldboss):
    return os.environ.get("IRE_ALTERNATE_CYCLE") == "1" and installed(worldboss)


def promotion(udid, state, row, worldboss):
    """Optional fast path only after a paid three-clear series.

    Progress is never changed at login or on a switch between windows.
    Keep all cleared ranks and the paid promotion. No skipped rank awards,
    entry loot or clear flags. Demoting from a later grade is left alone.
    """
    index = state["index"]
    if (index not in FIRST or row["levelup_clear_count"] != 3
            or state["top"] >= FIRST[index] or not alternate(worldboss)):
        return
    from QuestsHandlers.world_handler import expansion_unlocked
    if not expansion_unlocked(udid, CHAINS[index]):
        return
    state["grade"] = state["top"] = FIRST[index]


def _bind_world(tables, csvs):
    def pairs(container, name, grade):
        return {(int(r["Index"]), int(r[grade])):r for r in container[name]
                if int(r["Index"]) in chains}

    chains = set(BASE) | set(CHAINS.values()) | {176080}
    quest = pairs(tables, "Quest", "QuestLevel")
    server = pairs(csvs, "Quest", "QuestLevel")
    world = pairs(tables, "WorldBoss", "BossGrade")
    raw = pairs(csvs, "WorldBoss", "BossGrade")
    if not quest.keys() == server.keys() == world.keys() == raw.keys():
        raise ValueError("Expected matching world and quest grade catalogs")
    # Preserve every original encounter, boss, price, and drop table. A
    # sorted merge prevents following level 170 with a level 10 target.
    seen = set()
    for chamber, count in TOTAL.items():
        sources = {chamber, CHAINS.get(chamber)}
        if chamber == 176000:
            sources.add(176080)
        route = sorted((k for k in quest if k[0] in sources),
                       key=lambda k: (quest[k]["RecommendLevel"], k[0], k[1]))
        if len(route) != count or len([k for k in route if k[0] == chamber]) != BASE[chamber]:
            raise ValueError(("Mismatched statue grades", chamber))
        if chamber in FIRST and route[FIRST[chamber]-1] != (CHAINS[chamber], 1):
            raise ValueError(("Mismatched route shortcut", chamber, route))
        scene = quest[chamber, 1]["Scene"]
        for grade, key in enumerate(route, 1):
            if key in seen or quest[key]["Scene"] != scene:
                raise ValueError(("Wrong chamber", chamber, grade, key))
            seen.add(key)
            quest[key].update(Index=chamber, QuestLevel=grade)
            world[key].update(Index=chamber, BossGrade=grade)
            server[key].update(Index=str(chamber), QuestLevel=str(grade))
            raw[key].update(Index=str(chamber), BossGrade=str(grade))
    if seen != quest.keys():
        raise ValueError("Missing world boss encounters")


def _overlay_campaign(tables):
    quests = {(q["Index"], q["QuestLevel"]): q for q in tables["Quest"]}
    # SDataQuestMgr.Initialize ignores level 6. Keep those rows for table
    # verification, then use the selected design in the fifth visible slot.
    for index in range(20001, 20064):
        slot = quests[index, 5]
        replacement = deepcopy(quests[index, 6])
        replacement.update(QuestLevel=5, PrevLevel=4 if index == 20001 else 5)
        slot.update(replacement)
    labels = {str(x["Keyword"]): x for x in tables["Localize_EN"]}
    for field in ("Name", "Contents", "Tooltip"):
        labels["QUESTLEVEL5"][field] = labels["QUESTLEVEL6"][field]


def apply(tables, csvs, alternate=False):
    _bind_world(tables, csvs)
    if alternate:
        _overlay_campaign(tables)
