"""Offline calendar. A paid fight carries its original event until settlement."""
import hashlib
import os
from . import shop_clock

PERIOD=86400
LEGACY_PERIOD=4*PERIOD
NEW_YEAR_BOX=160102
KEY='festival76'
THEMES=('Halloween','Chuseok','Christmas','New Year','Lunar New Year','Anniversary')
BONUSES=('Gem rebate','Half-price World Boss','World Boss offerings',
         'Campaign XP +20%','World Boss XP +20%','Rift XP +20%','Dungeon XP +20%',
         'Campaign gold +20%','World Boss gold +20%','Rift gold +20%','Dungeon gold +20%',
         'Money shop −20%','Forge −20%','Mileage −50%')
SALES={'Money':(11,80),'Forge':(12,80),'Mileage':(13,50)}
MODES=('campaign','boss','rift','dungeon')
GIFTS=(((25012,1),),(),((97751,30),),((0,300000),(NEW_YEAR_BOX,1)),
       ((97201,100),(97250,15),(97251,15)),((0,1250),))

def enabled():
    return os.environ.get('IRE_FESTIVALS')=='1'

def pick(seed,cycle,size):
    """Stable shuffled decks with no adjacent repeats, even at the seam."""
    deck,slot=divmod(cycle,size)
    def draw(n):
        return sorted(range(size),key=lambda i:hashlib.sha256(
            f'ire76/{seed}/{size}/{n}/{i}'.encode('ascii')).digest())
    order=draw(deck)
    # Leave the last card untouched so a time jump only needs two decks.
    if deck and order[0]==draw(deck-1)[-1]:
        order[0],order[1]=order[1],order[0]
    return order[slot]

def double_day(seed,day):
    """One independent roll per character-day, stable across offline restarts."""
    roll=hashlib.sha256(f'ire79/double/{seed}/{day}'.encode('ascii')).digest()
    return int.from_bytes(roll[:8],'big') < (1<<64)//5

def _deck(seed,number,previous):
    """Shuffle six goals. Any two neighbouring days use at most four cards."""
    cards=sorted(range(len(THEMES)),key=lambda i:hashlib.sha256(
        f'ire79/season/{seed}/{number}/{i}'.encode('ascii')).digest())
    # At a deck seam protect gaps of one, two and three cards. The first
    # new card must avoid the last three, the second the last two, etc.
    for slot in range(3):
        forbidden=previous[slot-3:]
        j=next(j for j in range(slot,len(cards)) if cards[j] not in forbidden)
        cards[slot],cards[j]=cards[j],cards[slot]
    return cards

def _calendar(f,cycle):
    size=len(THEMES)
    if 'deck' not in f:
        # Honour the already active day on installations with an old save.
        # The old shuffle used one card per day, so we can resume mid-deck.
        start=f['cycle']//size*size
        deck=[pick(f['seed'],start+i,size) for i in range(size)] if start>=0 else []
        f.update(deck=deck,drawn=f['cycle']+1,other=-1)
    if f['cycle']==cycle:
        return
    # Advance missed days without granting their prizes. Store just one
    # deck so an ordinary camp refresh needs no random draws or scanning.
    for day in range(f['cycle']+1,cycle+1):
        goals=[]
        for _ in range(2 if double_day(f['seed'],day) else 1):
            number,slot=divmod(f['drawn'],size)
            if slot==0:
                f['deck']=_deck(f['seed'],number,f['deck'])
            goals.append(f['deck'][slot])
            f['drawn']+=1
    f.update(cycle=cycle,theme=goals[0],other=goals[1] if len(goals)==2 else -1,
             bonus=pick(f['seed'],cycle,len(BONUSES)),wins=0,spent=0)

def sync(p):
    if not enabled() or not p.get('character_sn'):
        return
    now=shop_clock.elapsed()
    f=p.get(KEY)
    if not f:
        f=p[KEY]=dict(seed=os.urandom(16).hex(),start=now,period=PERIOD,cycle=-1)
    elif f.get('period',LEGACY_PERIOD)==LEGACY_PERIOD:
        # Retain a live four-day event for at most one day and never extend
        # its old deadline. A lapsed event advances under the old schedule
        # once before switching. Preserve the shuffle index and paid fights.
        old_cycle=max(f['cycle'],(now-f['start'])//LEGACY_PERIOD,0)
        remaining=min(PERIOD,f['start']+(old_cycle+1)*LEGACY_PERIOD-now)
        f.update(start=now+remaining-(old_cycle+1)*PERIOD,period=PERIOD)
    cycle=max(f['cycle'],(now-f['start'])//PERIOD,0)
    _calendar(f,cycle)
    return max(1,min(PERIOD,f['start']+(cycle+1)*PERIOD-now))

def _klaus_rotation(p):
    # Read the same unlocks at preview and payout, including retained NG+5.
    from .rifts import KLAUS
    from QuestsHandlers.quests_bosscrack_handler import cracks, _can_enter
    return [item for index,item in KLAUS if cracks.get(index) and _can_enter(p,cracks.get(index))]


def _klaus_prize(rotation, completed):
    # An offering earned before the first unlock can be kept for later.
    options = rotation or (97600,)
    return options[completed % len(options)]


def _progress(p, f):
    held = {98790: 0, 98791: 0}
    for stack in p.get('inventory', ()):
        item = stack['item_index']
        if item in held:
            held[item] += stack['item_count']
    details = dict(ire_pumpkins=held[98791], ire_pouches=held[98790])
    if 2 in (f['theme'], f['other']):
        rotation = _klaus_rotation(p)
        details.update(ire_klaus=_klaus_prize(rotation, f['wins']//5),
                       ire_klaus_unlocked=len(rotation))
    return details


def camp(p,pid,result,remaining=None):
    if pid not in (82507,82501,82900):
        return
    if not remaining:
        remaining=sync(p)
    if not remaining:
        return
    f=p[KEY]
    result.update(event_type=f['bonus'],event_status=1,event_remind_sec=remaining)
    if pid==82507:
        f['view']=f['bonus']
        result.update(_progress(p, f))
        result.update(ire_day=f['cycle'],ire_theme=f['theme'],ire_other=f['other'],ire_wins=f['wins'],ire_spent=f['spent'])

def snapshot(p):
    f=p.get(KEY)
    if f and enabled():
        p['battle'][KEY]={k:f[k] for k in ('cycle','theme','bonus','wins')}
        p['battle'][KEY]['other']=f.get('other',-1)

def run(p):
    return (p.get('battle') or {}).get(KEY,{}) if enabled() else {}

def rewards(p,row):
    b=p.get('battle') or {}
    mode=b.get('mode')
    bonus=run(p).get('bonus')
    if mode not in MODES or bonus is None:
        return row
    i=MODES.index(mode)
    key='exp' if bonus==3+i else 'gold' if bonus==7+i else None
    if key and row.get('event_'+key,0)>0:
        return dict(row,**{key:row['event_'+key]})
    return row

def sale(price,percent):
    return max(1,(int(price)*percent+50)//100) if price else 0

def quote(p,row):
    f=p.get(KEY) if enabled() else None
    spec=SALES.get(row['category'])
    if not f or not spec or row['currency'] not in ('gold','gem','mileage'):
        return row
    if f['bonus']==spec[0]:
        return dict(row,final_price=min(row['final_price'],sale(row['price'],spec[1])))
    # An old open sale must never silently turn into a full-price purchase.
    return None if f.get('view')==spec[0] else row

def fee(p,row):
    f=p.get(KEY,{}) if enabled() else {}
    if f.get('bonus')==1:
        return row['event_start_price']
    return None if f.get('view')==1 else row['start_price']

def _mail(p,item,amount,title,*,currency="gem"):
    from .books import _mail as send
    send(p,item,amount,shop_clock.now(),title)
    if not item:
        post=p['posts'][-1]
        del post['items']
        post[currency]=amount

def debit(p,amount):
    f=p.get(KEY) if enabled() else None
    if f and f['bonus']==0 and f['spent']<2000 and amount>0:
        f['spent']=min(2000,f['spent']+amount)
        if f['spent']==2000:
            _mail(p,0,600,'Gem rebate')

def victory(p,ticket,world=None):
    """One call per accepted win. A Bridge replay never comes through here."""
    if not ticket:
        return []
    f=p.get(KEY,{})
    state=f if f.get('cycle')==ticket['cycle'] else ticket
    state['wins']+=1
    n=state['wins']
    rewards=[]
    if world and ticket['bonus']==2:
        if world['index'] in (176050,176060,176070):
            from .bridge_rewards import OFFERINGS
            item=OFFERINGS[4+min(2,(world['boss_grade']-1)//5)]
        else:
            level=world['boss_level']
            item=164001 if level<40 else 164002 if level<75 else 164006
        rewards.append((item,1))
    # Both seasonal goals share the same eligible wins and deadline.
    # Promotions and the win counter are applied just once above.
    _season_reward(p,ticket['theme'],n,rewards)
    other=ticket.get('other',-1)
    if 0<=other<len(THEMES) and other!=ticket['theme']:
        _season_reward(p,other,n,rewards)
    return rewards

def _season_reward(p,theme,n,rewards):
    if theme in (0,1):
        rewards.append((98791-theme,10))
    elif theme==2 and n%5==0:
        rewards.append((_klaus_prize(_klaus_rotation(p), n//5-1), 1))
    if n==(10 if theme in (0,2) else 5):
        for item,qty in GIFTS[theme]:
            _mail(p,item,qty,THEMES[theme],currency="gold" if theme==3 else "gem")

def bake(tt,cc):
    from copy import deepcopy
    from . import gear
    # Distinct ID keeps all previously earned boxes and shop rolls intact.
    items={r['Index']:r for r in tt['Item']}
    labels={r['Keyword'] for r in tt['Localize_EN']}
    if (NEW_YEAR_BOX in items or str(NEW_YEAR_BOX) in labels or
            any(int(r['BoxDropIndex'] or 0)==NEW_YEAR_BOX for r in cc['PremiumShop'])):
        raise ValueError("New Year box ID already used")
    template=next(r for r in cc['Item'] if int(r['Index'])==164034)
    box=deepcopy(items[164034])
    box.update(Index=NEW_YEAR_BOX,Localize=str(NEW_YEAR_BOX))
    gear._emit(tt,cc,template,box,"New Year S+ Box",
               "Appraise for one Normal S+ weapon or armour piece.",labels)
    # The native shop reads EventBuyPrice only under the corresponding switch.
    shop={int(r['Index']):r for r in cc['PremiumShop']}
    for row in tt['PremiumShop']:
        original=shop[row['Index']]
        spec=SALES.get(original['Category'])
        if spec and original['BuyType'] in ('Gem','Gold','Mileage'):
            price=sale(row['BuyPrice'],spec[1])
            row['EventBuyPrice']=float(price)
            original['EventBuyPrice']=str(price)
    for i,label in enumerate(BONUSES):
        tt['Localize_EN'].append(dict(Keyword=str(i),Name=label,Contents=label+'  {0}',Tooltip=''))
    items={r['Index'] for r in tt['Item']}
    assert all(item in items for gifts in GIFTS for item,_ in gifts if item)
    assert all(r['EventStartPrice']>0 or r['StartPrice']==0 for r in tt['WorldBoss'])
