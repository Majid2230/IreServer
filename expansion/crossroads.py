"""Single-player tactical expeditions. The client sends button indexes, never outcomes."""
from . import gear, bosses, rifts, frontier

# Rows are a 9 x 5 playfield. The center entrance and upper and lower exits
# stay on the same axes to keep touch targets stable when the route changes.
FIELDS = (
    ('...S..#.X', '.####...#', '...~~..E.', '#.#~~.#.#', '..B~~...X'),
    ('..B.#...X', '.##...#.#', '...G#G.E.', '.#..#..#.', '..#..B..X'),
    ('..M....?X', '.###?#.##', '...#?..E.', '##.#?#.#.', '..M....?X'),
    ('#########', '...!.....', '.........', '.....!...', '#########'))
NAMES = ('Drowned Causeway', 'Choir Furnace', 'Inverted Cloister', 'Beyond the Bridge')
CLUES = ('Ring the bell or find the scout. Defeat the ferryman, then exit.',
         'Use both bells to lift the gates. Evade the red vents.',
         'Light a mirror. Your shadow follows two moves behind.',
         'Red tiles hurt. Follow the bell across the bridge.')
GATES = ((20063,5), (20035,6), (20063,6))
LOCK = ('NG+4 final', 'NG+5 stage 35', 'NG+5 final')
N = 9


def unlocked(p):
    from QuestsHandlers.quests_handler import _collect_cleared_map
    cleared = _collect_cleared_map(p.get("quests"))
    return [any(cleared.get(f"{i}:{v}") for v in range(level,7)) for i,level in GATES]


def bridge_open(p):
    st = p.get("despair", {})
    return bool(p.get("beyond_unlocked") or (st.get("floor")==50 and st.get("league")==5))


def mail(p, item, amount, now, title):
    # Mail keeps the game's cached inventory and the server in sync on claim.
    posts = p.setdefault("posts", [])
    sn = max((a["post_sn"] for a in posts), default=1000) + 1
    posts.append(dict(post_sn=sn, title=title, message=title, created_at=now, expire_at=0,
                      is_attach_received=False, items=[dict(item_index=item, item_count=amount)]))


def fresh(k, floor=1, hp=12, total=0, shortcut=False):
    cells = list(''.join(FIELDS[k]))
    if k==3:
        cells[26]='X'
        cells[12 if floor==2 else 21]='B'
        # The early detour teaches the high lane before moving gates appear.
        if floor==2:cells[22]='G'
        if floor in (3,6):cells[16]='#'
        if floor in (5,7,9):cells[32]='#'
        if floor>=8: cells[24]='G'
        if floor==10: cells[25]='E'
    elif k==0 and shortcut:
        cells[13]='.'
    return dict(k=k, floor=floor, hp=hp, pos=18, trail=[], time=0, total=total,
                flags='', cells=''.join(cells), info=CLUES[k], foe=[2,3,3,4][k])


def threats(r):
    k, t = r['k'], r['time']
    if k==0:
        return {i for i,c in enumerate(r['cells']) if c=='~'} if 'B' not in r['flags'] and t%4!=0 else set()
    if k==1:
        channel=(1+2*t)%9
        return {i for i in range(45) if i%9==channel or ('L' not in r['flags'] and i in (11,29,38))
                or ('R' not in r['flags'] and i in (6,15,33))}
    if k==2:
        return set(r['trail'][-2:-1])
    safe = (r['floor'] + t//2) % 3 + 1
    danger={i for i in range(9,36) if i//9!=safe and (i%9+t)%3==0}
    if 6<=r['floor']<=7: danger.update(r['trail'][-2:-1])
    if r['floor']>=8 and 'B' not in r['flags']:
        danger.update(range(safe*9+1,safe*9+9))
    if t==0: danger.discard(18)
    return danger


def floor_tile(r,i):
    c = r['cells'][i]
    if c=='?':
        if i==7:return '.' if 'L' in r['flags'] else '#'
        if i==43:return '.' if 'R' in r['flags'] else '#'
        return '.' if r['flags'] else '#'
    if c=='G':
        if r['k']==1: return '.' if ('L' if i==21 else 'R') in r['flags'] else 'G'
        return '.' if 'B' in r['flags'] else 'G'
    if c=='~' and 'B' in r['flags']:return '.'
    return c


def step(r, dest):
    """Tap an adjacent cell to move or attack, or one's own cell to wait."""
    k, old, data = r['k'],r['pos'],list(r['cells'])
    if not 0<=dest<45 or abs(old%9-dest%9)+abs(old//9-dest//9)>1:return ''
    c = floor_tile(r,dest)
    if c in '#G':
        r['info']='A gate blocks the way. Reach the bell.' if c=='G' else 'Choose an open tile.'
        return ''
    if c=='X':
        if k==3 and 'B' in data and 'B' not in r['flags']:
            r['info']='Find the bell to lift the seal.'
            return ''
        if 'E' in data or (k==0 and not set('BS').intersection(r['flags'])) or (k==1 and not {'L','R'}<=set(r['flags'])):
            r['info']='Defeat the guardian and finish the route objective first.'
            return ''
    previous=threats(r)
    r['time']+=1
    r['total']+=1
    r['trail']=(r['trail']+[old])[-3:]
    info=''
    if c=='E':
        r['foe']-=1
        if not r['foe']:
            data[dest]='.'
            info='Guardian fallen. Take the glowing exit.'
        else:
            if k==0 and r['foe']==1:
                data[dest]='.'
                data[22]='E'
                if old==22: r['pos']=dest
                info='The ferryman retreated into the flood.'
            else:
                info='Hit again or step away from the marked tiles.'
            if r['foe']%2: r['hp']-=1
    else:
        r['pos']=dest
        if c in 'BSM':
            label=c if k in (0,3) else ('L' if dest<18 else 'R')
            if label not in r['flags']:r['flags']+=label
            data[dest]='.'
            if k==0:
                info='The water recedes.' if c=='B' else 'Scout rescued. Finish to unlock the shortcut at Lv100.'
                if c=='S':data[13]='.'
            if k==1:info='Gate opened. Watch the shifting heat.'
            if k==2:info='A hidden path opens. Find both mirrors for the weekly bonus.'
            if k==3:info='Seal broken. The central gate is open.'
        if c=='!':
            r['hp']-=1
            data[dest]='.'
            info='You drove off the sentinel. Lost 1 health.'
    r['cells']=''.join(data)
    if r['pos'] in previous and r.pop('escort',False):
        info='Scout shield spent. You avoided the marked tile.'
    elif r['pos'] in previous:
        r['hp']-=2
        info='Caught in the marked lane. Lost 2 health.'
        if 'H' not in r['flags']:r['flags']+='H'
    r['info']=info or ('Tap an adjacent guardian to attack. Avoid red.' if 'E' in data else CLUES[k] if k==3 else 'Follow the light to the exit.')
    if r['hp']<=0:return 'loss'
    if c=='X':return 'win'
    return ''


def expedition(p,s,r,now):
    k=r['k']
    key=str(k)
    flags=r['flags']
    optional=('S' in flags, 'H' not in flags, 'L' in flags and 'R' in flags)[k]
    if optional:s.setdefault('badges',{})[key]=True
    day=now//86400
    week=(day+3)//7
    if k==0 and optional:
        # A player can stay on the board across Monday without a login.
        # Settle the preceding contract while its rescue is still recorded.
        from . import books
        books.weekly(p,day,p.setdefault("achievements",{}))
        s["scout_week"]=week
    earned=s.setdefault('earn',{}).setdefault(key,dict(day=day,qty=0,bonus=-1))
    if earned['day']<day:earned.update(day=day,qty=0)
    amount=min(3-earned['qty'],1+int(optional and earned['bonus']<week))
    if amount>1:earned['bonus']=week
    if amount:
        earned['qty']+=amount
        kind=int(r['pos']>=36)
        mail(p,gear.mats(k+4)[kind],amount,now,NAMES[k])
        note=f"{amount} "+('shred' if kind else 'splinter')+" sent to Mail."
    else: note='Daily limit reached. Return tomorrow for more materials.'
    s.update(page='home',note=note)
    s.pop('run',None)


def checkpoint(s,why):
    cp=s.get('checkpoint',1)
    s['run']=fresh(3,cp,total=s['run']['total'])
    s['run']['info']=why+f" Back at floor {cp}."


def crossing(s,r,now):
    f=r['floor']
    if not s.get('trial'):s['best']=max(s.get('best',0),f)
    if f==10:
        if not s['trial']:
            s['record']=min(s.get('record',99999),r['total'])
        s.update(checkpoint=1,cp_turn=0)
    else:
        if f+1 in (4,8):
            s.update(checkpoint=f+1,cp_turn=r['total'])
        s['run']=fresh(3,f+1,min(12,r['hp']+2),r['total'])
        if f+1 in (4,8):s['run']['info']='Checkpoint saved. Ring the bell to break the seal.'
    week=(now//86400+3)//7
    if f in (5,10) and not s['trial'] and s.get('week'+str(f),-1)<week:
        s.update(page='choose',prize=f,week=week)
    elif f==10:
        del s['run']
        s.update(page='home',note='Bridge cleared in %s turns.' % r['total'])
    elif f==5:s['page']='fork'


def award(p,s,now,item):
    f=s['prize']
    if s.get('week'+str(f),-1)<s['week']:
        mail(p,item,2 if f==5 else 1,now,'Beyond the Bridge')
        s['week'+str(f)]=s['week']
    if f==5:s['page']='fork'
    else:
        s.pop('run',None)
        s.update(page='home',note='Bridge cleared. Summon shard sent to Mail.')


def arena_cash(p,day):
    from WorldUtilities.arena import RULES
    a=p.get("arena",{})
    if a.get("day",-1)<day:
        a=p["arena"]=dict(day=day,remaining=RULES[1]['RewardLimitPerDay'])
    return a


def settle(p,s,result,now):
    from WorldUtilities.arena import RULES
    d=s.pop('duel')
    win=result=='win'
    count=0
    if not s['practice'] and result in ('win','loss'):
        rule=RULES[1]
        a=arena_cash(p,now//86400)
        count=min(a['remaining'],rule['WinRewardAmount' if win else 'LoseRewardAmount'])
        if count:mail(p,rule['RewardIndex'],count,now,'Solo Arena')
        a['remaining']-=count
        if win:
            key=str(d['rival'])
            best=s.setdefault('rivals',{})
            best[key]=min(best.get(key,9999),d['turn'])
    s.update(page='arena',note=('Victory' if win else 'Defeat' if result=='loss' else 'Retreated')+f'   /   {count} coins sent to Mail.')


def risk_open(p,s,now):
    return not s['trial'] and s.get('risk',-1)<(now//86400+3)//7 and any(unlocked(p)) and s['run']['hp']>3


def scout(p,s):
    return p.get('character_level',1)>=110 and bool(s.get('badges',{}).get('0'))


def controls(p,s,now):
    """Offer only server-generated actions, including all reward choices."""
    from . import duel
    page=s['page']
    if page.startswith('honor'):
        from . import honors
        return honors.screen(p,s,now)[4]
    if page in ('front','trail','ring','live'):return frontier.choices(p,s,now)
    k=s.get('choice',0)
    if page=='home':
        return ['Expeditions','Beyond the Bridge','Solo Arena','Records']
    if page=='routes':
        return [NAMES[i] if ok else 'Locked / '+LOCK[i] for i,ok in enumerate(unlocked(p))]+['Back']+(
                ['Scout   /   '+('Extra health' if s.get('supply') else 'Safe passage')] if scout(p,s) else [])
    if page=='bridge':
        return ['Enter' if bridge_open(p) else 'Practice only','Back']
    if page=='arena':
        return ['Rival  /  '+duel.NAMES[k],'Votive Lantern' if s.get('light') else 'Longsword',
                'Practice' if s.get('practice',False) else 'Challenge','Begin duel','Back']
    if page=='duel':return list(duel.view(s['duel'])[3])+['Forfeit']
    if page=='map':return ['Wait','Retreat']
    if page=='fork':return ['Repair   +5 HP','Risk   -3 HP' if risk_open(p,s,now) else 'Press on']
    if page=='choose':
        return [('IV','V','VI')[i]+'   /   '+('Bundle' if s['prize']==5 else 'Shard') if ok else 'Locked'
                for i,ok in enumerate(unlocked(p))]+['Pass']
    if page=='shards':
        return [b.name for b in bosses.RIFTS[(s['depth']-4)*5:(s['depth']-3)*5]]+['Back']
    if page=='retreat':return ['Resume','Leave run']
    if page=='records':return ['Back']
    raise ValueError(page)


def play(p,s,a,now):
    from . import duel
    page=s['page']
    if page=='home' and a==200:
        s.pop('note',None)
        s['page']='front'
        return
    if not (page=='map' and 100<=a<145) and not 0<=a<len(controls(p,s,now)):
        raise ValueError('Unknown control')
    s.pop('note',None)
    if page.startswith('honor'):
        from . import honors
        honors.play(p,s,a,now)
    elif page in ('front','trail','ring','live'):frontier.play(p,s,a,now)
    elif page=='home':
        s['page']=('routes','bridge','arena','records')[a]
    elif page=='routes':
        if a==3:s['page']='home'
        elif a==4:
            s['supply']=not s.get('supply')
            s['note']='Scout packs +3 HP for the next routes.' if s['supply'] else 'Scout shields the first marked tile on each route.'
        elif unlocked(p)[a]:
            s['run']=fresh(a,shortcut=p.get('character_level',1)>=100 and s.get('badges',{}).get('0'))
            if scout(p,s):
                if s.get('supply'):s['run'].update(hp=15,cap=15)
                else:s['run']['escort']=True
            s['page']='map'
        else:s['note']='Clear '+LOCK[a]+' to reach this expedition.'
    elif page=='bridge':
        if a:s['page']='home'
        else:
            trial=not bridge_open(p)
            if trial != s.get('trial',trial):s.update(checkpoint=1,cp_turn=0)
            s.update(page='map',trial=trial)
            cp=s.get('checkpoint',1) if not s['trial'] else 1
            s['run']=fresh(3,cp,total=s.get('cp_turn',0) if cp>1 else 0)
    elif page=='arena':
        if a==0:s['choice']=(s.get('choice',0)+1)%7
        elif a==1:s['light']=not s.get('light',False)
        elif a==2:s['practice']=not s.get('practice',False)
        elif a==3:
            s.setdefault('practice',False)
            s.update(page='duel',duel=duel.start(s.get('choice',0),s.get('light',False)))
        else:s['page']='home'
    elif page=='duel':
        if a==4:s.update(page='retreat',before='duel')
        else:
            result=duel.step(s['duel'],a)
            if result:settle(p,s,result,now)
    elif page=='map':
        if a==1:s.update(page='retreat',before='map')
        else:
            r=s['run']
            outcome=step(r,a-100 if a>=100 else r['pos'])
            if outcome=='win':
                if r['k']==3:crossing(s,r,now)
                else:expedition(p,s,r,now)
            if outcome=='loss':
                if r['k']==3:checkpoint(s,'You fell.')
                else:
                    s.pop('run')
                    s.update(page='routes',note='You fell. No supplies or tickets lost.')
    elif page=='retreat':
        if a==0:s['page']=s['before']
        elif s['before']=='duel':settle(p,s,'retreat',now)
        else:
            if s['run']['k']==3 and s.get('checkpoint',1)>1:s['cp_turn']=s['run']['total']
            s.pop('run')
            s['page']='home'
    elif page=='choose':
        if a==3:
            if s['prize']==10:
                s.pop('run')
                s['page']='home'
            else:s['page']='fork'
        elif unlocked(p)[a]:
            if s['prize']==5:award(p,s,now,gear.mats(4+a)[0])
            else:s.update(page='shards',depth=4+a)
    elif page=='shards':
        if a==5:s['page']='choose'
        elif unlocked(p)[s['depth']-4]:award(p,s,now,rifts.offering(s['depth'],a))
    elif page=='fork':
        r=s['run']
        if a==0:r['hp']=min(12,r['hp']+5)
        eligible=risk_open(p,s,now)
        s['page']='map'
        if a and eligible:
            r['hp']-=3
            s['risk']=(now//86400+3)//7
            depth=4+max(i for i,ok in enumerate(unlocked(p)) if ok)
            mail(p,gear.mats(depth)[0],1,now,'Bridge toll')
            r['info']='One splinter sent to Mail. Lost 3 health.'
    elif page=='records':s['page']='home'


def screen(p,s,now):
    from . import duel
    page=s['page']
    mode=0
    title='The Crossroads'
    status='SOLO    /    TACTICAL CHALLENGES'
    hint='Moves save automatically. Find rewards in camp Mail.'
    art=23
    board=red=''
    pos=hp=cap=enemy=maximum=0
    if page.startswith('honor'):
        from . import honors
        title,status,hint,art,_=honors.screen(p,s,now)
    elif page in ('front','trail','ring','live'):
        title,status,hint,art=frontier.describe(p,s,now)
        if page=='live':
            from . import honors
            f=s['fight']
            mode=3
            board=','.join(str(f[k]) for k in ('op','room','cls','boost','health'))+','+str(honors.tint(s))
            red='1' if f['trial'] else '0'
    elif page=='routes':
        title='Expeditions'
        status='RIFT MATERIALS   /   3 PER ROUTE DAILY'
        hint='Upper exit grants splinters. Lower exit grants shreds.'
        art=8
    elif page=='bridge':
        title=NAMES[3]
        art=11
        status='TEN FLOORS    /    CHECKPOINTS 4 AND 8'
        hint='Weekly rewards at 5 and 10.' if bridge_open(p) else 'Clear Ultimate 50 for prizes. Practice costs no tickets.'
    elif page=='arena':
        title='Solo Arena'
        i=s.get('choice',0)
        art=1+i
        status=duel.CLASSES[i].upper()+'    /    '+str(arena_cash(p,now//86400)['remaining'])+' COINS LEFT TODAY'
        hint='5 for a win, 1 for a loss. Practice and retreats pay zero.'
    elif page=='map':
        r=s['run']
        k=art=r['k']
        mode=1
        pos=r['pos']
        board=''.join(floor_tile(r,i) for i in range(45))
        red=''.join('1' if i in threats(r) else '0' for i in range(45))
        hp,cap=r['hp'],r.get('cap',12)
        enemy=r['foe'] if 'E' in board else 0
        maximum=[2,3,3,4][k]
        title=NAMES[k]
        status=('Floor '+str(r['floor'])+('   /   Practice' if s['trial'] else '') if k==3 else
                ('Scout or bell','Ring both bells','Light a mirror')[k])+'   /   Turn '+str(r['total']+1)
        hint=r['info']
    elif page=='duel':
        mode=2
        d=s['duel']
        art=d['rival']+1
        title,status,hint,_,hp,cap,enemy,maximum=duel.view(d)
        pos=d['pool']
    elif page in ('choose','shards'):
        art=20
        title='Choose your reward'
        status='FLOOR '+str(s['prize'])+'    /    WEEKLY'
        hint='Rewards go to Mail. Only unlocked depths are eligible.'
    elif page=='fork':
        art=12
        title='The toll'
        status='HEALTH   '+str(s['run']['hp'])+' / 12'
        hint='Risk grants a weekly splinter with an unlocked Rift.' if risk_open(p,s,now) else 'The toll is closed. You can repair at no cost.'
    elif page=='retreat':
        title='Leave the fight?'
        status='RETREAT'
        hint='No reward. Choose Camp instead to save your place.'
    elif page=='records':
        title='Field records'
        art=17
        status='RIVALS   %d/7     /     SECRETS   %d/3' % (len(s.get('rivals',{})),len(s.get('badges',{})))
        hint='Bridge best floor %s. Best ranked clear in turns   %s.'%(s.get('best',0),s.get('record','--'))
    values=[s['seq'],mode,title,status,s.get('note',hint),art,'^'.join(controls(p,s,now)),board,red,pos,hp,cap,enemy,maximum]
    return '|'.join(str(x).replace('|','/') for x in values)


def request_board(p,packet,now):
    s=p.setdefault('crossroads',dict(seq=0,page='home'))
    seq=packet.get('seq')
    button=packet.get('tap')
    if type(button) is not int or type(seq) is not int:
        raise ValueError('Invalid turn')
    if button!=-1 and seq==s['seq']:
        if s['page']=='live' and button==220:frontier.replay(p,s,packet.get('moves'),now)
        else:play(p,s,button,now)
        s['seq']+=1
    return screen(p,s,now)
