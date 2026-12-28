"""Bake congruent Lost Corridor, production and plunder rows for both clients."""
from copy import deepcopy

# Current maximum grade, symbol at that grade, payouts, cycle lengths in minutes.
FACILITIES = {
    185010: (20,19919,(400000,500000,600000,750000,875000,1000000),(240,270,300,320,340,360)),
    185020: (19,19948,(375,400,425,450,475,500),(430,440,450,460,470,480)),
    185030: (17,19976,(50,60,70,80,90,100),(700,680,660,640,620,600)),
}
# Continue the last paid step of each building. Prices live on the source grade.
COST = (125,150,180,215,255,300)
# Percentage of Grade 20. Life, attack, defence, stagger/status thresholds.
NORMAL = ((115,108,105,100),(125,114,108,100),(140,120,112,100))
BOSS = ((120,110,105,100),(135,117,108,105),(150,125,112,110))
BASES = (13000,13050,13100,13150,16500,16600,16700,19551,220000,220050)


def _scaled(value, percent):
    return (int(value)*percent+50)//100


def _write(pair, **values):
    row, record = pair
    for key, value in values.items():
        target = row if key in row else row['Ability']
        target[key] = type(target[key])(value)
        record[key] = str(value)


def _tables(tables, csvs, group, secondary=None):
    def key(row):
        idx=int(row['Index'])
        return (idx,int(row[secondary])) if secondary else idx
    data = {key(r):r for r in tables[group]}
    records = {key(r):r for r in csvs[group]}
    if data.keys()!=records.keys():
        raise ValueError('Inconsistent '+group)
    return {k:(row,records[k]) for k,row in data.items()}


def _append(tables,csvs,group,pair):
    tables[group].append(pair[0])
    csvs[group].append(pair[1])


def _facilities(tables,csvs,actors):
    rows = _tables(tables,csvs,'Expedition','Grade')
    for idx,(last,statue,amounts,minutes) in FACILITIES.items():
        previous=rows[idx,last]
        prices=rows[idx,last-1][0]
        for step,(amount,cycle) in enumerate(zip(amounts,minutes,strict=True),1):
            level=120+5*step
            new=deepcopy(previous)
            if previous[0]['RewardAmount']*cycle*60 >= amount*previous[0]['PlayTime']:
                raise ValueError('Production would slow down')
            _write(previous, **{k:_scaled(prices[k],COST[step-1]) for k in ('UpgradeGold','UpgradeGem')})
            _write(new, Grade=last+step,RequireLevel=level,PlayTime=cycle*60,RewardAmount=amount)
            new[1]['Name']=new[1]['Name'].rsplit('.',1)[0]+'.'+str(last+step)
            _append(tables,csvs,'Expedition',new)
            previous=new
            symbol=deepcopy(actors[statue])
            _write(symbol,Index=statue+step,Level=level,MaxHP=actors[statue][0]['MaxHP']+7200*step)
            _append(tables,csvs,'Monster',symbol)


def _actors(tables,csvs,actors,band):
    # Use explicit new monster IDs. Never alter a shared actor or replace its actions.
    result={}
    for seat,base in enumerate(BASES):
        pair=deepcopy(actors[base+19])
        actor=pair[0]
        special=not actor['Resource'].startswith('Normal/')
        hp,attack,defense,status=(BOSS if special else NORMAL)[band]
        updates = dict(Index=221000+10*band+seat,Level=126+10*band+int(special),
                       MaxHP=_scaled(actor['MaxHP'],hp))
        for k in ('AttackPower','ElementPower'):
            updates[k]=_scaled(actor['Ability'][k],attack)
        for k in ('DefensePower','FireResist','WindResist','ElectronicResist','DarknessResist'):
            updates[k]=_scaled(actor['Ability'][k],defense)
        for k in ('StunResist','WeakResist','PoisonResist','ExplosionResist','GroggyResist','Stability'):
            updates[k]=_scaled((actor if k in actor else actor['Ability'])[k],status)
        # Native poise recovery is proportional to HP.
        updates['DecStability']=round(actor['Ability']['DecStability']*100/hp)
        _write(pair,**updates)
        _append(tables,csvs,'Monster',pair)
        result[base]=actor['Index']
    result.update({10000:result[13000],10600:result[13050],0:0})
    return result


def _rewards(previous,items,band):
    # One starter per eligible family/rank. Supply order defines break rewards.
    old=[int(i) for i in previous['DropItems'].split(',') if int(i)]
    families=[i for i in old if items[i]['Category'] in ('Armor','Weapon') and int(items[i]['Grade'])==16]
    materials=[i for i in old if items[i]['Category']=='Expendable']
    if len(families) not in (10,15) or len(materials) not in (4,5):
        raise ValueError('Unexpected expedition item families')
    equipment=[]
    for grade in ((21,16,11),(26,21,16,11),(26,21,16))[band]:
        for a in families:
            idx=a+grade-16
            if int(items[idx]['Grade'])!=grade or items[idx]['Rarity']!='Normal' or any(
                    items[idx][k]!=items[a][k] for k in ('Localize','Type','Category')):
                raise ValueError(('Wrong equipment variant',idx))
            equipment.append(idx)
    shards=[start+step for start in (97000,97100) for step in ((12,17,22),(12,17,22),(17,22,27))[band]]
    pool=equipment+materials+[97203]+shards
    assert len(set(pool))==len(pool) and set(pool)<=items.keys()
    return pool


def bake(tables,csvs):
    actors=_tables(tables,csvs,'Monster')
    quests=_tables(tables,csvs,'Quest','QuestLevel')
    items={int(r['Index']):r for r in csvs['Item']}
    _facilities(tables,csvs,actors)
    # DungeonGuide displays a direct ID lookup, while battle uses actor.Localize.
    labels={k:{r['Keyword']:r for r in dest['Localize_EN']} for k,dest in enumerate((tables,csvs))}
    for b in range(3):
        ids=_actors(tables,csvs,actors,b)
        for base in BASES:
            for k,dest in enumerate((tables,csvs)):
                label=str(actors[base+19][k]['Localize'])
                key=str(ids[base])
                if key in labels[k] or not labels[k][label]['Name']:
                    raise ValueError(('Invalid expedition label',key,label))
                dest['Localize_EN'].append(dict(labels[k][label],Keyword=key))
        for group in (215000,215010,215020):
            for room in (1,2,3):
                pair=deepcopy(quests[group+room,20])
                q,r=pair
                _write(pair,QuestLevel=21+b,RecommendLevel=121+10*b)
                q['Monsters']=[ids[x] for x in q['Monsters']]
                q['Boss']=ids[q['Boss']]
                r['Monsters']=','.join(map(str,q['Monsters']))
                q['DropItems']=_rewards(r,items,b)
                r['DropItems']=','.join(map(str,q['DropItems']))
                _append(tables,csvs,'Quest',pair)
