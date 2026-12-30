"""Bounties and expansion World Bosses. Keep all original encounter IDs and saves."""
from secrets import randbelow

CHANNELS = ('DefensePower','FireResist','WindResist','ElectronicResist','DarknessResist')
STATUS = ('StunResist','WeakResist','PoisonResist','ExplosionResist')
BOUNTY = 176080
WORLD = (176050,176060,176070)
TARGET = (22,32,45,58,72,82,90,97,104,110,116,150)
# Enemy level, HP, combined attack, weakest defence, highest defence,
# white meter, status threshold, base XP and gold. Each template keeps its
# original attack split and the vulnerabilities shown in its field guide.
HUNTS = (
    (22,   28000,  6000,   180,   550,  6800,   1150,   600,  1000),
    (32,   55000,  7400,   460,  1100,  8600,   2100,  1000,  1700),
    (48,  105000,  9000,  1100,  2450, 11300,   4000,  1600,  2800),
    (66,  185000, 11800,  2300,  5200, 15800,   7200,  2400,  4500),
    (85,  325000, 15200,  4200,  9500, 22000,  13200,  3600,  7000),
    (107, 540000, 23900,  7200, 14700, 30000,  24000,  5200, 10500),
    (130, 830000, 23500, 10700, 24000, 40000,  43000,  7400, 15000),
    (152,1210000, 30500, 14500, 34600, 51000,  73500, 10200, 21000),
    (173,1800000, 40100, 18200, 44900, 62000, 115000, 14000, 28500),
    (187,2570000, 46200, 21000, 53100, 70500, 170000, 18500, 38000),
    (201,3720000, 61900, 23500, 62000, 79300, 239000, 24500, 51000),
    (216,6250000, 90000, 27000, 71000,104000, 630000, 75000,125000),
)

def bounty_supply(grade):
    if not 1 <= grade <= len(HUNTS):
        raise ValueError('Unknown bounty grade')
    band, step = divmod(grade-1,3)
    return 97200 + band, 5 if grade==12 else (2,3,2,1)[band] + step


# Draw the contents of one fixed-rank skill shard pool, never the box itself.
# The ordinary Unknown S+ box mixes Normal and Otherworldly and would inflate
# the last tier. Use the Guild's Normal-only S+ pool instead.
SHARD_WEIGHTS = {
    **dict.fromkeys(range(5, 9), (80, 20, 0, 0, 0)),
    **dict.fromkeys((9, 10),    (40, 50, 10, 0, 0)),
    11: (0, 70, 25, 5, 0),
    12: (0, 40, 45, 13, 2),
}


def bounty_shard(grade):
    from WorldUtilities.item_handler import roll_box_drop
    from .bridge_rewards import OW_SHARD
    pools = (163310, 163315, 163320, 163326, OW_SHARD)
    roll = randbelow(100)
    for weight, pool in zip(SHARD_WEIGHTS[grade], pools):
        if roll < weight:
            items, _ = roll_box_drop(pool)
            (shard,) = items
            return shard
        roll -= weight
    raise ValueError("Incomplete bounty shard weights")


# Stackable materials only. Relic use still requires a win in the right Rift.
HUNTER_LOOT = ((96200,30),(97755,10),(97756,5))
HUNTER_GEMS = 1000
HUNTER_MEMORY = 50


def victory(player, state, grade, replay):
    """Pay for the grade fought, even if this win has already promoted the player.

    Called inside the accepted battle transaction. A previous clear in an
    older edition does not consume the trophy. Echo and promotions never set it.
    """
    prizes = [bounty_supply(grade)]
    if grade >= 5:
        prizes.append(bounty_shard(grade))
    if grade != 12:
        return prizes
    prizes.extend(HUNTER_LOOT)
    if not replay and not state.get('hunter_trophy'):
        from . import festival
        festival._mail(player,0,HUNTER_GEMS,"The First Hunter")
        festival._mail(player,97756,HUNTER_MEMORY,"The First Hunter")
        state['hunter_trophy'] = True
    return prizes

def changes(idx, grade, row):
    g = grade - 1
    if idx == 182900+grade and 1 <= grade <= 12:
        level,hp,total,low,high,meter,threshold,_,_ = HUNTS[g]
        attack = round(total * int(row['AttackPower']) /
                       (int(row['AttackPower'])+int(row['ElementPower'])))
        second = 0 if grade!=12 else 4
        soft = round(low + .32*(high-low))
        tough = round(threshold*(5 if grade <= 5 else 3.6 if grade <= 8 else 2.65))
        out = dict(Level=level, AttackPower=attack, ElementPower=total-attack,
                   AbnormalPower=(1440,2080,2900,3750,4560,5700,7700,9400,11400,13900,16300,19700)[g],
                   CriticalRate=550+g*85, Force=round(int(row['Force'])*level/int(row['Level'])),
                   GroggyResist=round(hp*.6), DecStability=min(200,round(meter*780/hp)))
    elif idx in (181100+grade,181120+grade,181140+grade) and 1 <= grade <= 15:
        family = (idx-181100-grade)//20
        hp = round((1120000,1150000,1180000)[family]*1.082**g)
        low,soft,high = 15500+580*g, 20700+550*g, 40500+1430*g
        second = (0,1,4)[family]
        meter = 57700+1820*g
        threshold = round(72000*1.094**g)
        tough = round(2.78*threshold)
        # Elemental strikes have less raw force than the Salt Collector's ram.
        scale = (114+1.8*g if family == 0 else 132+4.5*g)/100
        out = dict(AttackPower=round(int(row['AttackPower'])*scale),
                   ElementPower=round(int(row['ElementPower'])*scale),
                   GroggyResist=round(hp*.64),DecStability=round(meter*780/hp))
    else:
        raise ValueError(('Unexpected encounter',idx,grade))
    out.update(MaxHP=hp,Stability=meter)
    weakest = min(int(row[key]) for key in CHANNELS)
    for n,key in enumerate(CHANNELS):
        out[key] = low if int(row[key])==weakest else soft if n==second else high
    minimum = min(int(row[key]) for key in STATUS)
    for key in STATUS:
        amount = threshold if int(row[key])==minimum else tough
        out[key] = round(amount*1.35) if key=='WeakResist' and threshold>=40000 else amount
    # The last hunter has a second opening for Night-heavy Chaos weapons.
    # Burst remains the preferred status without deciding the fight by itself.
    if idx == 182912:
        out.update(DarknessResist=32000,StunResist=910000,WeakResist=1170000,PoisonResist=975000,
                   AbnormalPower=21500,CriticalRate=1650)
    if hp >= 800000:
        out.update(PoisonAffect='Poison1',ExplosionAffect='Explosion2')
    return out

def apply(tables,csvs):
    def by(data,kind,grade):
        return {(int(r['Index']),int(r[grade])):r for r in data[kind]}
    monsters = {m['Index']:m for m in tables['Monster']}
    rows = {int(m['Index']):m for m in csvs['Monster']}
    effects = {r['Name'] for r in tables['MonsterAffect']}
    quests = by(tables,'Quest','QuestLevel')
    qcsv = by(csvs,'Quest','QuestLevel')
    bosses = by(csvs,'WorldBoss','BossGrade')
    for card in WORLD+(BOUNTY,):
        for g in range(1,13 if card==BOUNTY else 16):
            key = card,g
            quest = quests[key]
            idx = quest['Boss']
            expected = 182900+g if card==BOUNTY else 181100+20*WORLD.index(card)+g
            if idx!=expected or quest['Monsters'][0]!=idx:
                raise ValueError(('Wrong World Boss',key,idx))
            actor,row = monsters[idx],rows[idx]
            for k,v in changes(idx,g,row).items():
                dest = actor if k in actor else actor['Ability']
                if str(dest[k])!=row[k] and float(dest[k])!=float(row[k]):
                    raise ValueError((idx,k,dest[k],row[k]))
                if k.endswith('Affect') and v not in effects:
                    raise ValueError(('Unknown effect',v))
                dest[k] = type(dest[k])(v)
                row[k] = str(v)
            if card==BOUNTY:
                xp,gold = HUNTS[g-1][-2:]
                bosses[key]['BossLevel'] = row['Level']
                rewards = dict(RecommendLevel=int(row['Level']),EXP=xp,Gold=gold,
                               EventExp=round(1.2*xp),EventGold=round(1.2*gold),
                               LimitTime=720 if g==12 else max(quest["LimitTime"],min(600,300+30*g)))
                for k,v in rewards.items():
                    quest[k] = v
                    qcsv[key][k] = str(v)
