"""Three solo Bridge leagues on the 50 supplied Despair scenes.

The Unity scene owns its objective, triggers, paths, UID and wave timing. Only
the data attached to existing spawners changes. The last scene in each ten
has a runner, a sentry and a single key enemy. Killing a sentry never ends a
floor. The four original groups on floors ending in 8 still arrive in waves.
"""
from copy import deepcopy

from . import bosses

LEAGUES = ('Abyssal', 'Infernal', 'Eclipse')
STONES = {4: 40, 14: 140, 24: 240, 34: 340, 44: 443}
# Relative IDs of *Despair* models, never story variants with scripted exits.
# Infantry, ranged/fast flanker, captain, second captain and the siege boss.
COMPANIES = (
    (10, 21, 35, 25, 55),        # stone and lion
    (60, 61, 65, 75, 105),       # storm
    (121, 111, 115, 125, 155),   # archers behind the knights
    (160, 162, 165, 175, 206),   # ash
    (220, 211, 225, 215, 255),   # night
    (20, 11, 265, 275, 305),     # sunken order
    (120, 111, 125, 115, 385),   # archers and blades
    (170, 172, 435, 165, 205),   # embers
    (210, 221, 235, 225, 505),   # shadow
)
# No two consecutive sections have the same spearhead.
MARCH = ((1, 2, 4, 0, 5), (3, 5, 0, 6, 7), (8, 7, 2, 1, 4))
# The second enemy on floor 20 advances behind the first. Other checkpoints
# pair a melee fighter with a separate, easier-to-interrupt guard.
DUELS = ((105, 106), (205, 206), (385, 406))
# Corresponding designs in BossArt.Design. All three final actors are specific
# to the Bridge. Their silhouettes, casts and abilities live in BridgeFights.
CALLERS = ((3, 0), (8, 5), (11, 2))
FINALS = (
    ('The Wakekeeper', 'Electronic', 'Stun', 'Darkness', 'Poison',
     'The bells strike inwards. Slip through the tolling rings. Night and Poison break its shell.'),
    ('The Nail Saint', 'Fire', 'Explosion', 'Wind', 'Weak',
     'Watch for a second hammer blow along the crossing seam. Weak to Wind and Curse.'),
    ('Keeper of the Last Door', 'Darkness', 'Weak', 'Electronic', 'Stun',
     'Follow the rotating gaps through the broken gate. Weak to Lightning and Stun.'),
)
# One-handed rivals in very old clients can lack the Comrade prefab. The
# original four classes have full NPC rigs. Reuse native item visuals and
# give never-persistent opponents complete sets, not inventory entitlements.
RIVAL_GEAR = (
    ((32279, 42179, 35629, 47329), (56168, 56329, 56729, 57029)),
    ((830117, 840067, 835167, 845029), (855079, 855129, 855179, 855029)),
    ((930117, 940067, 935167, 945029), (955129, 955179, 955029, 955079)),
)


def recommended(league, floor):
    return 91 + (league-6)*10 + (floor-1)//5


def arm_rivals(foes, league, floor):
    """Use the actual enemy tickets, names and distinct serials from corrupts."""
    from player_db import _level_starts
    from WorldUtilities.item_handler import build_inventorydata
    if league not in (6, 7, 8) or floor not in (9, 19, 29, 39, 49):
        return
    starts = _level_starts()
    classes, sets = RIVAL_GEAR[league-6]
    for i, spawn in enumerate(foes):
        if spawn["spawner_type"] != 3:
            continue
        card = spawn["comrade_data"]
        slot = (i + floor//10 + league-6) % 4
        # The three-on-one rounds deliberately spread the armour budget.
        level = recommended(league, floor) - (len(foes)-1)*3
        head = sets[(slot+floor//10) % 4]
        ids = [classes[slot], *(head+5000*j for j in range(5))]
        card['character_exp'] = starts[min(level, len(starts))-1]
        card['wear_item'] = [
            build_inventorydata(dict(inven_sn=n, item_index=idx, item_count=1, item_state=1))
            for n, idx in enumerate(ids, 1)]


def roster(index, difficulty, points, slots):
    """Map in wave order, even if the Unity serialization order changes."""
    if difficulty not in (6, 7, 8) or not 270001 <= index <= 270050:
        return None
    floor = index-270000
    if floor % 10 == 9:
        return {}  # CorruptSpawner only. No MonsterSpawner in these rooms.
    front, flank, captain, leader = slots[:4]
    result = {}
    ordinal = 0
    for sp in sorted(points, key=lambda p: (p["parent"], p["name"], p["guid"])):
        group = sp["parent"]
        if group.startswith(("KeyMother", "SealStone")):
            pick = leader
            if floor % 10 in (6, 7, 8) and not any(v == captain for v in result.values()):
                pick = captain
        elif floor % 10 == 0:
            pick = captain if group == "NormalMobMother2" else front
        else:
            # A ranged or fast adversary joins the second wave. On large
            # maps hold it back until the vanguard has broken formation.
            pick = (front, flank)[(ordinal + floor // 10) % 2]
            ordinal += 1
        if not pick:
            raise ValueError(("Empty Bridge spawn", index, difficulty, group))
        result[sp["guid"]] = pick
    return result


def _foes(band, floor):
    """Yield (display slot, source actor, role), with empty slots retained."""
    section = (floor-1)//10
    lead = MARCH[band][section]
    vanguard, flank, captain, second, siege = COMPANIES[lead]
    if floor % 10 == 9:
        return ()
    # Interweave companies within a chapter. Switch only the rear line,
    # leaving the front line predictable for a player learning the room.
    if floor % 10 in (2, 4, 7, 8):
        flank = COMPANIES[(lead+band+2+floor%3) % len(COMPANIES)][1]
    if floor % 10 == 0:
        escorts = (second, DUELS[band][0], captain, second, captain)
        principal = (siege, DUELS[band][1], 406, 505, 506)
        return ((0, vanguard, 'guard'), (2, escorts[section], 'escort'),
                (3, principal[section], 'key'))
    team = [(0, vanguard, 'guard'), (1, flank, 'guard')]
    if floor % 10 in (6, 7, 8):
        team.append((2, second, 'pair'))
    role = 'siege' if floor % 10 == 5 else 'pair' if len(team) == 3 else 'leader'
    team.append((3, siege if role == 'siege' else captain, role))
    return team


def _profile(band, floor):
    if floor == 50:
        return FINALS[band]
    if floor in (30, 40):
        spec = bosses.RIFTS[CALLERS[band][floor//10-3]]
        return spec.name, spec.element, spec.ailment, spec.weakness, spec.susceptible, spec.clue


def _stats(band, floor, role, source, profile):
    """Fit the encounter budget to a short room, rather than a 600s Rift.

    Native animation attack rates are higher than custom pulse rates. The
    new captains have a second, physical opening in addition to the shown
    weak channel, so no floor requires a specific elemental weapon.
    """
    step = 50*band + floor-1
    power = 1 + step*.0033
    hp = 1 + step*.0048
    # Per-spawn budgets account for the 10 and 14 guard waves.
    regular = 8200 if floor%10 in (3, 7, 8) else 11300
    life = dict(guard=regular, leader=59400, pair=39100, siege=114000,
                escort=81000 if floor==20 else 37800,
                key={10:129000, 20:117000, 30:165000, 40:192000, 50:254000}.get(floor, 0),
                stone=38000, fairy=5200)[role]
    level = 132 + step//3
    if role in ('stone', 'fairy'):
        return dict(Level=level, MaxHP=round(life*hp),
                    **{k: 6900+step*42 for k in bosses._RESIST.values()})
    if profile:
        _, elem, status, weak, vulnerable, _ = profile
        split = .33 if elem != 'None' else 1
    else:
        weak = min(bosses._RESIST, key=lambda k: int(source[bosses._RESIST[k]]))
        vulnerable = min(bosses._AILMENTS.keys()-{'None'},
                         key=lambda k: (int(source[k+'Resist']), k))
        split = 1 if int(source['AttackPower']) else 0
        status = source['AbnormalType']
    elite = role in ('siege', 'key')
    size = .46 if role == 'guard' else .75 if role == 'pair' else .90 if not elite else 1
    # Allow one unguarded noncritical contact in a representative lv90 outfit.
    phys = 25100 if not profile else 35800
    magic = 16300 if not profile else 23500
    result = dict(Level=level, MaxHP=round(life*hp), AttackPower=round(phys*power*size*split),
                  ElementPower=round(magic*power*size*(1-split)),
                  AbnormalPower=round(6900*power*size) if status!='None' else 0,
                  GroggyResist=round(life*hp*.68) if int(source["GroggyResist"]) else 0,
                  Stability=round((37000+step*155)*size), Force=round((1620+step*5)*size),
                  CriticalRate=900 if elite else 650)
    for k, stat in bosses._RESIST.items():
        amount = (10500 if k==weak else 14800 if k=='Defense' else 24000) + step*64
        result[stat] = round(amount * (.68 if role=='guard' else .89 if not elite else 1))
    for k in ('Stun', 'Weak', 'Poison', 'Explosion'):
        result[k+'Resist'] = round((23800 if k==vulnerable else 80600)*size*power)
    return result


def apply(tables, csvs):
    """Generate matching Unity Quest and server CSV rows before Despair is baked."""
    mob = {int(m['Index']):m for m in tables['Monster']}
    raw = {int(m['Index']):m for m in csvs['Monster']}
    unity_q = {q['Index']:q for q in tables['Quest'] if q['QuestLevel']==5}
    server_q = {int(q['Index']):q for q in csvs['Quest'] if int(q['QuestLevel'])==5}
    labels = {str(r['Keyword']) for r in tables['Localize_EN']}

    def actor(identity, model, role, band, floor):
        if identity in raw or identity in mob:
            raise ValueError(('Duplicate Bridge actor', identity))
        original = raw[340000+model]
        unit = deepcopy(mob[340000+model])
        row = original.copy()
        profile = _profile(band, floor) if role=='key' else None
        unit['Index'] = identity
        row['Index'] = str(identity)
        if profile:
            name, elem, status, _, _, clue = profile
            text = dict(Keyword=str(identity), Name=name, Contents=clue, Tooltip=clue)
            if str(identity) in labels:
                raise ValueError(('Duplicate Bridge name', identity))
            labels.add(str(identity))
            tables['Localize_EN'].append(text)
            if csvs['Localize_EN'] is not tables['Localize_EN']:
                csvs['Localize_EN'].append(text.copy())
            unit.update(Localize=str(identity), ElementType=bosses._ELEMENTS[elem],
                        AbnormalType=bosses._AILMENTS[status])
            row.update(Localize=str(identity), ElementType=elem, AbnormalType=status)
        for key, value in _stats(band, floor, role, original, profile).items():
            target = unit if key in unit else unit['Ability']
            target[key] = type(target[key])(value)
            row[key] = str(value)
        tables['Monster'].append(unit)
        csvs['Monster'].append(row)
        return unit

    for band, league in enumerate(range(6, 9)):
        base = 300000 + (league-1)*10000
        for n in range(1, 6):
            actor(base+n, n, 'fairy', band, 10*n)
        for floor in range(1, 51):
            index = 270000 + floor
            q = deepcopy(unity_q[index])
            db = server_q[index].copy()
            # Preserve the exact SealStone formula used by _scene_objects.
            if floor in STONES:
                stone = STONES[floor]
                actor(base+stone, stone, 'stone', band, floor)
            slots = [0]*4
            for slot, model, role in _foes(band, floor):
                identity = base + floor*10 + (1, 2, 5, 6)[slot]
                unit = actor(identity, model, role, band, floor)
                slots[slot] = identity
                if slot == 3:
                    attack, defense = bosses.counters(unit)
                    q.update(RecommendAttack=attack, RecommendDefense=defense)
                    db.update(RecommendAttack=','.join(attack), RecommendDefense=','.join(defense))
            if floor%10 == 9:
                slots[0] = 300000  # UI placeholder. Actual actors use CorruptSpawner.
            step = band*50+floor-1
            reward = 14700 + step*80 + (5000 if floor%10==0 else 0)
            shared = dict(QuestLevel=league, RecommendLevel=recommended(league, floor),
                          PrevIndex=index-1 if floor>1 else 0, PrevLevel=league if floor>1 else 0,
                          EXP=reward, Gold=reward*5//3, FirstClearReward=0,
                          LimitTime=180 if floor%10==0 else 120)
            q.update(Boss=slots[3] or slots[0], Monsters=slots, **shared)
            db.update(Name=LEAGUES[band]+' '+str(floor), Monsters=','.join(map(str,slots)),
                      **{k:str(v) for k,v in shared.items()})
            tables['Quest'].append(q)
            csvs['Quest'].append(db)
