"""Equipment sacrifice, disassembly and the three high-tier Relic recipes."""
from copy import deepcopy
from functools import lru_cache

RELIC_TIERS = ("Legendary", "Mythical", "Chaos")
MEMORY = {"Normal": 97751, "OtherWorldly": 97752, "Hero": 97753,
          "Legendary": 97754, "Mythical": 97755, "Chaos": 97756}
# (Memories at any level, extra matching shards only at reinforcement MAX).
# Both tuples are ordered A, S, S+. Transcendence does not affect either.
SALVAGE = {
    "Normal":       ((1,  5, 20),   (2,   3,   4)),
    "OtherWorldly": ((1,  5, 20),   (4,   6,   8)),
    "Hero":         ((1, 20, 20),   (6,   9,  12)),
    "Legendary":    ((1, 20, 20),  (50,  50,  50)),
    "Mythical":    ((20, 20, 20), (100, 100, 100)),
    "Chaos":       ((20, 20, 20), (200, 200, 200)),
}
SHARD_IDS = {"Weapon": (97017, 97022, 97027), "Armor": (97117, 97122, 97127)}
FEED = (5, 4, 3, 2)  # B, A, S, S+
REINFORCEMENT_PERCENT = (100, 105, 110, 117, 125)


def sacrifice_xp(original, rank, step):
    # One rounding at bake time. Unity and the service use this exact value.
    # Earned + XP is recovered separately and never gets this multiplier.
    return (original * FEED[rank] * REINFORCEMENT_PERCENT[step] + 50) // 100
# Memory -> Relic. Price follows four times the material sell price.
EXCHANGES = {97754:(97764,100), 97755:(97765,100), 97756:(97766,100)}
# Required win, display rarity, outcomes in thousandths. None awards two
# unopened chests. A second draw determines rank only for equipment.
RELICS = {
    97764:(5,"Mythical",((895,"Legendary"),(100,"Mythical"),(5,"Chaos"))),
    97765:(6,"Chaos",((900,"Mythical"),(50,"Chaos"),(50,None))),
    97766:(6,"Chaos",((800,"Chaos"),(200,None))),
}
RANKS = ((600,16),(300,21),(100,26))


def unlocked(player, idx):
    spec = RELICS.get(EXCHANGES[idx][0] if idx in EXCHANGES else idx)
    return spec is None or player.get("exp_depths", {}).get(str(spec[0]), 0) > 0


def _catalog(by_id):
    from . import gear, rifts, returns, forgotten, relic_gear
    # Only playable expansion lines, including the awakened Breakwater.
    # Do not infer eligibility from an old saved or retired Codex link.
    live = {forgotten.BREAKWATER}
    for d,p in rifts.ALL_CARDS.values():
        for m in returns.members(d,p):
            live.update(gear.main_gear(d,m))
            for tier in gear.bonus_tiers(d,m):
                live.update(gear.bonus_gear(d,m,tier))
    for slot in range(3):
        for level in range(gear.WORLD_FIRST,16):
            live.update(gear.world_gear(slot,level))
    live.update(root+16 for root,*_ in relic_gear.pieces())
    result = {t:[] for t in RELIC_TIERS}
    for i,r in by_id.items():
        if (r["Category"] not in ("Weapon","Armor") or r["Rarity"] not in result
                or int(r["Grade"])!=16 or (i>=gear.BASE and i not in live)
                or r["Group"].startswith("MemoryOf") or "Dummy" in r["Prefab"]):
            continue
        # Legacy Legendary gear uses uneven ID spacing. Validate the
        # entire contiguous A1..S+ MAX family, never round IDs modulo 40.
        for offset in range(15):
            step=by_id[i+offset]
            if (int(step["Grade"])!=16+offset or not step["IconName"] or
                    any(step[k]!=r[k] for k in ("Localize","Category","Type","Rarity"))):
                raise ValueError(("Broken Relic track",i,offset))
        result[r["Rarity"]].append(i)
    return {k:tuple(sorted(ids)) for k,ids in result.items()}


def appraisals(by_id):
    if not any(b in by_id for b in RELICS):
        return
    catalog = _catalog(by_id)
    for box, (_,_,weights) in RELICS.items():
        if box not in by_id:
            continue
        tiers = [(weight,catalog[t] if t else (box,)) for weight,t in weights]
        if sum(w for w,_ in tiers)!=1000 or not all(pool for _,pool in tiers):
            raise ValueError(("Invalid Relic",box))
        yield box,tiers


@lru_cache(maxsize=8)
def _family_starts(pool):
    return {root+step:root for root in pool for step in range(15)}


def prize(box,pool,inventory,rng):
    if pool==(box,):
        return box,2
    starts=_family_starts(pool)
    owned={starts.get(row["item_index"]) for row in inventory if row.get("item_count",0)>0}
    missing=tuple(i for i in pool if i not in owned)
    item=rng.choice(missing or pool)
    if box==97766:
        return item+10,1
    roll=rng.randrange(1000)
    for weight,grade in RANKS:
        if roll<weight:
            return item+grade-16,1
        roll-=weight
    raise ValueError("Invalid Relic rank")


@lru_cache(maxsize=1)
def _payouts():
    from . import gear
    # The native picker groups pieces by their fixed item. Keep Thread sets
    # separate so selecting a different suit never consumes a set by mistake.
    groups = {idx: tier for tier, idx in MEMORY.items()}
    for depth in (5, 6):
        for tier in gear.BONUS_TIERS[depth]:
            for suit in range(2):
                groups[gear._thread(depth, gear.TIERS.index(tier), suit)] = tier
    if set(groups) - set(MEMORY.values()) != {box - 100 for box in gear.REWOVEN}:
        raise ValueError("Unexpected Thread groups")
    rules = {}
    for fixed, tier in groups.items():
        memories, shards = SALVAGE[tier]
        for rank in range(3):
            memory = MEMORY[tier] if fixed != MEMORY[tier] else 0
            rules[fixed, rank] = (memory, memories[rank] if memory else 0, shards[rank])
    return rules


def extras(fixed, category, grade):
    if category not in SHARD_IDS or not 16 <= grade <= 30:
        return
    rank, level = divmod(grade - 16, 5)
    rule = _payouts().get((fixed, rank))
    if rule:
        memory, count, shards = rule
        if memory:
            yield memory, count
        if level == 4:
            yield SHARD_IDS[category][rank], shards


def preview_code():
    # Compile the exact additional outputs used by the service, including
    # the six Thread groups. The original label still supplies primary rewards.
    lines = ["namespace Ire { internal static class SalvageTable {",
             "internal static void Add(System.Collections.Generic.Dictionary<int,int> totals, SDataItem item) {",
             "int grade = item.Grade, category = (int)item.Category;",
             "if (grade < 16 || grade > 30 || (category != 0 && category != 1)) return;",
             "switch (item.DisassembleRewardIndex) {"]
    for fixed in sorted({k[0] for k in _payouts()}):
        lines.append(f"case {fixed}:")
        for rank in range(3):
            grade = 20 + 5 * rank
            # Thread has a second fixed reward at every level.
            lines.append(f"if (grade <= {grade}) {{")
            for idx, count in extras(fixed, "Armor", grade - 1):
                lines.append(f"SalvagePreview.Gain(totals, {idx}, {count});")
            weapon, amount = list(extras(fixed, "Weapon", grade))[-1]
            armour, same = list(extras(fixed, "Armor", grade))[-1]
            assert same == amount
            lines.append(f"if (grade == {grade}) SalvagePreview.Gain(totals, category == 0 ? {weapon} : {armour}, {amount});")
            lines.append("return; }")
        lines.append("break;")
    return "\n".join(lines + ["} } } }"])


def _memory_description(tier, numeral, num=100, required=None):
    origin = {"Hero": "Heroic", "OtherWorldly": "Otherworldly"}.get(tier, tier)
    a, s, plus = SALVAGE[tier][0]
    gate = f"Clear Rift {required}. " if required else ""
    return (f"Disassemble {origin} weapons or armour.\r\n"
            f"A gives {a}, S gives {s}, S+ gives {plus} at any level.\r\n"
            f"{gate}Compose {num} for Relic {numeral}.")


def _new_items(tables,csvs,items,rows):
    from . import gear
    emitted = {x["Keyword"] for x in tables["Localize_EN"]}
    for ordinal,(mat,(box,num)) in enumerate(EXCHANGES.items(),5):
        depth,rarity,weights = RELICS[box]
        numeral = ("V","VI","VII")[ordinal-5]
        origin = ("Legendary","Mythical","Chaos")[ordinal-5]
        required = "V" if depth == 5 else "VI"
        if {box,mat} & items.keys() or {str(mat),str(box)} & emitted:
            raise ValueError("Relic identifier already in use")
        material = deepcopy(items[97753])
        material.update(Index=mat, Localize=str(mat), Rarity=rarity,
                        SellPrice=50*ordinal, ComposeIndex=500000+mat)
        gear._emit(tables,csvs,rows[97753],material,"Memory "+numeral,
                   _memory_description(origin, numeral, num, required),emitted)
        reward=deepcopy(items[97763])
        reward.update(Index=box, Localize=str(box), Rarity=rarity, SellPrice=1500*ordinal)
        odds = ", ".join(f"{w/10:g}% {t or 'two Relic '+numeral}" for w,t in weights)
        rank = "A 60%, S 30%, S+ 10%." if box!=97766 else "S+ guaranteed on gear."
        gear._emit(tables,csvs,rows[97763],reward,"Relic "+numeral,
                   f"{odds}. {rank} Missing gear first. Clear Rift {required}.",emitted)
        recipe = deepcopy(next(row for row in tables["Recipe"] if row["Index"]==597753))
        recipe.update(Index=material["ComposeIndex"], Price=material["SellPrice"]*4,
                      Materials=[dict(Index=mat,Value=num-1)], ResultIndex=box)
        tables["Recipe"].append(recipe)


def bake(tables,csvs):
    from . import gear
    items = {r["Index"]:r for r in tables["Item"]}
    rows = {int(r["Index"]):r for r in csvs["Item"]}
    for idx,item in items.items():
        row=rows[idx]
        grade=item["Grade"]
        if item["Category"] not in (0,1) or grade<11 or row["Group"].startswith("MemoryOf"):
            continue
        rank,step=divmod(grade-11,5)
        item["TranscendenceEXP"] = sacrifice_xp(item["TranscendenceEXP"], rank, step)
        row["TranscendenceEXP"] = str(item["TranscendenceEXP"])
        tier=item["Rarity"]
        if rank == 0:
            continue
        if item["DisassembleRewardIndex"] + 100 in gear.REWOVEN:
            fixed = item["DisassembleRewardIndex"]
            if (item["Category"] != 1 or item["DisassembleRewardAmount"] != 1 or
                    _payouts()[fixed, rank - 1][:2] != (MEMORY[tier], SALVAGE[tier][0][rank - 1])):
                raise ValueError(("Wrong armour set or Memory", idx))
            continue
        count = SALVAGE[tier][0][rank - 1]
        reward = MEMORY[tier]
        item.update(Disassemble=1, DisassemblePrice=0, DisassembleRewardIndex=reward,
                    DisassembleRewardAmount=count)
        row.update(Disassemble="1", DisassemblePrice="0", DisassembleFixRewardIndex=str(reward),
                   DisassembleFixRewardAmount=str(count), DisassembleRandomRewardIndex="0")
    _new_items(tables,csvs,items,rows)
    labels = {v["Keyword"]:v for v in tables["Localize_EN"]}
    for tier, numeral in (("Normal","II"), ("OtherWorldly","III"), ("Hero","IV")):
        desc = _memory_description(tier, numeral)
        labels[str(MEMORY[tier])].update(Contents=desc, Tooltip=f"Memory {numeral}\r\n{desc}")
    labels["TRANSCENDENCEMENU"]["Contents"] = "B+ gear. MAX adds 25%.\r\nKeep 90% of + EXP."
