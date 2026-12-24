"""Rift IV–VI. Thresholds refer to actual spawned life, never catalogue life."""
from . import rift_pressure

# Per-second white recovery after the native two-second grace period.
RECOVERY={183510:.075,183511:.065,183512:.090,
          183513:.085,183527:.070,183531:.095,
          183545:.090,183546:.075,183547:.105}
YELLOW={4:55,5:58,6:60}

def changes(card,idx,depth,row):
    if idx==181003:
        return {'DefensePower':round(int(row['DefensePower'])*1.06)}
    if idx not in RECOVERY:
        return {}
    hp=int(row['MaxHP'])
    spawned=(hp*120+50)//100
    return {'GroggyResist':(spawned*YELLOW[depth]+50)//100,
            'DecStability':max(1,round(int(row['Stability'])*RECOVERY[idx]*10000/hp))}

def apply(tt,cc):
    objects={m['Index']:m for m in tt['Monster']}
    rows={int(m['Index']):m for m in cc['Monster']}
    schedule=list(rift_pressure.schedule())
    assert len({i for _,i,_ in schedule})==36 and len({q for q,_,_ in schedule})==28
    touched=set()
    for card,idx,depth in schedule:
        row=rows[idx]
        for key,value in changes(card,idx,depth,row).items():
            dest=objects[idx] if key in objects[idx] else objects[idx]['Ability']
            assert dest[key]==int(row[key])
            dest[key]=type(dest[key])(value)
            row[key]=str(value)
            touched.add(idx)
    assert touched==set(RECOVERY)|{181003}
