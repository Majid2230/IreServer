"""Edition 30. Codex tracks, socket stones and a private training item."""
from copy import deepcopy
from . import return_gear as rg, gear
from .books import STEPS

TACHI = 3150000
SHARD = 3150100
BOOK = 739000
HERO_VALUE = 20
SOCKETS = (4,6,7,8,9,10,16,18)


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
    assert not any(TACHI<=k<TACHI+1000 for k in items)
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

    # No source, recipe, book or loot entry. Issued only by the one-time
    # save migration, never by a login hook. The 999 polish roll is on top of each unmodified 9,999.
    blade=deepcopy(items[3046270])
    blade.update(Index=TACHI,Localize=str(TACHI),Group='TrialOnly',SubGroup='Chaos',Rarity='Chaos',
                 TranscendenceIndex=7,UpgradeIndex=0,Compose=0,ComposeIndex=0,BonusReset=0,
                 MinShardSlot=8,MaxShardSlot=8,LimitShardSlot=8,MinSkillCount=4,MaxSkillCount=4,
                 ReforgingSkillPrice=0,DropQuestIndex=[],SellPrice=1,Disassemble=0)
    base=blade['Ability']
    base.update(ElementType=3,AbnormalType=2)
    # Same S+ curve as the stock Night Tachi. Midnight Arc, our visual
    # donor, lacks physical and status channels, so do not copy its rates.
    # Save the per-level coefficient as a float. Unity floors only the
    # product with the actual plus level, separately for each channel.
    base['Ability'].update(AttackPower=9999.,ElementPower=9999.,AbnormalPower=9999.,CriticalRate=10000)
    ref=items[951229]['Ability']
    for stat,rate in (('AttackPower',7/300),('ElementPower',7/300),('AbnormalPower',7/300),('CriticalRate',7/600)):
        assert abs(ref['Tc'+stat]/ref['Ability'][stat]-rate)<1e-6
        base['Tc'+stat]=gear._fp(base['Ability'][stat]*rate)
    assert int(gear._fp(base['TcAttackPower']*70))==16331
    blade['Lookup'].update(BonusAttackPower=999,BonusElementPower=999,BonusAbnormalPower=999)
    gear._skill(blade,[(8,51),(9,51),(10,51)])
    gear._emit(tables,csvs,rows[3046270],blade,'Eclipse · Test Katana',
               'Temporary solo test item. 9,999 base per channel. Each plus level adds power before skill and shard bonuses. '
               'Builds Stun, Curse, Poison and Burst on eligible hits. Stats include equipped gear.',set())
    codex(tables,csvs)

# Codex pays the original grade award plus a premium for the weakest
# qualifying family. Rarity strings come from the shared Android item table.
PREMIUM = {"Normal":0,"OtherWorldly":10,"Hero":20,"Legendary":30,"Mythical":40,"Chaos":40}
def price(point):
    units=min(5,51-point)
    assert 1<=units<=5
    return 10*point*units, (3*point*units+4)//5

def complete(tables,csvs):
    rows={r['Keyword']:r for r in tables['Localize_EN']}
    rows['BONUSPASSIVEUPGRADE']['Contents']='Max. +10'
    rows[str(TACHI)]['Contents']='9,999 base per channel.\nPlus levels and honing apply before\nskills and shards.'
    rows['COLLECTIONBOOKBUFF']['Contents']='Codex Boost Lv {1} unlocks at {0} points.'
    rows['COLLECTIONBOOKBUFFMAX']['Name']='Codex Boost Lv 9'
    for n in range(1,9):
        rows['Collect%d_Description'%n]['Contents']=f'{n*50} points to activate.'
    for r in tables['BonusPassiveUpgrade']:
        r['Gem'],r['Materials'][0]['Amount']=price(r['SkillPoint'])
    skills=tables['PlayerSkill']
    assert not any(r['Type']==308 for r in skills)
    previous=next(r for r in skills if r['Type']==307)
    ninth=deepcopy(previous)
    ninth.update(Type=308,Grade=9,MinValue=450,MaxValue=499)
    values=ninth['Ability']['SkillValues']
    for i in (0,1,4,7,8,9,10,16,17,18,19):
        values[i]+=100 if i>=16 else 200
    skills.append(ninth)
    prev=next(r for r in csvs['PlayerSkill'] if r['Type']=='Collect8')
    new=dict(prev,Type='Collect9',Grade='9',MinValue='450',MaxValue='499')
    for i,k in enumerate(list(prev)[6:46]):
        assert int(prev[k])==previous['Ability']['SkillValues'][i],k
        new[k]=str(int(values[i]))
    csvs['PlayerSkill'].append(new)
    for key in ('308','Collect9'):
        text=rows['Collect8']['Contents'].replace('36%','38%').replace('26%','28%').replace('13%','14%')
        assert key not in rows
        tables['Localize_EN'].append(dict(Keyword=key,Name='Codex Boost Lv 9',Contents=text,
                     Tooltip='[color #FFA500][Codex Boost Lv 9][/color]\n'+text))
        tables['Localize_EN'].append(dict(Keyword=key+'_Description',Name='',Contents='450 points to activate.',Tooltip=''))
