"""Rift expansion data and authoritative solo win rewards."""
from copy import deepcopy
from random import randrange, choice
from . import bosses, gear, returns

DEPTH = {4:'The Drowned City', 5:'The Last Foundry', 6:'The Vanished Sun'}
# Display the actual signature weapon or suit, including in the shard
# tooltip. Resolve from the catalog so a renamed piece cannot go stale.
def signature(depth, profile):
    if profile >= 5:
        from . import return_gear
        return return_gear.signature(depth,profile)
    rarity = gear.BONUS_TIERS[depth][-1]
    line = gear.RARE_LINES[depth, rarity][profile][0]
    if line >= 10:
        return gear.FAMILIES[depth][(line-10)//5] + ' Set'
    return (gear.WEAPONS[depth][line] if depth == 4 else gear.APEX[depth, line])[0]


def clear_label(depth, profile, rarity):
    return rarity


TACTICS = {
    4: ("Cross the light before the tide returns.", "Three knocks. Step through the rings.",
        "Slip through the gap between its claws.", "Vey strikes where you stood. Keep moving.",
        "Go inside the first toll, then leave the heart."),
    5: ("The brand burns twice. Step aside and wait.", "Each blow marks a different piece of floor.",
        "Leave the red vents, then approach the rim.", "Her train crosses the aisle after the vows.",
        "Watch the jaws. The third breath splits."),
    6: ("Stand in the gap in the blind king’s crown.", "The comet returns along a second path.",
        "10s each, then 10s together. Ice protects them.", "Leave the triangle before the stars meet.",
        "Cross the rim as the black sun opens."),
}

EARLY = (
    ('A Lantern at Sea', 'An empty boat has come ashore. The lantern at its bow is still warm. Step off the line of light.', 9, 20001, 5400, 335, 119, 153),
    ('Three Knocks', 'The bell answers from below the tide. Stand inside the quiet heart of the ring when it sounds.', 22, 20035, 12300, 815, 323, 398),
    ('The Unbarred Gate', 'A ferryman has paid your fare with a dead king’s tooth. Cross the gap before the gates close.', 40, 20063, 25200, 1500, 705, 937),
)
# Paid once per victory, regardless of party size, Mastery or Discovery.
SHARD = 96200
SHARDS_PER_WIN = {1: 3, 2: 5, 3: 8, 4: 14, 5: 17, 6: 25}
# A Lantern at Sea deliberately returns its entire shard entry cost on a win.
PRELUDE_PRICES = {175600: (3, 20), 175601: (4, 40), 175602: (5, 60)}
# The three original Klaus offerings are separate from the IV/V summon shards.
KLAUS = ((175050, 97600), (175150, 97601), (175250, 97602))
KLAUS_PERCENT = 5


def klaus_bonus(can_summon):
    """One independent draw per win. Deep can be saved before its gate opens."""
    if randrange(100) >= KLAUS_PERCENT:
        return None
    available = [item for card, item in KLAUS if can_summon(card)]
    return choice(available) if available else KLAUS[0][1]


EARLY_LOOT = (
    [30005,35005,40005,45005,55005,60005,65005,70005,75005,98950,98960,98970,97200,96200],
    [30010,35010,40010,45010,55010,98951,98961,98971,97200,96200,97300],
    [32250,37150,42150,47150,56088,61088,66088,71088,76088,98952,98962,98972,96200,97306],
)
# Never recycle a paid card ID for a different encounter.
RETIRED={175308:175405,175309:175405,175408:175305,175409:175305,175410:175305,
         175306:175305,175307:175305,175406:175405}

def index(depth, profile):
    if depth not in DEPTH or (profile not in range(5) and (depth,profile) not in returns.ROSTER):
        raise ValueError((depth, profile))
    # The client groups cards by Difficulty. Preserve paid summons, saved
    # tokens, counters and the scene key when a card moves between tabs.
    if (depth,profile)==(5,13): return returns.KERR
    return 175000+100*(depth-1)+returns.WINGS.get((depth,profile),profile)

CARDS = {index(d,p):(d,p) for d in DEPTH for p in range(5)}

RETURNS = {index(d,p):(d,p) for d,p in returns.ROSTER if (d,p) not in returns.WINGS}
ALL_CARDS = {**CARDS,**RETURNS}


def return_name(depth,profile):
    return returns.ROSTER[depth,profile].name


def rematch_shard(player,statue,grade):
    """One extra shard per world victory, rotating independently in each band."""
    if statue not in (176050,176060,176070) or not 1 <= grade <= 15:
        return None
    d=4+(grade-1)//5
    options=sorted(p for dep,p in RETURNS.values() if dep==d)
    key=str(d)
    progress=player.setdefault("return_shards",{})
    old=progress.get(key,0)
    progress[key]=old+1
    return offering(d,options[old%len(options)])


def summon_price(depth, profile):
    # Depth III ends at 320. Follow the native 20-gem step in card order.
    return 340 + 20*(sum(len(returns.ORDER[d]) for d in range(4,depth)) +
                     returns.ORDER[depth].index(profile))


def offering(depth,profile):
    return 3100000+index(depth,profile)-175300

def scene_id(card):
    if card in RETURNS: return returns.ROSTER[RETURNS[card]].scene
    if card in CARDS: return bosses.rift(*CARDS[card])[3]
    if 175600<=card<175603: return bosses.rift(4,card-175600)[3]
    return card

# Per-thousand draws allow sub-percent Chaos rates without rounding.
SCALE=1000
RATES={4:(("Legendary",20),),5:(("Mythical",10),),6:(("Mythical",15),("Chaos",2))}
SPECIAL={(5,12):(("Mythical",10),("Chaos",1)), (5,13):(("Mythical",30),)}
SUN_RELIC=8

def rates(depth,profile):
    return SPECIAL.get((depth,profile),RATES[depth])

def percent(chance):
    return f"{chance*100/SCALE:g}%"

def draw(depth,profile,roll):
    if not 0<=roll<SCALE: raise ValueError("Draw outside the Rift table")
    for name,size in rates(depth,profile):
        if roll<size:return name
        roll-=size
    return None

def bonus_tier(depth,roll):
    return draw(depth,0,roll)

def clear(player, card):
    """Called once in the same saved packet transaction as confirmed pickups."""
    if card not in ALL_CARDS and not 175600<=card<175603:
        return []
    wins=player.setdefault('exp_cards',{})
    key=str(card)
    wins[key]=wins.get(key,0)+1
    if card not in ALL_CARDS:
        from . import forgotten_rewards
        first = []
        if wins[key] == 1:
            if card == 175602:
                first.append(25009)
            first.append(KLAUS[card-175600][1])
        return first + forgotten_rewards.roll(card)
    depth,profile=ALL_CARDS[card]
    totals=player.setdefault('exp_depths',{})
    totals[str(depth)]=totals.get(str(depth),0)+1
    roll=randrange(SCALE)
    tier=draw(depth,profile,roll)
    prizes = []
    if tier:
        # Draw the family before the piece, so a five-piece suit does
        # not crowd out the other fighters' single weapons.
        family = choice(returns.PARTIES[depth,profile]) if (depth,profile) in returns.PARTIES else profile
        prizes.append(choice(gear.bonus_gear(depth,family,tier)))
    # The additional relic interval follows both gear bands. Guaranteed
    # relics may accompany a weapon but never pay a duplicate bonus.
    start=sum(size for _,size in RATES[6])
    if card==returns.SUN and (start<=roll<start+SUN_RELIC or wins[key]%gear.SUN_INTERVAL==0):
        prizes.append(choice(gear.prefer_missing(gear.SUN_CHAOS, player.get("inventory", ()))))
    return prizes

# The original Deeper encounter lists both families in one gallery. The
# first Lyrius room has no Shadow spawner. In V her own sword and armour
# use the existing Heroic and Legendary S-rank tracks, as do the Knights.
LYRIUS = 175103
PALE = 179034
PALE_II = frozenset(base + grade for base in (39150,56300,61300,66300,71300,76300)
                    for grade in (5,10))
PALE_V = ((839165,856315,861315,866315,871315,876315),
          (939165,956315,961315,966315,971315,976315))
SUNKEN_V = ((856515,861515,866515,871515,876515),
            (956515,961515,966515,971515,976515))
SUNKEN_PART = 97351
EXTRA_LOOT = {
    returns.KING: PALE_V[0] + PALE_V[1],
    returns.MORGAN: SUNKEN_V[0] + SUNKEN_V[1] + (SUNKEN_PART,),
}


def reward_tables(tables, csvs):
    """The gallery shows the clear stack. The service only rolls floor items."""
    depths = {r["Index"]: r["Difficulty"] for r in tables["Crack"]}
    for catalog in (tables, csvs):
        for row in catalog["Quest"]:
            card = int(row["Index"])
            if card not in depths:
                continue
            server = catalog is csvs
            ids = list(map(int, row["DropItems"].split(","))) if server else row["DropItems"]
            ids = [j for j in ids if j != SHARD]
            ids.extend(EXTRA_LOOT.get(card, ()))
            if server:
                row["DropItems"] = ",".join(map(str, ids))
            else:
                row["DropItems"] = ids + [SHARD]
    for row in tables["Localize_EN"]:
        key = row["Keyword"]
        if key.isdigit() and int(key) in depths:
            amount = SHARDS_PER_WIN[depths[int(key)]]
            for field in ("Contents", "Tooltip"):
                row[field] = ((row[field] or "").rstrip() + f"\r\nVictory · {amount} Rift Shards").lstrip()


def klaus_labels(labels):
    """Match inventory tooltips to the first clears and repeatable bonus."""
    for k, (_, item) in enumerate(KLAUS):
        row = labels[str(item)]
        source = EARLY[k][0]
        gate = ("NG", "NG+2", "NG+4")[k]
        # Android's Harvest detail panel has room for four short lines.
        text = (f"{KLAUS_PERCENT}% for a random Klaus offering\r\n"
                "on World Boss and Rift wins.\r\n"
                f"First win in {source}.\r\n"
                f"Summon after {gate} 7-6.")
        row.update(Contents=text, Tooltip=row["Name"] + "\r\n" + text)


def apply(tables,csvs):
    from . import forgotten, forgotten_rewards
    has_relics = any(row["Index"] == forgotten.FANG for row in tables["Item"])

    def src(table,ident,server=False):
        return next(x for x in (csvs if server else tables)[table]
                    if int(x['Index'])==ident and (table!='Quest' or int(x['QuestLevel'])==1))

    def append(key,row,server=False):
        if server:
            row={k:str(v) for k,v in row.items()}
        (csvs if server else tables)[key].append(row)

    def words(i,title,blurb):
        for dest in tables,csvs:
            dest['Localize_EN'].append(dict(Keyword=str(i),Name=title,Contents=blurb,Tooltip=blurb))

    def summon(i,depth,title,gate,level,token,price,gems):
        info=dict(Index=i,Difficulty=depth,OfferingIndex=token,OfferingAmount=price,
                  QuestIndex=gate,QuestLevel=level,SummonGem=gems)
        for server in (False,True):
            row=deepcopy(src('Crack',175206,server))
            row.update(info)
            if server:row['Name']=title
            append('Crack',row,server)

    def quest(i,title,actor,level,hint,loot,xp,gold,gate,cycle):
        words(i,title,hint)
        assert all(isinstance(k,int) and k>0 for k in loot)
        # CrackSection in the Android client uses the quest for the entire
        # reward gallery. The server uses its own DropItems column for
        # pickups, part breaks and discovery. Never roll a clear reward twice.
        gallery = gear.preview(*ALL_CARDS[i], loot) if i in ALL_CARDS else loot
        if has_relics and 175600 <= i < 175603:
            gallery = [*forgotten.EARLY[i-175600], *loot]
        attack, defense = bosses.counters(src('Monster', actor))
        slots = [actor, 0, 0, 0, 0]
        if i == bosses.THRONE:
            # CrackSection has two slots per category. Give one to each
            # warden in turn order. The profile tooltip lists ailments.
            slots[1] = bosses.VEIL
            other_attack, other_defense = bosses.counters(src('Monster', bosses.VEIL))
            attack = [attack[0], other_attack[0]]
            defense = [defense[0], other_defense[0]]
        for server in (False,True):
            row=deepcopy(src('Quest',175206 if i==returns.MOT else scene_id(i),server))
            if i==returns.MOT:
                row["Scene"]=returns.MOT_ROOM
            row.update(Index=i,EXP=xp,Gold=gold,EventExp=round(xp*1.2),EventGold=round(gold*1.2),
                       PrevIndex=gate,PrevLevel=cycle,RecommendLevel=level,LimitTime=600,
                       **{('Earn_GuildFame' if server else 'EarnGuildFame'):min(90,max(1,level//3))})
            row.update(RecommendAttack=','.join(attack) if server else attack,
                       RecommendDefense=','.join(defense) if server else defense)
            if server:
                row.update(Name=title,Monsters=','.join(map(str,slots)),DropItems=','.join(map(str,loot)))
            else:
                row.update(Boss=actor,Monsters=slots,DropItems=gallery)
            append('Quest',row,server)

    for k,(title,hint,level,gate,hp,power,xp,gold) in enumerate(EARLY):
        i=175600+k
        ident=182000+k
        words(ident,title,hint)
        for server in (False,True):
            row=deepcopy(src('Monster',181000+k,server))
            row.update(Index=ident,Level=level,Localize=str(ident),MaxHP=hp,GroggyResist=hp//2)
            body=row if server else row['Ability']
            body.update(Stability=1200+900*k,Force=230+145*k)
            for field,factor in [('AttackPower',.62 if k<2 else 1),('ElementPower',.38 if k<2 else 0),('AbnormalPower',.29)]:
                body[field]=round(power*factor)
            for j,field in enumerate(('DefensePower','FireResist','WindResist','ElectronicResist','DarknessResist')):
                body[field]=round((205,670,1710)[k]*(.48 if j==k+1 else 1))
            for field in ('StunResist','PoisonResist','WeakResist','ExplosionResist'):
                row[field]=(520,1520,3620)[k]
            append('Monster',row,server)
        summon(i,1,title,gate,1,96200,*PRELUDE_PRICES[i])
        if has_relics:
            hint += "\r\n" + forgotten_rewards.description(k)
        quest(i,title,ident,level,hint,EARLY_LOOT[k],xp,gold,gate,1)

    for k, (card, item) in enumerate(KLAUS):
        summon(card,k+1,'Adjudicator Klaus',20063,1+2*k,item,1,90+k*70)
    returns.apply(tables,csvs)
    for d,k in ((d,k) for d,order in returns.ORDER.items() for k in order):
        order=returns.ORDER[d]
        i=index(d,k)
        spec=returns.ROSTER.get((d,k))
        if spec:
            actor,name,clue,template=returns.actor(d,k),spec.name,spec.clue,spec.scene
        else:
            actor,name,clue,template=bosses.rift(d,k)
        name = returns.TITLES.get(i, name)
        clue = returns.CLUES.get(i, clue)
        title=('IV','V','VI')[d-4]+' · '+name
        token=offering(d,k)
        for server in (False,True):
            shard=deepcopy(src('Item',[97528,97530,97532,97536,97534][k%5],server))
            shard.update(Index=token,Localize=str(token),MaxCount=999)
            if server: shard.update(Name=name+' shard')
            else: shard['Lookup']['Index']=token
            append('Item',shard,server)
        prize=" / ".join(signature(d,p) for p in returns.members(d,k))
        words(token,name+' · Shard',f'{DEPTH[d]}   /   {prize}\r\nOne shard opens this Rift. Earn shards from the new world bosses.')
        # Honor the existing stage-clear gate and summon preview.
        gate,cycle={4:(20063,5),5:(20035,6),6:(20063,6)}[d]
        summon(i,d,title,gate,cycle,token,1,summon_price(d,k))
        loot=[j for p in returns.members(d,k) for j in gear.main_gear(d,p)]+[98952,98953,98962,98963,98972,98973,96200,gear.mats(d)[k%2]]
        if i==returns.KERR:
            loot=gear.main_gear(d,k)+[gear.SEAL]
        assert len(loot)>0 and len(set(loot))==len(loot)
        rate=' or '.join(f"{percent(size)} {clear_label(d,k,t)}" for t,size in rates(d,k))
        if i==returns.SUN:
            rate += f" · Chaos accessory {percent(SUN_RELIC)} or every {gear.SUN_INTERVAL} wins"
        tactic = clue if spec else TACTICS[d][k]
        hint=f'{prize}\r\n{tactic}\r\nBonus · {rate}'
        quest(i,title,actor,spec.rating if spec else bosses.rift_level(d,k),hint,loot,
              10200+(d-4)*1250+order.index(k)*350,26300+(d-4)*4200+order.index(k)*940,gate,cycle)
