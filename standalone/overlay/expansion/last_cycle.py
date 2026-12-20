"""Edition 67's NG+5. Keep the old 182xxx actors for Challenges and paid resumes."""
from . import bosses, world, world_rules

# Ordered by the actual KeyMother triggers, including repeated seal defenders.
SOLDIER, SWORD, CHAPLAIN, AKER = 15320, 16515, 16715, 19304
HOUND, KLAUS, NIR, PROWLER, DUST = 179006, 179122, 15464, 19054, 179046
FAINT, PETRAM, PIKE, MORGAN = 179026, 15907, 16615, 19566
SHADOW, PALE, DOLL, BRIDE, WATCH = 179016, 179037, 16404, 19354, 179076
GATE, MUNIN, DAINN = 179056, 19404, 19109
ADVOCATE, RECTOR, VIDAR = 179086, 220069, 179066
KING, SHADE, RIDER, MOT, BELL = 179036, 179096, 179902, 179905, 179136
# In the last act, Lyrius and the mounted king have a second, linked spawner.
CHAPTERS = (
    ((10332, 13166, 13116), (
        (SOLDIER,), (SWORD,), (CHAPLAIN,), (AKER,), (SWORD, SHADOW))),
    ((10232, 10432, 10583, 11227), (
        (HOUND,), (PROWLER,), (KLAUS,), (PROWLER, HOUND), (KLAUS, NIR),
        (NIR,), (HOUND, PROWLER), (KLAUS,), (DUST,))),
    ((10630, 10730, 10927, 13116), (
        (PETRAM,), (PIKE, PETRAM, FAINT), (FAINT, PIKE), (PIKE,),
        (PETRAM, FAINT), (PETRAM,), (FAINT,), (PIKE,), (PETRAM, PIKE, FAINT),
        (PIKE, PETRAM), (MORGAN,))),
    ((10532, 11029, 11304, 11404), (
        (DOLL,), (SHADOW,), (BRIDE, DOLL, PALE), (PALE,), (DOLL, SHADOW, BRIDE),
        (PALE, DOLL), (BRIDE, SHADOW), (SHADOW, PALE, DOLL), (SHADOW, DOLL),
        (BRIDE,), (PALE,), (SHADOW,), (DOLL,), (WATCH,))),
    ((10133, 11083, 10828, 10927), (
        (GATE,), (BRIDE,), (GATE, MUNIN), (AKER,), (MUNIN, BRIDE),
        (BRIDE, MUNIN), (MUNIN, GATE, AKER), (AKER, GATE), (GATE, BRIDE),
        (BRIDE, MUNIN), (AKER, DAINN))),
    ((11128, 11227, 11304, 13116), (
        (HOUND,), (ADVOCATE, HOUND, RECTOR), (MUNIN, HOUND), (RECTOR,),
        (ADVOCATE, MUNIN), (HOUND, RECTOR, ADVOCATE), (WATCH, VIDAR))),
    ((13166, 11404, 11083, 11304), (
        (KING, PALE), (SHADE, SHADE), (RIDER, MOT), (BELL,), (ADVOCATE, ADVOCATE))),
)
NAMES = {SOLDIER:"Greater Undead Soldier", SWORD:"Sunken Knight", CHAPLAIN:"Chaplain",
         AKER:"Aker", HOUND:"Rifthound", KLAUS:"Adjudicator Klaus", NIR:"Nir", PROWLER:"Prowler",
         DUST:"Dust", FAINT:"The Faint", PETRAM:"Petram", PIKE:"Sunken Knight", MORGAN:"Morgan",
         SHADOW:"Shadow Soldier", PALE:"Pale Shadow", DOLL:"Witchdoll", BRIDE:"Bloodwed",
         WATCH:"Destroyer's Overwatch", GATE:"The Gatekeeper", MUNIN:"Munin", DAINN:"Dainn",
         ADVOCATE:"Advocate's Shadow", RECTOR:"Rector", VIDAR:"Vidar", KING:"Lyrius the Spared",
         SHADE:"Munin's Shadow", RIDER:"Mot, the Pale Rider", MOT:"Mot, King of the Dead", BELL:"Rector's Shadow"}


def wind_actions(tables, csvs):
    # Rifthound's native actions have zero ElementRate. Give this variant
    # its own keyed effects. Never mutate the regular or Rift actor's hits.
    effects = {a['Name']: a for a in tables['MonsterAffect']}
    cloned = {}
    for a in tuple(tables['MonsterAction']):
        if a['Key'] != 'Rifthound':
            continue
        hit = dict(a, Key='StormHound')
        src = effects.get(a['AffectName'])
        if a['Target'] == 2 and src and src['Type'] == 0 and src['AttackRate'] > 0:
            key = hit['AffectName'] = 'Storm_' + src['Name']
            if key not in cloned:
                e = cloned[key] = dict(src, Name=key, ElementRate=src['AttackRate'])
                tables['MonsterAffect'].append(e)
                csvs['MonsterAffect'].append({k:str(v) for k,v in e.items()})
        tables['MonsterAction'].append(hit)
        csvs['MonsterAction'].append({k:str(v) for k,v in hit.items()})
    assert len(cloned) >= 10


def apply(tables, csvs):
    cat = world.Catalog(tables, csvs)
    wind_actions(tables, csvs)
    labels = {r['Keyword']:r for r in tables['Localize_EN']}
    n = 0
    for chapter,(guards,stages) in enumerate(CHAPTERS,1):
        for pos,leaders in enumerate(stages):
            n += 1
            qi = 20000+n
            row,raw=cat.q[qi,6],cat.qcsv[qi,6]
            assert int(row['Act']) == chapter and len(leaders)<=3
            patrol = (guards[pos%len(guards)], guards[(pos+1+(pos//len(guards))%(len(guards)-1))%len(guards)])
            if qi==20050: patrol=(10827,10926)
            slots=[]
            for seat,model in enumerate((*patrol,*leaders)):
                if seat<2 and qi in world.DUELS:
                    slots.append(0)
                    continue
                slot=184000+n*10+seat
                slots.append(slot)
                source=cat.mob[model]
                prev=cat.mob[row['Monsters'][seat] or row['Boss']]
                hp,power=prev['MaxHP'],round(prev['Ability']['AttackPower']+prev['Ability']['ElementPower'])
                label=None
                if seat<2:
                    # Do not inherit an archer penalty when the replacement is melee.
                    pressure=.72 if qi in world_rules.SEALS else 1.
                    hp,power=round((7100+67*n)*pressure),round((6500+55*n)*pressure)
                    if model==13116:hp,power=round(hp*.75),round(power*.56)
                else:
                    hp=round(hp*(1.08 if model>=19000 else 1.03))
                    if n in (58,60):
                        hp = (205000,98000)[seat-2] if n==58 else (127000,224000)[seat-2]
                        power = (15100,11900)[seat-2] if n==58 else (16800,18700)[seat-2]
                    if n==62: hp,power=161000,15800
                    if model==MORGAN:power=round(power*.91)
                    if model==HOUND and chapter==6:label=('Wind Rifthound','Watch the forepaws. Its second leap can come early.')
                    if n==62:
                        label=(('Western Shadow','Night follows the first blade.'),
                               ('Western Shadow of Thunder','Lightning builds Burst.'))[seat-2]
                    if model==RIDER:label=('Mot, the Pale Rider','Break the rider to face the king.')
                cat.actor(model,slot,row['RecommendLevel'],hp,power,label=label)
                actor,record=cat.mob[slot],cat.raw[slot]
                def stat(key,value):
                    target=actor if key in actor else actor['Ability']
                    target[key]=type(target[key])(value)
                    record[key]=str(value)
                def channel(element,share):
                    actor['ElementType']=bosses._ELEMENTS[element]
                    record['ElementType']=element
                    stat('ElementPower',round(power*share))
                    stat('AttackPower',power-round(power*share))
                # Allies must not fight each other. Only Clash of Fates intentionally
                # has an opposing faction and the half-health rescue trigger.
                if qi!=20050:
                    actor['Tribe']=cat.mob[10332]['Tribe']
                    record['Tribe']='Nightmare'
                if model==HOUND and chapter==6:
                    actor['Name']=record['Name']='StormHound'
                    channel('Wind',.58)
                if model==ADVOCATE:
                    channel(('Darkness' if seat==2 else 'Electronic') if n==62 else 'Fire',.72)
                    if n==62 and seat==3:
                        actor['AbnormalType']=bosses._AILMENTS['Explosion']
                        record['AbnormalType']='Explosion'
                        stat('AbnormalPower',6800)
                if model==PALE:channel('Darkness',.34)
                if model==DUST:stat('AttackPower',power)
                if seat>=2:
                    # Scale defensive stats to the chapter, not raid endgame levels.
                    for field in bosses._RESIST.values():
                        stat(field,min(actor['Ability'][field],(22100 if field=='DefensePower' else 31000)+105*n))
                    if actor['GroggyResist']>0:
                        stat('GroggyResist',round(hp*.54))
                    stat('Stability',min(actor['Ability']['Stability'],26000+n*275))
                    stat('AbnormalPower',min(actor['Ability']['AbnormalPower'],5100+45*n))
            slots += [0]*(5-len(slots))
            row['Monsters']=slots
            row['Boss']=slots[1+len(leaders)]
            raw['Monsters']=world._string(slots)
            attack,defense=bosses.counters(cat.mob[row['Boss']])
            for k,values in [('RecommendAttack',attack[:1]),('RecommendDefense',defense)]:
                row[k]=values
                raw[k]=world._string(values)
            title='Defeat '+' and '.join(NAMES[m] for m in leaders)
            if qi in world_rules.SEALS: title='Destroy the three Hohlraums'
            elif n==50:title="Halve Aker's HP, then defeat Dainn. Keep Aker alive."
            elif n==62:title="Defeat both Western Shadows"
            elif chapter==6:title=title.replace("Rifthound","Wind Rifthound")
            key=f'{qi}_6'
            if key not in labels:cat.label(key,title,title)
            else:
                for db in (tables,csvs):
                    for item in db['Localize_EN']:
                        if item['Keyword']==key:item.update(Name=title,Contents=title,Tooltip=title)
    assert n==62
    for d in (tables,csvs):
        for q in d['Quest']:
            if 177000<=int(q['Index'])<=177009:
                q['Gold']=150000 if d is tables else '150000'
    for key in ('BLOODMEMORY','BLOODMEMORYCLEARREWARD','BLOODMEMORYREWARD','187290','187318','DESPAIRRESET','Tip_023','Tip_064'):
        item=labels[key]
        for field in ('Name','Contents','Tooltip'):
            item[field]=item[field].replace('2 weeks','7 days').replace('every week','every 3 days').replace('weekly score','season score').replace('first attempt','first victory')
    labels['BLOODMEMORY']['Contents']+='\nA new fight opens every 8 hours. Win once for 150,000 Gold. First place receives 20 Lesser Ambers by mail.'
    labels['Tip_023']['Contents']='Penitence rotates every 8 hours. Only the first victory pays Gold.'
