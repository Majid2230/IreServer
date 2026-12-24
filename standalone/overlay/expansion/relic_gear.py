"""Relic-only families. Addresses are stable across ranks and releases."""
from collections import defaultdict
from copy import deepcopy

BASE = 3_230_000
LIMIT = BASE + 40 * 40
# Root, name, class artwork, first/second element, first/second effect, passive skill.
# Use the standard ability IDs. Physical has no element.
P,F,W,L,N = -1,0,1,2,3
S,C,T,B = 0,1,2,3
WEAPONS = {
    3230000: ("Gravebind",       930167, P,P,C,T, 15),
    3230040: ("Viper's Brand",   935629, F,P,B,T,  6),
    3230080: ("Iron Fangs",      945067, P,P,S,T,  3),
    3230120: ("Carrion Wings",   946129, W,P,C,T,  2),
    3230160: ("Storm Needle",    951179, L,P,S,T,  6),
    3230200: ("Hollow Reed",    1655129, W,P,C,T, 25),
    3230240: ("Furnace Ward",   1655079, F,L,S,C, 25),
    3230280: ("Tempest Ward",   1655179, W,L,B,S,  3),
    3230320: ("Cinder Fang",     951079, F,L,B,T,  6),
    3230360: ("Thunder Pike",    941523, F,L,S,T, 15),
}
# Name, rarity, matching helm, S+ MAX totals (physical, poise, flame, wind,
# lightning, night), intrinsic skill sequence. Each suit has five distinct slots.
SUITS = {
    3230400: ("Emberwing",      "Mythical",955179,(18200,8400,30000,24300,6800,11500),(11,12,2,23,37)),
    3230600: ("Stormglass",     "Mythical",955379,(16400,8000,6400,26900,30700,9800),(13,12,1,22,24)),
    3230800: ("Ashen Gale",     "Chaos",   955879,(20700,9400,33700,27300,7600,12800),(12,11,3,21,37)),
    3231000: ("Pyre Knight",    "Chaos",   955829,(26800,10600,30200,6900,27900,8500),(11,13,5,39,25)),
    3231200: ("Mourning Flame", "Chaos",   956279,(12900,8800,31800,11700,8600,34400),(14,11,0,23,20)),
    3231400: ("Thunderhead",    "Chaos",   955579,(18500,9000,7200,30100,34300,10900),(13,12,24,2,1)),
}
WEAPON_PAGES = (("Grave and Flame",0),("Twin Fangs",2),("Storm and Reed",4),
                ("Chaos Wards",6),("Fang and Pike",8))


def groups():
    for title, start in WEAPON_PAGES:
        yield title, 0, tuple("Reliquary_"+str(BASE+40*(start+i)) for i in range(2))
    for root, (title,*_) in SUITS.items():
        yield title, 1, tuple("Reliquary_"+str(root+40*i) for i in range(5))


def pieces():
    for root,(title,skin,_,second,*_) in WEAPONS.items():
        yield root,title,"Mythical" if second==P else "Chaos",skin,None
    for suit,(title,rarity,skin,*_) in SUITS.items():
        for slot,name in enumerate(("Helm","Cuirass","Cuisses","Gauntlets","Boots")):
            yield suit+40*slot,title+" "+name,rarity,skin+5000*slot,slot


def _share(total,slot):
    # Round cumulative fractions so the displayed suit totals are exact.
    from .gear import _round
    edges = (0,19,50,73,85,100)
    return _round(total*edges[slot+1]/100)-_round(total*edges[slot]/100)


def _armour(item, cap, root, slot, tier):
    from . import gear
    _,_,_,totals,skills = SUITS[root-40*slot]
    raw = gear._raw(item)
    for key,total in zip(gear._FIELDS,totals):
        factor = _share(total,slot)/gear._raw(cap)[key]
        value = gear._round(raw[key]*factor)
        raw[key] = value if key=="Stability" else float(value)
        item["Ability"]["Tc"+key] = gear._fp(item["Ability"]["Tc"+key]*factor)
    fixed=[(skills[slot],4+tier+item["Grade"]//5)]
    if item["Grade"] >= 21:
        fixed.append((skills[(slot+1)%5],3+tier))
    gear._skill(item,fixed)


def apply(tables,csvs):
    from . import gear, return_gear
    items = {x["Index"]:x for x in tables["Item"]}
    rows = {int(x["Index"]):x for x in csvs["Item"]}
    emitted = {r["Keyword"] for r in tables["Localize_EN"]}
    if any(BASE <= j < LIMIT for j in items) or any(str(k) in emitted for k in range(BASE,LIMIT,40)):
        raise ValueError("Occupied Relic equipment range")
    ladder = defaultdict(list)
    for x in items.values():
        if x["Category"]==0 and x["Rarity"]=="Legendary":
            ladder[x["Type"],x["Grade"]].append(x)
    for root,name,rarity,skin,slot in pieces():
        tier=gear.TIERS.index(rarity)
        lore="Relic V or VI only." if tier==3 else "Relic V, VI or VII only."
        weapon = slot is None
        # Same-slot native art and gold curves, with a regular escalating
        # armour stat curve to avoid inheriting flat or regressing grades.
        cap = items[skin if weapon else 957029 + 5000*slot]
        assert cap["Rarity"]=="Legendary" and cap["Grade"]==30
        for grade in range(16,31):
            source=items[cap["Index"]-30+grade]
            assert source["Grade"]==grade and source["Type"]==items[skin]["Type"]
            item=deepcopy(source)
            idx=root+grade
            item.update(Index=idx,Localize=str(root),Group="Reliquary_"+str(root),
                        Rarity=rarity,SubGroup=rarity,DropQuestIndex=[],UpgradeIndex=0,
                        Compose=0,ComposeIndex=0,DisassembleRewardIndex=0)
            gear._skin(item,items[skin])
            if grade<30 and grade%5:
                item["UpgradeIndex"]=idx+1
            elif grade<30:
                item["Compose"]=2
                gear._recipe(tables,item,idx+1,97200,grade//5,4*max(1,item["SellPrice"]))
            if weapon:
                _,_,first,_,effect,_,skill=WEAPONS[root]
                return_gear._weapon(item,0,tier,ladder)
                # Hollow Reed combines two separately rounded legacy attack
                # channels into Wind. Allow one point for the float32 floor.
                if root == 3230200:
                    gear._raw(item)["ElementPower"]+=1.
                # All new lines use the same effect budget as a dual-status
                # weapon even when the cosmetic reference had no buildup.
                gear._raw(item)["AbnormalPower"]=float(gear._round(gear._power(item)*.32))
                item["Ability"]["TcAbnormalPower"]=gear._fp(gear._tc(item)*.32)
                item["Lookup"]["BonusAbnormalPower"]=gear._round(gear._raw(item)["AbnormalPower"]*.25)
                gear._skill(item,[(16+effect,4+tier+grade//5),(skill,3+tier)])
            else:
                _armour(item,cap,root,slot,tier)
            for key in ("MinShardSlot","MaxShardSlot"):
                item[key]=min(item["LimitShardSlot"],item[key]+tier-2)
            gear._emit(tables,csvs,rows[source["Index"]],item,name,lore,emitted)
