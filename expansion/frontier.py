"""Real-time Crossroads. The client only submits movement and button history.
Replay from a frozen equipment snapshot on receipt. Only a verified victory
can open the next room, pay a reward or earn a mark. No per-frame networking.
"""
import csv
import os
from functools import lru_cache
from pathlib import Path
from . import duel

CODES='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
CLASSES=('Blade','Gauntlet','Lance','Dual','Hammer','Tachi','OneHand')
NAMES=duel.NAMES+('The Last Oath','Drowned Causeway','Choir Furnace','Inverted Cloister')
VENUES=('Black Court','Iron Stairs','Winter Road','The Vault','Anvil Gate','Still Pool','The Ward','Last Oath')
DX=(0,1,1,0,-1,-1,-1,0,1)
DY=(0,0,1,1,1,0,-1,-1,-1)
REACH=(175,133,245,154,181,205,159)
CD=(6,4,8,5,10,7,7)
POWER=(14,10,17,12,25,16,14)
DURATION=1500

@lru_cache(maxsize=1)
def equipment():
    root=Path(os.getenv("IRE_DB_DATA_DIR",Path(__file__).resolve().parents[1]/'DB_Data'))
    with (root/'SystemData_Item.csv').open(encoding='utf-8-sig') as file:
        return {int(i['Index']):(i['Type'],int(i['Grade']),i['Rarity']) for i in csv.DictReader(file)
                if i['Category'] in ('Weapon','Armor','Accessory')}


def loadout(p):
    cls=boost=armor=0
    rows=equipment()
    for slot in p.get('inventory',[]):
        if slot.get('item_state')!=1:continue
        spec=rows.get(slot.get('item_index'))
        if not spec:continue
        kind,grade,rarity=spec
        if kind in CLASSES:
            cls=CLASSES.index(kind)
            boost=min(5,grade//6)+dict(Legendary=1,Mythical=2,Chaos=3).get(rarity,0)
        else:armor+=min(5,grade//6)
    return cls,boost,100+min(30,armor)+(12 if cls==6 else 0)


def near(x,y,u,v,r):
    return (x-u)**2+(y-v)**2<=r*r


def chase(x,y,rate):
    return max(-rate,min(rate,y-x))


class Round:
    """Ten deterministic ticks per second. Keep in sync with FrontierRound.cs."""
    def __init__(self,op,room,cls,boost,health):
        self.op,self.room,self.cls,self.boost,self.hp=op,room,cls,boost,health
        self.style=(op if op<7 else (room*3+op)%7)
        self.full=self.foe=(180+op*38 if op<7 else 560 if op==7 else 195+45*(op-8)+50*room)
        self.x,self.y,self.u,self.v=-370,0,355,0
        self.t=self.cd=self.dodge=self.safe=self.lamp=self.lx=self.ly=self.lock=0
        self.wind=self.tx=self.ty=self.shape=self.moves=self.hit=self.counters=0
        self.rest=15
        self.guard=0
        self.gx=self.x
        self.gy=self.y
        self.marks=0 if op>=8 else 3

    def danger(self):
        if self.shape==0:return near(self.x,self.y,self.u,self.v,195)
        if self.shape==1:return abs(self.y-self.ty)<=75
        if self.shape==2:return near(self.x,self.y,self.tx,self.ty,135)
        return not near(self.x,self.y,self.u,self.v,153) and near(self.x,self.y,self.u,self.v,345)

    def hurt(self,power):
        if self.safe:
            if self.safe>=3:
                self.guard=0
                self.counters+=1
                self.foe-=16
            return
        self.hit+=1
        self.hp-=power

    def tick(self,b):
        self.t+=1
        for name in ('cd','dodge','safe','lock'):
            setattr(self,name,max(0,getattr(self,name)-1))
        direction=b%16
        dx,dy=DX[direction],DY[direction]
        speed=22 if dx and dy else 31
        if b//16==2 and not self.dodge:
            if direction==0:dx=-1 if self.u>=self.x else 1
            self.safe,self.dodge,speed=4,17,93 if dx and dy else 130
        self.x=max(-565,min(565,self.x+dx*speed))
        self.y=max(-245,min(245,self.y+dy*speed))
        if self.op>=8:
            for i in range(2):
                if near(self.x,self.y,(-260,245)[i],(182,-182)[(i+self.room)%2],82):self.marks|=1<<i
            if self.t%50==0:
                if self.op==8 and abs(self.y)<88:self.hurt(9)
                if self.op==9 and abs(self.x-((self.t//50)%3-1)*300)<95:self.hurt(11)
                if self.op==10 and abs(self.y)>135:self.hurt(12)
        if self.guard and not near(self.x,self.y,self.gx,self.gy,105):self.guard=0
        if b//16==3 and not self.lock:
            if self.lamp:
                if near(self.lx,self.ly,self.u,self.v,235):
                    self.foe-=31+self.boost
                    self.guard=0
                self.lamp,self.lock=0,35
            else:
                self.lamp,self.lock,self.lx,self.ly=55,6,self.x,self.y
        if self.lamp:
            self.lamp-=1
            if self.lamp%10==0 and near(self.lx,self.ly,self.u,self.v,235):self.foe-=6
        if b//16==1 and not self.cd:
            self.cd=CD[self.cls]
            if near(self.x,self.y,self.u,self.v,REACH[self.cls]):
                if self.guard<3:
                    self.foe-=POWER[self.cls]+self.boost
                    # Advanced rivals learn the angle of repeated attacks.
                    if 1<=self.op<=7:
                        if not self.guard:self.gx,self.gy=self.x,self.y
                        self.guard+=1
        if self.foe<=0:return
        if self.rest>0:self.rest-=1
        phase=self.foe*2<=self.full
        if self.wind:
            self.wind-=1
            if not self.wind:
                if self.danger():self.hurt(17+self.style+int(phase)*4+self.room*2)
                if self.shape==1:self.u,self.v=self.tx,self.ty
                self.rest=9 if phase else 14
        elif self.rest==0:
            self.shape=(self.style+self.moves+(2 if phase else 0))%4
            if self.shape==0 and not near(self.x,self.y,self.u,self.v,185):
                self.u+=chase(self.u,self.x,24)
                self.v+=chase(self.v,self.y,24)
            else:
                self.tx,self.ty=self.x,self.y
                self.wind=12-self.style%4-(2 if phase else 0)
                self.moves+=1
        else:
            self.u+=chase(self.u,self.x,12)
            self.v+=chase(self.v,self.y,12)

    def result(self):
        if self.hp<=0 or self.t>=DURATION:return -1
        return int(self.foe<=0 and self.marks==3)


def start(p,s,op,trial):
    cls,bonus,hp=loadout(p)
    s.update(page='live',fight=dict(op=op,room=0,cls=cls,boost=bonus,health=hp,
                                    hits=0,counters=0,trial=trial))


def choices(p,s,now):
    from . import crossroads as c
    if s['page']=='front':
        return ['Expedition runs','Arena circuit','Trophies & dyes','Back']
    if s['page']=='trail':
        return [NAMES[i+8] if ok else 'Locked / '+c.LOCK[i] for i,ok in enumerate(c.unlocked(p))]+[
            'Loot   /   '+('Shreds' if s.get('shreds') else 'Splinters'),'Back']
    if s['page']=='ring':
        return ['Rival   /   '+NAMES[s.get('picked',0)],'Practice' if s.get('drill') else 'Challenge',
                'Begin duel','Finale' if finale(s) else 'Finale   /   Win all seven','Back']
    return ['Update to Ire 26','Retreat','-','-','-']


def finale(s):
    return all(s.get('live_wins',{}).get(str(i)) for i in range(7))


def play(p,s,a,now):
    from . import crossroads as c
    if s['page']=='front':
        if a==2:
            from . import honors
            honors.open_page(p,s,now)
        else:s['page']=('trail','ring','','home')[a]
    elif s['page']=='trail':
        if a==4:s['page']='front'
        elif a==3:s['shreds']=not s.get('shreds')
        elif c.unlocked(p)[a]:start(p,s,8+a,False)
        else:s['note']='Clear '+c.LOCK[a]+' first.'
    elif s['page']=='ring':
        if a==0:s['picked']=(s.get('picked',0)+1)%7
        elif a==1:s['drill']=not s.get('drill')
        elif a==2:start(p,s,s.get('picked',0),bool(s.get('drill')))
        elif a==3:
            if finale(s):start(p,s,7,bool(s.get('drill')))
            else:s['note']='Beat all seven in real-time Challenge mode.'
        else:s['page']='front'
    elif s['page']=='live' and a!=1:raise ValueError('Use the real-time controls')
    elif s['page']=='live' and a==1:
        s['page']='trail' if s.pop('fight')['op']>=8 else 'ring'
        s['note']='Retreated. No rewards spent.'


def describe(p,s,now):
    from . import crossroads as c
    page=s['page']
    cls,boost,hp=loadout(p)
    info='%s   /   HP %d   /   Attack +%d'%(duel.CLASSES[cls],hp,boost)
    if page=='front':return 'The Outer Court',info,'Real time. Equip in camp. Dodge on impact to counter. Plant and recall the Lantern.',17
    if page=='trail':return 'Expeditions',info,'Three chambers. Light both seals and defeat each keeper. Daily limits shared.',8
    if page=='ring':
        i=s.get('picked',0)
        return ('Arena circuit',duel.CLASSES[i]+'   /   '+str(c.arena_cash(p,now//86400)['remaining'])+' coins left today',
                'Practice gives no rewards. A win gives 5 coins. Lose for 1. Shared daily limit.',i+1)
    f=s['fight']
    return NAMES[f['op']],'%s   /   HP %d   /   Attack +%d'%(duel.CLASSES[f['cls']],f['health'],f['boost']),'',17


def replay(p,s,moves,now):
    from . import crossroads as c
    if not isinstance(moves,str) or not 1<=len(moves)<=DURATION:raise ValueError('Invalid recording')
    f=s['fight']
    op=f['op']
    sim=Round(*(f[k] for k in ('op','room','cls','boost','health')))
    for ch in moves:
        b=CODES.find(ch)
        if b<0 or b%16>8 or sim.result():raise ValueError('Invalid recording')
        sim.tick(b)
    result=sim.result()
    if not result:raise ValueError('Unfinished round')
    s.pop('note',None)
    f['hits']+=sim.hit
    f['counters']+=sim.counters
    if result==1 and op>=8 and f['room']<2:
        f['room']+=1
        return
    s.pop('fight')
    if result==1 and not f['trial']:
        wins=s.setdefault('live_wins',{})
        wins[str(op)]=wins.get(str(op),0)+1
        s['classes']=sorted(set(s.get('classes',[])+[f['cls']]))
        for stat,ok in [('flawless',not f['hits']),('counters',f['counters']>0)]:
            if ok:s[stat]=s.get(stat,0)+1
        week=(now//86400+3)//7
        if s.get('live_week')!=week:s.update(live_week=week,week_wins=[])
        if op not in s['week_wins']:s['week_wins'].append(op)
    if op>=8:
        if result==1:
            flags=('S' if op==8 else '' if op==9 else 'LR') if not f['hits'] else 'H'
            c.expedition(p,s,dict(k=op-8,flags=flags,pos=44 if s.get('shreds') else 8),now)
        else:s['note']='Fallen. Try again without spending a ticket.'
        s['page']='trail'
    else:
        from WorldUtilities.arena import RULES
        count=0
        if not f['trial']:
            a=c.arena_cash(p,now//86400)
            rule=RULES[1]
            count=min(a['remaining'],rule['WinRewardAmount' if result==1 else 'LoseRewardAmount'])
            if count:c.mail(p,rule['RewardIndex'],count,now,'Outer Court')
            a['remaining']-=count
        s.update(page='ring',note=('Victory' if result==1 else 'Defeat')+
                 ('   /   Practice' if f['trial'] else f'   /   {count} coins sent to Mail.'))
