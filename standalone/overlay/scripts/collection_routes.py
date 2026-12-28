"""Repair Expansion links in the local Android 251 item table."""

from collections import defaultdict


# These are Quest group headings, absent from SDataDungeonMgr.dataList.
# CollectBooksMgr passes the chosen ID directly to SDataDungeonMgr.Find.
GROUPS = ("215000_0", "215010_0", "215020_0")


def repair_routes(tables):
    """Replace group shortcuts in-place and return the number of scene links installed."""
    # DungeonGuide ignores a link's difficulty and calls Util.GetDungeonGrade.
    # Build scripts can omit Player. The supplied character table ends at 90.
    level_cap = max((row["Level"] for row in tables.get("Player", ())), default=90)
    grade_cap = (level_cap - 1) // 6 + 1 if level_cap <= 120 else min(23, 21 + (level_cap-121)//10)
    scenes = {row["Index"] for row in tables["Dungeon"] if row["QuestIndex"] == [row["Index"]]}
    drops = defaultdict(set)
    for row in tables["Quest"]:
        scene = row["Index"]
        if (scene in scenes and row["QuestType"] == 9 and 1 <= row["QuestLevel"] <= grade_cap
                and row["Scene"] not in ("", "None", None)):
            drops[scene].update(row["DropItems"])

    targets = {}
    for group in GROUPS:
        base = int(group.split("_")[0])
        targets[group] = sorted(scene for scene in drops if base < scene < base + 10)

    installed = 0
    for item in tables["Item"]:
        original = item["DropQuestIndex"]
        if not any(link in targets for link in original):
            continue
        routes = []
        for link in original:
            if link not in targets:
                routes.append(link)
                continue
            for scene in targets[link]:
                target = f"{scene}_0"
                if item["Index"] in drops[scene] and target not in original and target not in routes:
                    routes.append(target)
                    installed += 1
        item["DropQuestIndex"] = routes
    return installed


PORTRAITS = {215000: "Morgan_DungeonBoss_01",
             215010: "Samurai_DungeonBoss_01",
             215020: "Rector_DungeonBoss_01"}


def group_dungeons(tables):
    """Install the three visible cards and point each Codex link at a playable queue."""
    # Dungeon.SelectArea(1) draws three slots. DungeonMgr dequeues each
    # QuestIndex in turn and reports a single result for the parent Index.
    scenes = {r["Index"]: r for r in tables["Dungeon"]}
    cards = []
    parents = {}
    for group, portrait in PORTRAITS.items():
        indices = list(range(group + 1, group + 4))
        first = scenes[indices[0]]
        for index in indices:
            row = scenes[index]
            if row["QuestIndex"] != [index] or any(row[k] != first[k] for k in
                    ("OpenGem", "WaitingTimeForFreePlay", "Exp", "Gold")):
                raise ValueError(f"Incompatible scene settings for {group}")
            parents[f"{index}_0"] = f"{group}_0"
        cards.append(dict(first, Index=group, Tab=1, QuestIndex=indices, TitleImage=portrait))

    # Reuse the scene-level validation. Only keep links where some playable
    # grade actually drops the item, even when the original heading exists.
    matches = repair_routes(tables)
    links = 0
    for item in tables["Item"]:
        grouped = []
        for link in item["DropQuestIndex"]:
            if link in parents:
                link = parents[link]
                if link in grouped:
                    continue
                links += 1
            grouped.append(link)
        item["DropQuestIndex"] = grouped
    tables["Dungeon"] = cards
    return matches, links
