"""Edition 47. An item's two elements and two effects share their own saved pools."""
from functools import lru_cache
from pathlib import Path
import json
from .gear import _raw, _round, _fp

P,F,W,L,N=-1,0,1,2,3
S,C,T,B=0,1,2,3  # stun, curse, poison, burst
# Localization key, first element (-1 for physical), second element, effects.
# The older Fume and Rifthound lines remain readable on existing saves.
PROFILE={
    3026160:(F,P,B,C), # Door of the Kiln
    3026200:(L,P,B,S), # The Ninth Thunder
    3026240:(W,P,T,B), # Vow of Ash
    3026320:(W,P,C,B), # Furnace Jaw
    3046160:(N,P,C,S), # Veil of Totality
    3046200:(N,P,T,B), # Skyfall
    3046240:(N,P,C,T), # Midnight Arc
    3046320:(P,P,S,C), # Split Gate
    3046360:(F,P,B,S), # Severed Halo
    3126400:(L,P,S,C), # King's Sword
    3127200:(L,P,S,T), # Surge Gauntlet
    3128000:(F,P,B,T), # Aker
    3128800:(P,P,T,S), # Rifthound
    3129600:(W,P,T,C), # Shadow Fume
    3132000:(N,P,S,B), # Vidar
    3132800:(W,P,T,S), # Overwatch
    3133600:(N,P,C,B), # Western Dusk
    3134400:(N,P,T,C), # Deathly Sword
    3134440:(N,P,T,S), # Deathly Gauntlet
    3134480:(N,P,T,B), # Deathly Lance
    3134520:(N,P,C,T), # Deathly Dual
    3138800:(P,P,S,B), # Morgan
    3048000:(N,F,B,C), # Last Horizon
    3048040:(L,W,T,B), # The Broken Hours
    3048080:(W,N,C,S), # Spindle of Dusk
    3048120:(F,L,S,B), # Dawn and Ruin
    3132400:(N,L,S,B),
    3133200:(W,F,T,S),
    3134000:(N,W,C,B),
    3134800:(N,W,T,C),
    3134840:(N,W,T,S),
    3134880:(N,F,T,B),
    3134920:(N,L,C,T),
    3139200:(F,W,S,B), # Morgan, distinct from Dawn and Ruin
}
from . import relic_gear
PROFILE.update({root:tuple(row[2:6]) for root,row in relic_gear.WEAPONS.items()})
WEAPONS={key+grade:spec for key,spec in PROFILE.items() for grade in range(16,31)}
def profile(index):
    return WEAPONS.get(int(index))

@lru_cache(maxsize=1)
def _former():
    path=Path(__file__).resolve().parents[1]/'DB_Data'/'Gear46.json'
    return {int(i):tuple(v) for i,v in json.loads(path.read_text()).items()} if path.is_file() else {}

def legacy(index):
    return _former().get(int(index))

def generate():
    methods=('Primary','Secondary','FirstStatus','SecondStatus')
    parts=['// Generated from expansion/arsenal.py. Values follow the native enums.',
        'namespace Ire { public static class PowerMap {',
        '    static int Line(int index){',
        '        int key=index-index%40, grade=index-key;',
        '        return grade>=16 && grade<=30 ? key : -1;',
        '    }',
        '    public static bool Active(int index){return FirstStatus(index)>=0;}']
    for k,method in enumerate(methods):
        parts.append('    public static int '+method+'(int index){switch(Line(index)){')
        for v in range(4):
            lines=[key for key,spec in PROFILE.items() if spec[k]==v]
            if lines:parts.append('        '+''.join('case '+str(x)+': ' for x in lines)+'return '+str(v)+';')
        parts.append('        default:return -1;}}')
    return '\n'.join(parts+['}}',''])

def growth(before, at_cap, cap):
    """Android floors float32 after multiplication. Hit the endpoint exactly."""
    assert at_cap>before
    return _fp((at_cap-before+.01)/cap)

def apply(tables,csvs,out):
    rows={int(i['Index']):i for i in csvs['Item']}
    old={}
    for item in tables['Item']:
        rarity=item['Rarity']
        index=item['Index']
        if rarity not in ('Mythical','Chaos'):continue
        cat=item['Category']
        assert cat in (0,1,2)
        chaos=rarity=='Chaos'
        grade=item['Grade']
        count=(5 if chaos else 4,4,4 if chaos else 3)[cat]
        item['MaxSkillCount']=count
        if grade>=26:item['MinSkillCount']=count
        for k in ('MinSkillCount','MaxSkillCount'):rows[index][k]=str(item[k])
        if cat!=0:continue
        a,b,s,t=profile(index)
        assert (b>=0)==chaos and (not chaos or a>=0 and b!=a) and s!=t
        ability=item['Ability']
        raw=_raw(item)
        lookup=item['Lookup']
        old[index]=tuple(lookup['Bonus'+x+'Power'] for x in ('Attack','Element','Abnormal'))
        cap=70 if chaos else 65
        def total(level):
            return sum(int(raw[k])+int(_fp(ability['Tc'+k]*level)) for k in ('AttackPower','ElementPower'))
        base,full=total(0),total(cap)
        def budget(value):
            if chaos:
                # Deathly at +70 sets the standard. Other weapons retain their
                # original per-class scaling, including attack-speed differences.
                return _round(value*4200/19857),_round(value*27900/19857)
            return (0,value) if a>=0 else (value,0)
        bp,be=budget(base)
        mp,me=budget(full)
        hp,he=budget(sum(old[index][:2]))
        raw.update(AttackPower=float(bp), ElementPower=float(be))
        ability.update(ElementType=a, AbnormalType=s,
                       TcAttackPower=growth(bp,mp,cap) if bp else 0.,
                       TcElementPower=growth(be,me,cap) if be else 0.)
        assert total(cap)==mp+me
        lookup.update(BonusAttackPower=hp,BonusElementPower=he)
        if raw['AbnormalPower']==0:
            raw['AbnormalPower']=float(_round(base*.32))
            ability['TcAbnormalPower']=_fp((full-base)*.32/cap)
            lookup['BonusAbnormalPower']=_round(raw['AbnormalPower']*.25)
        allowed=([4] if bp else [])+([7+a] if a>=0 else [])+([7+b] if b>=0 else [])+[16+s,16+t]
        used=set()
        for skill in lookup['SkillPoints']:
            kind=skill['Type']
            if kind<0:continue
            if kind in (4,7,8,9,10,16,17,18,19) and kind not in allowed:
                skill['Type']=next(v for v in allowed if v not in used)
            used.add(skill['Type'])
    assert set(old)==set(WEAPONS) and all(k%40==0 for k in PROFILE)
    assert (Path(__file__).parent/'PowerMap.cs').read_text()==generate()
    (out/'DB_Data').mkdir(exist_ok=True)
    (out/'DB_Data'/'Gear46.json').write_text(json.dumps(old,sort_keys=True))
