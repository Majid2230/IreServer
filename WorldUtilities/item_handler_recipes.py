"""Generate the local *replacement* recipes. Never modify the source item catalog.

The archived recipe CSV's material tuples are quest locations and difficulties.
Here the keys come from the actual item ComposeIndex and BonusReset fields.
Prices and gear ingredients are local approximations. Material counts come
from the localized descriptions where documented.
Run this script explicitly when rebuilding both the server and inventory bundle.
"""
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

DB = Path(__file__).resolve().parents[1] / "DB_Data"
if __name__ == "__main__":
    sys.path.insert(0, str(DB.parent))
from expansion import gear, rift_forge, return_gear

# Named material conversions, matching the supplied item names and icons.
# Counts include the main item. Only the three Mot fragment recipes omit
# required quantities from the archived text. Use ten per box for those.
EXCHANGES = {
    97200: (97201, 10), 97201: (97202, 7), 97202: (97203, 5),
    97250: (164300, 300), 97251: (164302, 700),
    97370: (160020, 10), 97371: (160021, 10), 97372: (160022, 10),
    97380: (97385, 9), 97381: (97386, 9), 97382: (97387, 9),
    97383: (97388, 9), 97384: (97389, 9),
    97750: (97760, 100), 97751: (97761, 100), 97752: (97762, 100), 97753: (97763, 100),
    98785: (98810, 100), 98790: (160100, 100), 98791: (160101, 100),
}


def family(item):
    return tuple(item[k] for k in ("Category", "Type", "Group", "Name"))


def upgrade(source, variants):
    grade = int(source["Grade"])
    # Some rematches now share a name, grade and rarity with another
    # depth. Promotions stay on the exact 40-ID track the player owns.
    idx=int(source["Index"])
    if grade<30 and return_gear.BASE<=idx<return_gear.LIMIT:
        target=next(v for v in variants if int(v["Index"])==idx+1)
        assert target["Rarity"]==source["Rarity"] and int(target["Grade"])==grade+1
        return idx+1
    if grade == 30:
        # Ascension at the final grade uses a separate variant of the item.
        target = {"Weapon": "OtherWorldly", "Armor": "OtherWorldly", "Accessory": "Rift"}
        choices = [v for v in variants if int(v["Grade"]) == grade and (
                       v["Rarity"] == "OtherWorldly" if source["Category"] == "Shard"
                       else v["ComposeIndex"] == "0")
                   and (source["Category"] == "Shard" or v["SubGroup"] == target.get(source["Category"]))]
    else:
        choices = [v for v in variants if int(v["Grade"]) > grade and v["SubGroup"] == source["SubGroup"]]
    if not choices:
        raise ValueError(f"No matching higher variant of {source['Index']}")
    # Prefer the same model and rarity when the catalog contains variants.
    return int(min(choices, key=lambda v: (int(v["Grade"]), v["Prefab"] != source["Prefab"],
                                           v["Rarity"] != source["Rarity"], v["IconName"] != source["IconName"]))["Index"])


def generate():
    with (DB / "SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
        items = {int(r["Index"]): r for r in csv.DictReader(f)}
    families = defaultdict(list)
    for item in items.values():
        families[family(item)].append(item)
    recipes = {}
    for idx, item in items.items():
        grade = int(item["Grade"])
        for field in ("ComposeIndex", "BonusReset"):
            recipe = int(item[field])
            if not recipe or recipe in recipes:
                continue
            mats = []
            price = max(1, int(item["SellPrice"])) * 4
            if field == "BonusReset":
                output = idx  # The reset action edits the owned item in place.
                mats.append(dict(Index=97200, Value=max(1, (grade + 4) // 5)))
            elif item["Category"] == "Shard" and 3750000 <= recipe < 3750100:
                output = 3150100 + recipe - 3750000
                assert item["Rarity"] == "OtherWorldly" and items[output]["Rarity"] == "Hero"
                price = 30000
                mats.append(dict(Index=idx, Value=2))
            elif item["Category"] == "Expendable":
                if idx in gear.EXCHANGES:
                    price, output, required = gear.EXCHANGES[idx]
                else:
                    output, required = EXCHANGES[idx]
                if required > 1:
                    mats.append(dict(Index=idx, Value=required - 1))
            else:
                output = upgrade(item, families[family(item)])
                if item["Category"] in ("Armor", "Weapon"):
                    # Rebuild from the same ownership routes used by the
                    # bundle builder, including cross-depth boss rewards.
                    routes = item.get("DropQuestIndex", "").split(",")
                    card = next((int(r.split("_")[0]) for r in routes
                                 if r and r.split("_")[0].isdigit()
                                 and int(r.split("_")[0]) in rift_forge.rifts.ALL_CARDS), None)
                    if grade == 25 and idx >= gear.BASE and card and 3160000 in items:
                        mats.append(dict(Index=rift_forge.part_for(card,idx), Value=1))
                    else:
                        mats.append(dict(Index=97200, Value=max(1, grade // 5)))
            assert output in items and all(m["Index"] in items for m in mats)
            recipes[recipe] = dict(Index=recipe, Price=price, UnlockPrice=0, MakeNeedLevel=1,
                                   Materials=mats, ResultIndex=output, ResultCount=1, ResultType=0)
    return [recipes[k] for k in sorted(recipes)]


if __name__ == "__main__":
    rows = generate()
    path = DB / "SystemData_Recipe.json"
    path.write_text("[\n  " + ",\n  ".join(json.dumps(row) for row in rows) + "\n]\n", encoding="utf-8")
    print(f"Generated {len(rows)} local recipes")
