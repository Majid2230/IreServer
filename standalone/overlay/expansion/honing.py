"""Forge costs, typed material checks and edition 62 progression."""
import random

from . import arsenal, forge_slot

# Order matches BMNet.AbnormalType (Stun, Curse, Poison, Burst).
ORBS = (98205, 98207, 98206, 98208)
TIMED = {176000:(98200,98207), 176010:(98204,), 176020:(98203,98205),
         176030:(98202,98208), 176040:(98201,98206)}


def seed(slot, info):
    """Only called on the two new-item paths, never on load or inspection."""
    if not info or info["Category"] != "Weapon" or not info["BonusReset"] or "bonus_roll" in slot:
        return
    limits = forge_slot.caps(info)
    # A separate RNG keeps the sequence of actual loot draws independent.
    rng = random.SystemRandom()
    slot["bonus_roll"] = {k: min(max(0, cap-1), (rng.randint(60,80)*cap+50)//100)
                          for k,cap in zip(forge_slot._HONES, limits)}
    slot["hone_caps"] = limits


def cost_options(target, info, recipe):
    """One stack per uncapped stat pool, with either matching secondary type."""
    spec = arsenal.profile(info["Index"])
    options = []
    for mat in recipe["Materials"]:
        i = mat["Index"]
        pool = 0 if i == 98200 else 1 if 98201 <= i <= 98204 else 2
        if target[forge_slot._HONES[pool]] >= forge_slot.caps(info)[pool]:
            continue
        choices = [i]
        if spec and pool == 1 and spec[1] >= 0:
            choices.append(98201 + spec[1])
        if spec and pool == 2 and spec[3] >= 0:
            choices.append(ORBS[spec[3]])
        options.append((choices, mat["Value"]))
    return options


def accepts(costs, owned):
    if not costs or not owned or len(owned) != len(costs):
        return False
    return all(sum(s["item_index"] in choices and n == qty for s,n in owned) == 1
               for choices,qty in costs)


def improve(target, info):
    limits = forge_slot.caps(info)
    target["bonus_roll"] = {
        key: random.randint(target[key]+1, cap) if target[key] < cap else target[key]
        for key,cap in zip(forge_slot._HONES, limits)}
    target["hone_caps"] = limits


def bake(tables, csvs):
    by_id = {int(i["Index"]):i for i in csvs["Item"]}
    recipes = {r["Index"]:r for r in tables["Recipe"]}
    old = {r["BonusReset"] for r in tables["Item"] if r["BonusReset"]}
    used = {}
    for item in tables["Item"]:
        idx = item["Index"]
        row = by_id[idx]
        if row["Group"].startswith("MemoryOf"):
            continue
        if (row["Category"] in ("Weapon","Armor") and row["Rarity"] == "Hero"
                and 26 <= item["Grade"] <= 30):
            amount = (2,4,6,8,13)[item["Grade"]-26]
            item.update(Disassemble=1, DisassembleRewardIndex=97753, DisassembleRewardAmount=amount)
            row.update(Disassemble="1", DisassembleFixRewardIndex="97753",
                       DisassembleFixRewardAmount=str(amount),DisassembleRandomRewardIndex="0")
        key = item["BonusReset"]
        if not key:
            continue
        assert row["Category"] == "Weapon"
        a = item["Ability"]
        powers = item["Lookup"]
        mats = []
        if powers["BonusAttackPower"] > 0:
            mats.append(98200)
        if powers["BonusElementPower"] > 0:
            assert a["ElementType"] in range(4)
            mats.append(98201 + a["ElementType"])
        if powers["BonusAbnormalPower"] > 0:
            assert a["AbnormalType"] in range(4)
            mats.append(ORBS[a["AbnormalType"]])
        if not mats:
            item["BonusReset"], row["BonusReset"] = 0, "0"
            continue
        # D–B 1, A–S 2, S+ 3 per eligible pool. Preserve each gold price.
        qty = 1 + int(item["Grade"] > 15) + int(item["Grade"] > 25)
        original = recipes[key]
        signature = key, tuple(mats), qty
        if signature not in used:
            number = key if key not in used.values() else 3900000 + len(used)
            assert number == key or number not in recipes
            used[signature] = number
            recipes[number] = dict(original, Index=number, ResultIndex=idx,
                                   Materials=[dict(Index=i, Value=qty) for i in mats])
        item["BonusReset"] = used[signature]
        row["BonusReset"] = str(item["BonusReset"])
    assert old.issubset(set(used.values()))
    tables["Recipe"][:] = list(recipes.values())
    # The timed bonus is separate from the ordinary pickup roll. The UI
    # shows both items, while the server preserves the original pickup odds.
    grades = {(int(r["Index"]),int(r["BossGrade"])):r for r in csvs["WorldBoss"]}
    for r in tables["WorldBoss"]:
        choices = TIMED.get(r["Index"])
        if choices:
            ids = r["BonusDropItems"]
            assert choices[0] in ids
            ids.extend(i for i in choices if i not in ids)
            grades[r["Index"],r["BossGrade"]]["BonusDropItems"] = ",".join(map(str,ids))
    labels = {r["Keyword"]:r for r in tables["Localize_EN"]}
    labels["Tip_097"]["Contents"] = "Bonus Skills have ten upgrade steps. Each adds up to five points."
    labels["Tip_084"]["Contents"] = "Hone improves each unfinished weapon bonus. Dual powers can use either matching ingredient."
    for ingredients in TIMED.values():
        for mat in ingredients:
            entry = labels[str(mat)]
            entry["Contents"] += "\nTimed clears grant a matching Hone material."
            entry["Tooltip"] = entry["Contents"]
