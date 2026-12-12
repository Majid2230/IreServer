"""Rift expansion data and authoritative solo win rewards."""
from copy import deepcopy
from random import randrange, choice
from . import bosses, gear

DEPTH = {4:'The Drowned City', 5:'The Last Foundry', 6:'The Vanished Sun'}
ROLES = ('Arms I', 'Arms II', 'Bulwark', 'Ward', 'Helm')
EARLY = (
    ('A Lantern at Sea', 'An empty boat has come ashore. The lantern at its bow is still warm. Step off the line of light.', 9, 20001, 5400, 335, 119, 153),
    ('Three Knocks', 'The bell answers from below the tide. Stand inside the quiet heart of the ring when it sounds.', 22, 20035, 12300, 815, 323, 398),
    ('The Unbarred Gate', 'A ferryman has paid your fare with a dead king’s tooth. Cross the gap before the gates close.', 40, 20063, 25200, 1500, 705, 937),
)
EARLY_LOOT = (
    [30005,35005,40005,45005,55005,60005,65005,70005,75005,98950,98960,98970,97200,96200],
    [30010,35010,40010,45010,55010,98951,98961,98971,97200,96200,97300],
    [32250,37150,42150,47150,56088,61088,66088,71088,76088,98952,98962,98972,96200,97306],
)
def index(depth, profile):
    if depth not in DEPTH or profile not in range(5):
        raise ValueError((depth, profile))
    return 175000+100*(depth-1)+profile

CARDS = {index(d,p):(d,p) for d in DEPTH for p in range(5)}

def offering(depth,profile):
    return 3100000+index(depth,profile)-175300

def scene_id(card):
    if card in CARDS: return bosses.rift(*CARDS[card])[3]
    if 175600<=card<175603: return bosses.rift(4,card-175600)[3]
    return card

def bonus_tier(depth, roll):
    if not 0<=roll<100: raise ValueError('Expected a draw between 0 and 99')
    if depth == 4 and roll<8: return 'Legendary'
    if depth == 5 and roll<4: return 'Mythical'
    if depth == 6 and roll<12: return 'Mythical' if roll<7 else 'Chaos'
    return None

def clear(player, card):
    """Called once in the same saved packet transaction as confirmed pickups."""
    if card not in CARDS and not 175600<=card<175603:
        return []
    wins=player.setdefault('exp_cards',{})
    key=str(card)
    wins[key]=wins.get(key,0)+1
    if card not in CARDS:
        return [[96200,97600],[96200,97601],[25009,97602]][card-175600] if wins[key]==1 else []
    depth,profile=CARDS[card]
    totals=player.setdefault('exp_depths',{})
    totals[str(depth)]=totals.get(str(depth),0)+1
    tier=bonus_tier(depth, randrange(100))
    return [choice(gear.bonus_gear(depth,profile,tier))] if tier else []

def apply(tables,csvs):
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
        for server in (False,True):
            row=deepcopy(src('Quest',scene_id(i),server))
            row.update(Index=i,EXP=xp,Gold=gold,EventExp=round(xp*1.2),EventGold=round(gold*1.2),
                       PrevIndex=gate,PrevLevel=cycle,RecommendLevel=level,LimitTime=600,
                       **{('Earn_GuildFame' if server else 'EarnGuildFame'):min(90,max(1,level//3))})
            if server:
                row.update(Name=title,Monsters=f'{actor},0,0,0,0',DropItems=','.join(map(str,loot)))
            else:
                row.update(Boss=actor,Monsters=[actor,0,0,0,0],DropItems=loot)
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
        summon(i,1,title,gate,1,96200,0 if not k else 1,0 if not k else k*20)
        quest(i,title,ident,level,hint,EARLY_LOOT[k],xp,gold,gate,1)

    for k in range(3):
        summon(175050+k*100,k+1,'Adjudicator Klaus',20063,1+2*k,97600+k,1,90+k*70)
    for i,(d,k) in CARDS.items():
        actor,name,clue,template=bosses.rift(d,k)
        title=('IV','V','VI')[d-4]+' · '+name
        token=offering(d,k)
        for server in (False,True):
            shard=deepcopy(src('Item',[97528,97530,97532,97536,97534][k],server))
            shard.update(Index=token,Localize=str(token),MaxCount=999)
            if server: shard.update(Name=name+' shard')
            else: shard['Lookup']['Index']=token
            append('Item',shard,server)
        words(token,name+' · Shard',f'{DEPTH[d]}   /   {ROLES[k]}\r\nOne shard opens this Rift. Earn shards from the new world bosses.')
        # Honor the existing stage-clear gate and summon preview.
        gate,cycle={4:(20063,5),5:(20035,6),6:(20063,6)}[d]
        summon(i,d,title,gate,cycle,token,1,250+30*(d-4))
        loot=gear.main_gear(d,k)+[98952,98953,98962,98963,98972,98973,96200,gear.mats(d)[k%2]]
        assert len(loot)==[18,18,32,32,16][k]
        rate={4:'8% Legendary',5:'4% Mythical',6:'7% Mythical or 5% Chaos'}[d]
        tactic=clue.rsplit('. ',1)[-1].rsplit('? ',1)[-1]
        if (d,k)==(5,1): tactic='Three strikes. Leave each mark in turn.'
        hint=f'{DEPTH[d]}  /  {ROLES[k]}\r\n{tactic}\r\nBonus · {rate}'
        quest(i,title,actor,bosses.rift_level(d,k),hint,loot,
              10200+(d-4)*1250+k*350,26300+(d-4)*4200+k*940,gate,cycle)
