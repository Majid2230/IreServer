"""Edition 30. Codex tracks and socket stones."""
from copy import deepcopy
from . import return_gear as rg, gear
from .books import STEPS

SHARD = 3150100
BOOK = 739000
HERO_VALUE = 20


def pages():
    # Keep 739000..739014 bound to exactly the original families so a
    # completed claim cannot pay twice or hide a new set on an older save.
    from .returns import ROSTER
    claimed=set()
    for key,arm in {**rg._ORIGINAL,**rg.PROFILES}.items():
        d,k=rg._RETIRED.get(key,key)
        for category in (0,1):
            ids=[]
            for i in arm.lower+arm.top:
                if i not in claimed and int(i not in rg._WEAPONS)==category:
                    ids.append(i)
                    claimed.add(i)
            if ids:
                title={4:"IV ",5:"V ",6:"VI "}[d]+ROSTER[d,k].name.split(',')[0]+(' · Arsenal' if category==0 else ' · Attire')
                if ids==[38982]: title="V Lyrius · Tarnished"
                yield title,category,tuple('Return_'+str(i) for i in ids)
    assert claimed==set(rg._TRACKS.values())
    yield "V Kerr · Breaker Jewels",2,tuple("Breaker_"+str(k) for k in range(3))

def codex(tables,csvs):
    known={(r['Group'],r['Grade']) for r in tables['Item']}
    for n,(title,category,groups) in enumerate(pages()):
        idx=BOOK+n
        name=title+' ({0})'
        gear._localize(tables,csvs,str(idx),name,'')
        for step,(grade,award) in enumerate(((30,60),) if category==2 else STEPS,1):
            assert all((group,grade) in known for group in groups)
            row=dict(Index=idx,Name=name,Category=category,Grade=step,CollectItemGroup=list(groups),
                     CollectItemGrade=grade,InfoGrade=grade,GemAmount=award)
            tables['Collection'].append(row)
            if tables['Collection'] is not csvs['Collection']:
                csvs['Collection'].append(row.copy())

def apply(tables,csvs):
    items={x['Index']:x for x in tables['Item']}
    rows={int(x['Index']):x for x in csvs['Item']}
    labels={x['Keyword']:x for x in tables['Localize_EN']}
    assert not any(SHARD<=k<SHARD+100 for k in items)
    old=[k for k,r in items.items() if rows[k]['Category']=='Shard' and r['Rarity']=='OtherWorldly']
    assert len(old)==39
    for i in sorted(old):
        original=items[i]
        item=deepcopy(original)
        sk=item['Lookup']['SkillPoints'][0]
        key=SHARD+sk['Type']
        assert sk['Value']==17 and key not in items
        items[key]=item
        sk['Value']=HERO_VALUE
        item.update(Index=key,Localize=str(key),Rarity='Hero',SellPrice=5000)
        item['Lookup']['Index']=key
        item['BuyPrice']=7500
        text=labels[original['Localize']]
        name='Heroic '+text['Name']
        tables['Item'].append(item)
        csvs['Item'].append(dict(rows[i],Index=str(key),Name=name,Rarity='Hero',Localize=str(key),
                                 SellPrice='5000',BuyPrice='7500'))
        gear._localize(tables,csvs,str(key),name,text['Contents'])
        tables['Localize_EN'][-1]['Tooltip']=text['Tooltip']
        # One base stone and two more of the same family. Use the same
        # stack-aware conversion as other single-stack materials.
        recipe=3750000+sk['Type']
        assert not original['ComposeIndex']
        original.update(Compose=1,ComposeIndex=recipe)
        rows[i].update(Compose='1',ComposeIndex=str(recipe))
        tables['Recipe'].append(dict(Index=recipe,Price=30000,UnlockPrice=0,MakeNeedLevel=1,
                                     Materials=[dict(Index=i,Value=2)],ResultIndex=key,ResultCount=1,ResultType=0))

    codex(tables,csvs)

# Codex pays the original grade award plus a premium for the weakest
# qualifying family. Rarity strings come from the shared Android item table.
PREMIUM = {"Normal":0,"OtherWorldly":10,"Hero":20,"Legendary":30,"Mythical":40,"Chaos":40}
def price(point):
    units=min(5,51-point)
    assert 1<=units<=5
    step = (point-1)//5
    # Steady progression across four farmable tiers. Partial legacy
    # upgrades to the cap require only one Wound.
    ingredient = 98760 + (step >= 3) + (step >= 6) + (step >= 8)
    qty = 2 if step in (2,5,7,9) and units == 5 else 1
    return 10*point*units, ingredient, qty

CODEX_MAX = 13


def complete(tables,csvs):
    rows={r['Keyword']:r for r in tables['Localize_EN']}
    rows['BONUSPASSIVEUPGRADE']['Contents']='Max. +10'
    rows['COLLECTIONBOOKBUFF']['Contents']='Codex Boost Lv {1} unlocks at {0} points.'
    rows['COLLECTIONBOOKBUFFMAX']['Name']=f'Codex Boost Lv {CODEX_MAX}'
    for n in range(1,9):
        rows['Collect%d_Description'%n]['Contents']=f'{n*50} points to activate.'
    for r in tables['BonusPassiveUpgrade']:
        r['Gem'],ingredient,amount=price(r['SkillPoint'])
        r['Materials']=[dict(Index=ingredient,Amount=amount)]
    skills=tables['PlayerSkill']
    assert not any(r['Type']==308 for r in skills)
    previous=next(r for r in skills if r['Type']==307)
    prev=next(r for r in csvs['PlayerSkill'] if r['Type']=='Collect8')
    for n in range(9,CODEX_MAX+1):
        kind = 299+n
        skill=deepcopy(previous)
        skill.update(Type=kind,Grade=n,MinValue=n*50,MaxValue=n*50+49)
        values=skill['Ability']['SkillValues']
        for i in (0,1,4,7,8,9,10,16,17,18,19):
            values[i]+=(100 if i>=16 else 200)*(n-8)
        skills.append(skill)
        new=dict(prev,Type=f'Collect{n}',Grade=str(n),MinValue=str(n*50),MaxValue=str(n*50+49))
        for i,k in enumerate(list(prev)[6:46]):
            assert int(prev[k])==previous['Ability']['SkillValues'][i],k
            new[k]=str(int(values[i]))
        csvs['PlayerSkill'].append(new)
        title=f'Codex Boost Lv {n}'
        text=rows['Collect8']['Contents']
        for original,i in ((36,0),(26,4),(13,16)):
            text=text.replace(f'{original}%',f'{int(values[i])//100}%')
        for key in (str(kind),f'Collect{n}'):
            assert key not in rows
            tables['Localize_EN'].append(dict(Keyword=key,Name=title,Contents=text,
                         Tooltip=f'[color #FFA500][{title}][/color]\n'+text))
            tables['Localize_EN'].append(dict(Keyword=key+'_Description',Name='',
                                               Contents=f'{n*50} points to activate.',Tooltip=''))
