"""Keep inventorydata and the solo forge on the same zero-based XP curves."""
from copy import deepcopy

# (table index, cap, multiplier numerator over 4 against Legendary)
TIERS = {"Mythical": (6, 65, 5), "Chaos": (7, 70, 6)}


def apply(tables, csvs):
    rules = tables["Transcendence"]
    template = [r for r in rules if r["Index"] == 5]
    assert len(template) == 61 and template[-1]["Exp"] == 0
    assert not any(r["Index"] in (6, 7) for r in rules)
    for index, cap, scale in TIERS.values():
        accumulated = 0
        for level in range(cap + 1):
            row = deepcopy(template[0])
            budget = template[0]["Exp"] * (level+1) * scale // 4 if level < cap else 0
            row.update(Index=index, Level=level, Exp=budget, SumExp=accumulated,
                       Gem=template[0]["Gem"]*(level+2)*scale//8)
            accumulated += budget
            rules.append(row)
    export = {int(r["Index"]):r for r in csvs["Item"]}
    # The two original Deathly head and chest tracks cost a fraction of
    # other Legendary armor. Keep those originals intact, and give the new
    # sets a consistent per-grade honing budget across all five pieces.
    standard = {}
    for item in tables["Item"]:
        if item["Rarity"] == "Legendary" and item["Category"] in (0, 1):
            key = item["Category"], item["Grade"]
            standard[key] = max(standard.get(key, 0), item["UpgradeExp"])
    for item in tables["Item"]:
        if item["Rarity"] not in TIERS or item["Category"] not in (0, 1):
            continue
        index, _, scale = TIERS[item["Rarity"]]
        assert item["TranscendenceIndex"] == 5, item["Index"]
        item["TranscendenceIndex"] = index
        if item["UpgradeIndex"]:
            item["UpgradeExp"] = max(item["UpgradeExp"], standard[item["Category"], item["Grade"]])
        # The cost of an ordinary honing step, plus the value and cost of
        # sacrificing this item. Keep the stock zero at rank boundaries.
        for key in ("UpgradeExp","TranscendenceEXP","TranscendenceGold"):
            item[key] = (item[key] * scale + 2)//4
        for key in ("UpgradeExp","TranscendenceIndex","TranscendenceEXP","TranscendenceGold"):
            export[item["Index"]][key] = str(item[key])


def server_rows(rules):
    # The supplied text file counts from 1. SumExp there includes this step.
    return [dict(Index=r["Index"], Level=r["Level"]+1, Exp=r["Exp"], Gem=r["Gem"],
                 SumExp=r["SumExp"]+r["Exp"]) for r in rules]
