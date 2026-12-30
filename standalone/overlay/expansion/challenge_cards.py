"""One offline calendar. Card order, twists and prizes have independent streams."""
from collections import Counter
from copy import deepcopy
import csv
from functools import lru_cache
from pathlib import Path
import random

from .guild_supply import A, S, II, III, IV, V, RIFT, KEY, SKILL, WEAPON, ARMOUR, NAMES

PERIOD = 72 * 3600
VI, VII = 97755, 97756
GEMS = {5:200, 10:350, 15:700}
GOLD = (30000,75000,150000)
XP = (20000,50000,100000)
UNIQUE = (3090600,3090601,3090602,3090603)
TITLES = ("Executioner's Ring","Abyssal Necklace","Nightmare Bracelet","Wanderer's Cloak")
TRAITS = ("Boss Rush. Deal 12% more damage to bosses below 30% HP.",
          "Endless Abyss. Recover 2% HP on a kill, once every 3s.",
          "Nightmare. Perfect dodge grants 25% more status buildup for 4s.",
          "NG+ March. Elite and boss kills restore 20% stamina and grant 8% attack for 6s.")
LABELS = {**NAMES, 98763:"Tear of the Wound", VI:"Memory VI", VII:"Memory VII", **dict(zip(UNIQUE,TITLES))}
POOLS = (
    ((30,A,5),(5,S,1),(20,RIFT,10),(10,KEY,1),(20,II,10),(10,III,5),(5,IV,3)),
    ((15,A,10),(20,S,2),(15,RIFT,25),(10,KEY,2),(15,III,10),(15,IV,8),(8,V,5),(2,VI,2)),
    ((25,S,4),(15,RIFT,50),(10,KEY,3),(15,IV,15),(15,V,8),(10,VI,5),(5,VII,3),(5,SKILL,1)))
def bake(tables, csvs):
    from . import gear
    items = {m["Index"]:m for m in tables["Item"]}
    raw = {int(m["Index"]):m for m in csvs["Item"]}
    labels = {m["Keyword"] for m in tables["Localize_EN"]}
    for pos, idx in enumerate(UNIQUE):
        src = 3090240 + pos
        item = deepcopy(items[src])
        if idx in items or str(idx) in labels:
            raise ValueError("Challenge item collision")
        item.update(Index=idx, Localize=str(idx), Group="Trial"+str(pos), DropQuestIndex=[])
        # Preserve the native accessory template, including the cape visuals.
        row = dict(raw[src], DropQuestIndex="0_0")
        gear._emit(tables,csvs,row,item,TITLES[pos],TRAITS[pos],labels)
        csvs["Item"][-1]["DropQuestIndex"]="0_0"

# Every member is on the Nightmare team. Use the combat-ready campaign
# version instead of raid-specific mounted actors and scripted invulnerables.
NIR, MUNIN, BRIDE, KING, PROWLER = 182502,182632,182482,182592,182593
SENTRY, KNIGHT, AKER, SOLDIER, HOUND = 184012,184022,184042,184053,184062
KLAUS, DUST, FAINT, MORGAN, PALE = 184082,184142,184164,184252,184284
WATCH, GATE, DAINN, RECTOR, VIDAR = 184392,184402,184503,184612,184573
WEST, MOT, SUN, PIKE, SHADE = 184622,184603,181014,184162,184592
NAMES_BOSS = {182662:"Morgan",182663:"Aker",182712:"Bloodwed",182713:"Lyrius",
 NIR:"Nir",MUNIN:"Munin",BRIDE:"Bloodwed",KING:"Lyrius",PROWLER:"Prowler",
 SENTRY:"Sentry",KNIGHT:"Sunken Knight",AKER:"Aker",SOLDIER:"Shadow Soldier",HOUND:"Rifthound",
 KLAUS:"Klaus",DUST:"Dust",FAINT:"The Faint",MORGAN:"Morgan",PALE:"Pale Shadow",
 WATCH:"Destroyer",GATE:"Gatekeeper",DAINN:"Dainn",RECTOR:"Rector's Shadow",VIDAR:"Vidar",
 WEST:"Western Shadow",MOT:"Mot",SUN:"Unsetting Sun",PIKE:"Sunken Halberd",SHADE:"Munin's Shadow"}
GROUPS = (
 ((SENTRY,PROWLER),(KNIGHT,AKER),(NIR,MUNIN),(MORGAN,KNIGHT),(AKER,PROWLER),(NIR,SENTRY),(KNIGHT,PIKE)),
 ((HOUND,SOLDIER),(HOUND,FAINT),(SOLDIER,KLAUS)),
 ((DUST,FAINT),(KING,GATE),(KLAUS,PALE),(BRIDE,DAINN),(GATE,DAINN),(MORGAN,BRIDE),(KING,PALE)),
 ((WATCH,VIDAR),(VIDAR,GATE),(WATCH,DAINN)),
 ((WEST,RECTOR),(SHADE,WEST),(RECTOR,SHADE),(VIDAR,RECTOR),(WATCH,SHADE),(WEST,VIDAR)),
 ((MOT,SUN),(MOT,RECTOR),(MOT,WEST)))
# Key count comes from the original spawners. Never advertise an extra leader.
MAPS = (20003,20008,20010,20013,20014,20017,20021,20024,20027,20029,
        20034,20036,20039,20043,20046,20048,20049,20054,20056,20061)
PAIRS = (20032,20055)
PATROLS = (("Bone archers",182671,182650,182590),("Ash hounds",182691,182620,182600),
           ("Dolls of silence",182480,182621,182630),("Lost vanguard",182711,182691,182710),
           ("Night watch",182621,182600,182620))
# Bit order shared with TrialRules.cs. Each row adds at most one rule per family.
RULES = (
 "Sanctuary / stay in the shrinking circle", "Moving refuge / follow the circle",
 "The hunt / evade the pursuing blade", "Meteor rain / leave the marked ground",
 "Blood debt / kills heal, time drains HP", "Swarm / survive 90s and defeat the leaders",
 "Lightning / cross the charged path", "Cursed ground / keep moving",
 "Darkness / a shorter field of view", "Mirrors / defeat corrupted champions",
 "Volatile / corpses explode", "Immortals / finish both within 10s",
 "Flames / evade the revolving fire", "Parasite / kill the healer",
 "Fracture / avoid the broken ground", "Relay / bosses trade initiative",
 "Blood pools / avoid lingering scars", "Ward / break their shared shield",
 "Patrol / repel reinforcements", "Hoard / catch the golden courier",
 "Assault / a third champion joins", "Ambush / an elite blocks the road")
def bit(i):
    return 1 << i

@lru_cache(maxsize=32)
def layout(scene):
    from QuestsHandlers.quests_handler import spawner_index
    valid = spawner_index.find_spawners_for_quest(scene,("Monster",))
    return tuple((p["guid"],p["parent"].startswith("KeyMother") or p["name"].startswith("[Boss]"))
                 for p in sorted(valid,key=lambda p:(p["parent"],p["guid"])))

@lru_cache(maxsize=1)
def weaknesses():
    keys=("DefensePower","FireResist","WindResist","ElectronicResist","DarknessResist")
    status=("PoisonResist","StunResist","WeakResist","ExplosionResist")
    result={}
    with (Path(__file__).resolve().parents[1]/"DB_Data"/"SystemData_Monster.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            idx=int(r["Index"])
            if idx not in NAMES_BOSS and not 182480<=idx<=182713:continue
            dmg=min(range(5),key=lambda n:float(r[keys[n]]))
            deb=min(range(4),key=lambda n:float(r[status[n]]) if float(r[status[n]])>0 else float('inf'))
            result[idx]=("Physical","Fire","Wind","Lightning","Night")[dmg]+" / "+("Poison","Stun","Curse","Burst")[deb]
    return result

def stream(seed,cycle,mode,salt):
    return random.Random(f"trials96/{seed}/{cycle}/{mode}/{salt}")

@lru_cache(maxsize=16)
def deck(seed,cycle,mode):
    rng=stream(seed,cycle,mode,"order")
    pairs=[]
    for i,g in enumerate(GROUPS):
        pairs.extend(rng.sample(g,1 if i%2 else 4))
    maps=rng.sample(MAPS,len(MAPS))
    patrols=sum((rng.sample(range(5),5) for _ in range(4)),[])
    # Relay and Immortals need two simultaneous objectives. Mirrors use
    # maps with native Corrupt spawners. Keep terrain rules on open arenas.
    twist=rng.sample([0,1,2,3,4,5,6,7,8,9,10,11,12,13,14],15)
    return tuple(pairs),tuple(maps),tuple(patrols),tuple(twist)

def draw(s,mode,floor):
    cycle=s["cycle"]
    i=(floor-1)%15
    tier=i//5
    rng=stream(s["seed"],cycle,mode,floor)
    pairs,maps,patrols,twist=deck(s["seed"],cycle,mode)
    patrol=patrols[(floor-1)%20]
    duo=pairs[i]
    extra=0
    mask=0
    if mode==0 or mode==1 and floor%5==0:
        scene=rng.choice(PAIRS)
        leaders=duo
        if mode==1:
            if floor>=15:
                mask=bit(20)
                extra=next(x for x in (SOLDIER,FAINT,PIKE) if x not in duo)
            elif floor==10:mask=bit(15)
        else:
            if i==14:mask=bit(15)
            elif MORGAN in duo:mask=bit(18)
            elif KING in duo:mask=bit(17)
            elif BRIDE in duo:mask=bit(16)
            elif i>=2:mask=bit(rng.choice((15,17,6,18) if tier else (15,18)))
    elif mode==1:
        scene=maps[(floor-1-floor//5)%len(maps)]
        leaders=(PATROLS[patrol][1+floor%3],)
        mask=bit(18)
        if floor>5:mask|=bit(rng.choice((3,6,7,10,14)))
    elif mode==2:
        primary=twist[i]
        scene=20055
        leaders=duo
        mask=bit(primary)
        # Avoid pairing confined movement with forced movement, exploding
        # crowds with survival, or immunity with a time-limited kill pair.
        if tier:
            second=[8,10,13] if primary in (0,1,2,3,6,7,12,14) else [3,6,7,14]
            if primary in (5,11):second=[3,6]
            mask|=bit(rng.choice(second))
        if tier==2:
            third=[8,10,13,18] if primary not in (5,11) else [8]
            if primary in (4,9,10,13):third=[8,18]
            mask|=bit(rng.choice([x for x in third if not mask&bit(x)]))
    else:
        scene=maps[i]
        picks=tuple(dict.fromkeys(duo+pairs[tier*5+(i+1)%5]))
        leaders=picks[:sum(key for _,key in layout(scene))]
        extra=rng.choice([x for x in (SENTRY,PIKE,KNIGHT,184052) if x not in leaders])
        mask=bit(21)
        if rng.randrange(5)==0:mask|=bit(19)
        if tier:mask|=bit(rng.choice((3,6,7,10,14)))
    # 20032 has separate trigger volumes. A ward, relay or survival
    # objective there could require an enemy that has not yet spawned.
    if mask&(bit(5)|bit(11)|bit(15)|bit(17)|bit(20)):scene=20055
    return dict(scene=scene,leaders=list(leaders),patrol=patrol,offset=rng.randrange(3),
                extra=extra,mask=mask,roll=rng.randrange(1,1<<29))

def actors(stage):
    result=[]
    rows=layout(stage["scene"])
    mobs=PATROLS[stage["patrol"]][1:]
    j=k=0
    for uid,key in rows:
        if key:
            idx=stage["leaders"][k%len(stage["leaders"])]
            k+=1
        else:
            idx=mobs[(j+stage["offset"])%3]
            if stage["mask"]&bit(21) and j==sum(not v for _,v in rows)//2:idx=stage["extra"]
            j+=1
        result.append(dict(uid=uid,index=idx,spawner_type=1,drop_items=[]))
    return result

def roll(pool,value):
    for weight,item,count in pool:
        if value<weight:return item,count
        value-=weight
    raise ValueError("Missing Challenge reward")

def claims(route):
    # Legacy runs may begin midway through the new track. Earlier milestones
    # remain claimable on a return visit, without paying later ones twice.
    return route.get("claims",(1<<min(15,route.get("paid",0)))-1)

def prize(s,mode,floor,aura):
    route=s[str(mode)]
    tier=min(2,(floor-1)//5)
    fresh=not (claims(route)&bit(floor-1)) if floor<=15 else floor>route.get("paid",0)
    rng=stream(s["seed"],s["cycle"],mode,"prize"+str(floor))
    items=Counter()
    gems=0
    if fresh and floor<=15:
        index,n=roll(POOLS[tier],rng.randrange(100))
        items[index]+=n
        gems=GEMS.get(floor,0)
        if floor==5:items[rng.choice((WEAPON,ARMOUR))]+=1
        if floor==10:items.update({IV:10,S:3})
        if floor==15:items.update({V:10,VI:5,VII:2})
        if floor in (10,15) and (floor==15 and route.get("miss",0)>=9 or
                                 rng.randrange(100)<(5 if floor==10 else 15)):
            items[UNIQUE[mode]]+=1
    elif fresh and mode==1 and floor%5==0:
        items[RIFT]=10
        items[S]=1
    factor=(125 if aura==3 else 100) if fresh and floor<=15 else (25 if aura==3 else 20)
    return dict(gold=GOLD[tier]*factor//100,xp=XP[tier]*factor//100,gem=gems,
                items=dict(items),first=fresh)

def describe(stage):
    mask=stage["mask"]
    ids=list(dict.fromkeys(stage["leaders"]+([stage["extra"]] if mask&bit(20) else [])))
    name=" + ".join(NAMES_BOSS.get(x,PATROLS[stage["patrol"]][0]) for x in ids)
    weak="   ·   ".join(weaknesses()[x] for x in ids)
    rules="\n".join(v for i,v in enumerate(RULES) if mask&bit(i))
    return name,weak,rules or "Duel / defeat both leaders"

def label(prize):
    parts=[]
    for idx,n in prize["items"].items():
        name=LABELS[int(idx)]
        if n==1:
            if name.endswith(" boxes"):name=name[:-2]
            elif name.endswith((" Shards"," Keys")):name=name[:-1]
        parts.append(f"{n} {name}")
    return "   ·   ".join(parts)
