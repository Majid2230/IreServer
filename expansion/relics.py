"""Native loadouts. Android and the server read the exact same price ladder."""
PRESETS = 16


def extend_presets(rows):
    # A row pays for its successor. Keep the current ten entries byte-for-byte
    # equivalent in value, including the existing tenth slot's unlock quote.
    def price(n):
        return {"Num": n, "GoldPrice": (n-1)*50000}
    if rows != [price(n) for n in range(1, 11)]:
        raise ValueError("Unexpected preset ladder")
    rows.extend(price(n) for n in range(11, PRESETS+1))


def audit(items, curves, recipes):
    """Read the baked Android objects, including *each* legal plus level.

    Compare bare and max-polish envelopes separately. Attack is physical
    plus elemental before mitigation. Armor compares defense plus four
    resists, independent of situational traits, skill rolls and stamina.
    Report actual downgrades on stock branches as well as new tracks.
    """
    from collections import Counter, defaultdict
    from math import floor, isfinite
    from struct import Struct
    fp = Struct("<f")
    caps = {0: 0}
    for row in curves:
        if not row["Exp"]:
            caps[row["Index"]] = row["Level"]
    assert caps == {0: 0, 1: 40, 3: 50, 4: 55, 5: 60, 6: 65, 7: 70}
    forge = {r["Index"]: r["ResultIndex"] for r in recipes}
    by_id = {r["Index"]: r for r in items if r["Category"] in (0, 1)}
    levels = {}
    tiers = defaultdict(Counter)
    ladder = {}
    matched = {}
    checks = Counter()
    lower = defaultdict(list)
    for uid, item in by_id.items():
        tier, grade, kind = item["Rarity"], item["Grade"], item["Type"]
        a, roll = item["Ability"], item["Lookup"]
        weapon = not item["Category"]
        stats = ("AttackPower", "ElementPower") if weapon else (
            "DefensePower", "FireResist", "WindResist", "ElectronicResist", "DarknessResist")
        growth = [(a["Ability"][k], a["Tc"+k]) for k in stats]
        for k in stats + (("Force", "CriticalRate", "AbnormalPower") if weapon else ("Stability",)):
            assert isfinite(a["Tc"+k]) and a["Tc"+k] >= 0, (uid, k)
            assert isfinite(a["Ability"][k]) and a["Ability"][k] >= 0, (uid, k)
        bonus = (roll["BonusAttackPower"] + roll["BonusElementPower"]) if weapon else 0
        assert min(roll[k] for k in ("BonusAttackPower", "BonusElementPower", "BonusAbnormalPower")) >= 0
        cap = caps[item["TranscendenceIndex"]]
        if tier in ("Mythical", "Chaos"):
            assert cap == (65 if tier == "Mythical" else 70)
        if uid == 3150000:
            checks["private_test_blade"] += 1
            continue
        result = []
        tiers[tier]["weapons" if weapon else "armor"] += 1
        tiers[tier]["grades"] |= 1 << grade
        tiers[tier]["cap"] = max(cap, tiers[tier]["cap"])
        for plus in range(cap+1):
            value = sum(raw+floor(fp.unpack(fp.pack(rate*plus))[0]) for raw, rate in growth)
            assert not result or value >= result[-1][0], (uid, plus)
            result.append((value, value+bonus))
            tiers[tier]["levels"] += 1
            if weapon:
                key = (tier,kind,grade,plus)
                lo, hi = ladder.get(key, (0,0))
                ladder[key] = max(lo,value),max(hi,value+bonus)
                if 180000 <= uid < 181000:
                    continue
                mix = key+(a["ElementType"],a["AbnormalType"])
                lo,hi = matched.get(mix,(0,0))
                matched[mix] = max(lo,value),max(hi,value+bonus)
        levels[uid] = result
    for uid, values in levels.items():
        item = by_id[uid]
        tier = item["Rarity"]
        if item["Category"] == 0 and tier in ("Mythical","Chaos"):
            for plus, pair in enumerate(values):
                # Lower tiers stop growing at their own cap.
                key = (item["Type"], item["Grade"], min(60,plus))
                legend = ladder["Legendary", *key]
                checks["apex_vs_legendary"] += 2
                scale = 1.05 if tier == "Mythical" else 1.05**2
                if any(new+1e-6 < base*scale for new,base in zip(pair,legend)):
                    lower["apex_floor"].append((uid,plus,pair,legend))
                if tier == "Chaos":
                    myth = ladder.get(("Mythical", *key[:2], min(65,plus)))
                    if myth:
                        checks["chaos_vs_mythical"] += 2
                        if any(new <= base for new,base in zip(pair,myth)):
                            a=item["Ability"]
                            rival=matched.get(("Mythical",*key[:2],min(65,plus),a["ElementType"],a["AbnormalType"]))
                            equal=rival and any(new<=base for new,base in zip(pair,rival))
                            issue="same_channel_overlap" if equal else "mixed_channel_overlap"
                            lower[issue].append((uid,plus,pair,myth))
        target = item["UpgradeIndex"] or forge.get(item["ComposeIndex"])
        if target not in levels:
            continue
        after = levels[target]
        for plus,(before,new) in enumerate(zip(values,after)):
            checks["upgrade_pairs"] += 1
            if any(x<y for x,y in zip(new,before)):
                label = "stock" if uid < 3000000 else "expansion"
                lower[label+"_regressions"].append((uid,target,plus,before,new))
    # Check adjacent-tier ceilings at every shared grade and plus level.
    # Use the same weapon type, element and status. Blood Memory specimens
    # are non-upgradable loaners. Their temporary budgets are out of scope.
    order = ("Normal", "OtherWorldly", "Hero", "Legendary", "Mythical", "Chaos")
    for (tier, kind, grade, plus, element, status),pair in matched.items():
        rank = order.index(tier)
        if not rank:
            continue
        previous = matched.get((order[rank-1],kind,grade,plus,element,status))
        if previous is not None:
            checks["adjacent_tier_endpoints"] += 2
            if any(v < old for v,old in zip(pair,previous)):
                lower["ceiling_overlap"].append((tier,kind,grade,plus,element,status,pair,previous))
    for row in tiers.values():
        row["grades"] = bin(row["grades"]).count("1")
    return {"tiers":dict(tiers), "checks":checks, "findings":{
        k:{"cases":len(v),"items":len({t[0] for t in v}),"examples":v[:5]} for k,v in lower.items()}}


def mend_ladders(items):
    """Small upwards-only repairs. Never reroll existing equipment."""
    from math import ceil
    from . import gear
    by_id = {i["Index"]: i for i in items}
    for helm in (856105, 956105):
        for slot in range(5):
            uid = helm+5000*slot
            row = by_id[uid]
            assert row["Grade"] == 18 and row["Category"] == 1
            for field in gear._FIELDS:
                value = gear._raw(row)
                left, right = (gear._raw(by_id[k])[field] for k in (uid-1, uid+1))
                value[field] = max(value[field], type(value[field])(gear._round((left+right)/2)))
    # This particular grade-30 Faint boot trades wind for fire and lightning.
    # Keep those alternate resists, matching its sibling's combined budget.
    boot = gear._raw(by_id[76171])
    other = gear._raw(by_id[76170])
    assert boot["Stability"] < other["Stability"]
    boot["Stability"] = other["Stability"]
    boot["DefensePower"] += max(0, sum(other[k]-boot[k] for k in gear._FIELDS))

    # Both blades are pure Night, without a status channel. At some grades
    # a fully polished Western Dusk lost to Midnight Arc. Keep earned rolls
    # and the same plus growth, add a small lead on both roll endpoints.
    for grade in range(16,31):
        high,low = by_id[3134000+grade],by_id[3046240+grade]
        for item in (high,low):
            assert (item["Ability"]["ElementType"],item["Ability"]["AbnormalType"]) == (3,-1)
            assert gear._raw(item)["AttackPower"] == 0
        assert gear._tc(high) == gear._tc(low)
        extra = low["Lookup"]["BonusElementPower"]-high["Lookup"]["BonusElementPower"]
        gear._raw(high)["ElementPower"] = float(max(gear._power(high),ceil(gear._power(low)*1.01)+max(0,extra)))
