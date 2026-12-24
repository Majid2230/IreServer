"""NG+5 campaign. Keep the old 182xxx actors for Challenges and paid resumes."""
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


def wind_actions(tables, csvs, source="Rifthound", variant="StormHound", prefix="Storm_"):
    # Rifthound and Prowler use physical-only native actions. Bind elemental
    # damage to their NG+5 copies and leave the originals untouched.
    effects = {a['Name']: a for a in tables['MonsterAffect']}
    cloned = {}
    for a in tuple(tables['MonsterAction']):
        if a['Key'] != source:
            continue
        hit = dict(a, Key=variant)
        src = effects.get(a['AffectName'])
        if a['Target'] == 2 and src and src['Type'] == 0 and src['AttackRate'] > 0:
            key = hit['AffectName'] = prefix + src['Name']
            if key not in cloned:
                e = cloned[key] = dict(src, Name=key, ElementRate=src['AttackRate'])
                tables['MonsterAffect'].append(e)
                csvs['MonsterAffect'].append({k:str(v) for k,v in e.items()})
        tables['MonsterAction'].append(hit)
        csvs['MonsterAction'].append({k:str(v) for k,v in hit.items()})
    assert len(cloned) >= 10


# NG+4's hidden patrols include groups of golems and Hellhounds absent
# from the five preview slots. Keep the chapter-specific replacement
# models. These stage factors compare mean physical + elemental damage
# across ordinary spawns and the native attack rates (see test_edition69).
# In 6-6 give the lion the heavier share, not the archer at range.
_PATROL_PRESSURE = {
    2:1.10, 3:1.53, 4:1.09, 11:1.23, 20:1.06, 21:1.17,
    27:1.53, 29:1.66, 34:1.97, 36:1.05, 37:1.30, 40:1.36, 46:2.42,
    49:1.44, 51:1.22, 62:1.03,
}


def patrol_stats(cat, qi, model):
    # Compare both the stage's NG+4 patrol and the replacement's own
    # template. Golems and hounds have very different action rates. Never
    # hand the hound's 26k power budget to the faster soldiers or archers.
    previous=cat.q[qi,5]["Monsters"]
    guards=[cat.mob[m] for m in previous if 10000<=m<15000]
    base=cat.mob[model]
    def power(row):
        return row["Ability"]["AttackPower"]+row["Ability"]["ElementPower"]
    n=qi-20000
    light=qi in world_rules.SEALS or model==13116
    health=max([8520, base["MaxHP"]]+[m["MaxHP"] for m in guards])
    # Faster ranged shots and respawning seal patrols keep a smaller,
    # positive step up. Every template still gains health and power.
    hp=round(health*((1.15 if light else 1.28)+.004*n))
    pressure=max([9000,power(base)]+[min(power(m),10000) for m in guards])
    multiplier=_PATROL_PRESSURE.get(n,1.)
    if n==13:
        # Share the increase across both lions to limit the elemental peak.
        multiplier=4.90 if model==10432 else 2.93
    elif n==56:
        multiplier=2.40 if model==13116 else 3.50
    return hp,round(pressure*((1.10 if light else 1.16)+.002*n)*multiplier)


# The normal lookup is the last listed NG+4 leader. Mixed rooms sometimes
# bind an earlier one by spawner name. Tests independently join the actual UIDs.
_EARLIER_LEADER = {
    184192:15204, 184312:15105, 184323:15459, 184343:15704, 184442:15804,
    184492:15224, 184502:19304, 184533:15404, 184572:19109, 184622:16304,
}
# 7-1 adds Pale Shadow alongside Lyrius, 7-3 dismounts Mot on phase change.
# Neither is a replacement for a second NG+4 boss.
_LINKED = {184583, 184603}


def _previous(cat, index, slot):
    prior = cat.q[index,5]["Monsters"]
    if index == 20063:
        source = world_rules.finale_actor({"guid": world_rules.KERR}, 5)
    else:
        source = _EARLIER_LEADER.get(slot) or next(m for m in reversed(prior) if m)
        assert source in prior
    return cat.mob[source]


def _power(m):
    return m["Ability"]["AttackPower"] + m["Ability"]["ElementPower"]


def _write(actor, record, name, value):
    row = actor if name in actor else actor["Ability"]
    row[name] = type(row[name])(value)
    record[name] = str(value)


def _damage_gap(defence, previous):
    def passes(d, level):
        ratio = d*(1.15-.001*level) / ((125-.25*level)*level+d+400-level)
        return 1-min(.95, max(.10, ratio))
    return max(passes(defence, lv) / passes(previous, lv) for lv in (75, 100, 120))


def _rescale(actor, record, hp, total):
    ability, old = actor["Ability"], actor["MaxHP"]
    phys = round(total * ability["AttackPower"] / max(1, _power(actor)))
    _write(actor, record, "MaxHP", hp)
    _write(actor, record, "AttackPower", phys)
    _write(actor, record, "ElementPower", total - phys)
    # Recovery uses MaxHP * DecStability. Keep the absolute recovery
    # and relative break threshold, including intentionally absent bars.
    _write(actor, record, "DecStability", round(ability["DecStability"] * old / hp))
    if actor["GroggyResist"]:
        _write(actor, record, "GroggyResist", round(actor["GroggyResist"] * hp / old))


def regular_leader(cat, index, slot, group):
    actor, record = cat.mob[slot], cat.raw[slot]
    if not actor["Resource"].startswith(("Boss/", "LesserBoss/")):
        return False
    base, ability = _previous(cat, index, slot), actor["Ability"]
    # Relative to the actor actually replaced, with smaller increases for
    # repeat spawns, multiple targets, the rescue and the scripted finale.
    if index == 20063:
        life, force, growth, rise = 1.25, 1.12, 1.05, 1.04
    elif index == 20050:
        # Aker has to stay alive during Dainn's attacks. Preserve their ratio.
        life, force, growth, rise = 1.20, 1.06, 1.08, 1.05
    elif index in world_rules.SEALS:
        life, force, growth, rise = 1.12, 1.05, 1.06, 1.05
    elif group > 1:
        life, force, growth, rise = 1.16, 1.08, 1.09, 1.07
    else:
        life, force, growth, rise = 1.25, 1.12, 1.14, 1.10
    old = actor["MaxHP"]
    # For a physical build, a lightly armoured replacement can still
    # die faster despite the HP increase. Bring defence partway toward the
    # old encounter and compensate the remaining gap in life. Leave all
    # elemental weaknesses alone, including the Prowler's fire weakness.
    previous_def = base["Ability"]["DefensePower"]
    if ability["DefensePower"] < previous_def * .90:
        _write(actor, record, "DefensePower", round(previous_def * .90))
    gap = _damage_gap(ability["DefensePower"], previous_def)
    hp = round(max(old * growth, base["MaxHP"] * max(life, 1.10 * gap)))
    total = round(max(_power(actor) * rise, _power(base) * force))
    # 16 of Morgan's 31 damage entries hit at just 12%. Account for
    # his rapid combo and keep the 80% heavy swing under 20k before defence.
    if slot == 184252:
        total = 24800
    _rescale(actor, record, hp, total)
    if actor["Name"] == "Insidious":
        actor["Name"] = record["Name"] = "WindProwler"
    return True


def _rift_leader(cat, index, slot, group):
    actor, record = cat.mob[slot], cat.raw[slot]
    assert actor["Resource"].startswith(("EliteBoss/", "GuildRaid/"))
    old_power = round(_power(actor))
    if slot in _LINKED:
        return old_power
    base = _previous(cat, index, slot)
    if index in world_rules.SEALS:
        life, force = 1.12, 1.05
    elif group > 1:
        life, force = 1.16, 1.08
    else:
        life, force = 1.25, 1.12
    hp = max(actor["MaxHP"], round(life * base["MaxHP"]))
    attack = max(old_power, round(force * _power(base)))
    # Compare incoming physical and elemental damage at three player levels.
    # Tied resistances (including Pale Shadow's five-way tie) stay tied.
    # Grouping by value preserves the ordering of the suggested counters.
    a = actor["Ability"]
    prior = base["Ability"]
    fields = tuple(bosses._RESIST.values())
    actor_values = {k:a[k] for k in fields}
    values = sorted(set(actor_values.values()))
    weak = [k for k in fields if a[k] == values[0]]
    # Where physical is the sole weakness, make up the difference in HP.
    # Keep a visible payoff for bringing the right weapon to Shadow Soldier.
    if weak == ["DefensePower"] and a["DefensePower"] < prior["DefensePower"]:
        cap = max(a["DefensePower"], round(.70 * prior["DefensePower"]))
        hp = max(hp, round(1.10 * base["MaxHP"] * _damage_gap(cap, prior["DefensePower"])))
    last = 0
    for resistance in values:
        keys = [k for k in fields if actor_values[k] == resistance]
        old_resist = max(prior[k] for k in keys)
        counter = len(weak) == 1 and keys == weak
        # An elemental counter may still kill more quickly than it did
        # against a resistant NG+4 enemy. Hold the other channels above it.
        target = (.80 if counter and keys != ["DefensePower"] else 1.10) * base["MaxHP"]
        lo, hi = int(resistance), max(int(resistance), round(old_resist))
        while lo < hi:
            mid = (lo + hi) // 2
            if hp < target * _damage_gap(mid, old_resist):
                lo = mid + 1
            else:
                hi = mid
        # Retain an advantage for the intended counter without artificially
        # raising a different resistance that was already strong enough.
        if len(weak) == 1 and keys != weak:
            lo = max(lo, round(1.25 * a[weak[0]]))
        new = max(last + 1, lo)
        for key in keys:
            if new > a[key]:
                _write(actor, record, key, new)
        last = new
    if hp != actor["MaxHP"] or attack != old_power:
        _rescale(actor, record, hp, attack)
    return old_power


def _campaign_hits(cat, old_powers):
    """Limit spikes on the new actors without changing the shared Rift tables."""
    from collections import defaultdict
    moves = defaultdict(list)
    for row in cat.tables["MonsterAction"]:
        moves[row["Key"]].append(row)
    effects = {e["Name"]:e for e in cat.tables["MonsterAffect"]}

    def add(table, row):
        cat.tables[table].append(row)
        cat.csvs[table].append({k:str(v) for k,v in row.items()})

    for slot, prior in old_powers.items():
        actor = cat.mob[slot]
        total = _power(actor)
        if total <= prior:
            continue
        # Mirror a controller only if a damage entry needs its own rates.
        # Preserve native event names, follow-ups, timing, status buildup,
        # hit windows, and all non-damaging effects.
        source = moves[actor["Name"]]
        key = "Campaign" + str(slot)
        assert source and key not in moves
        stage = 20000 + (slot-184000)//10
        seats = cat.q[stage, 6]["Monsters"][2:]
        growth = .15 if stage in world_rules.SEALS else .20 if any(seats[1:]) else .35
        a = actor["Ability"]
        edits = {}
        for move in source:
            effect = effects.get(move["AffectName"])
            if move["Target"] != 2 or not effect or effect["Type"] != 0:
                continue
            raw = (a["AttackPower"] * effect["AttackRate"] +
                   a["ElementPower"] * effect["ElementRate"]) / 10000
            if raw <= 0:
                continue
            old_hit = raw * prior / total
            # Attack chains can overlap in small rooms. Give low-power
            # strikes more headroom than leaps, finishers and repeat damage.
            # The headroom tapers to zero for strikes at 27,000 or above.
            headroom = max(0, min(old_hit * growth, 3200, .18 * (27000 - old_hit)))
            ceiling = old_hit + headroom
            if move["NumDot"] > 1 or effect["NumDot"] > 1:
                ceiling = min(ceiling, old_hit * 1.03)
            # Apply the strictest limit if one effect is shared by two moves.
            if raw > ceiling:
                edits[effect["Name"]] = min(edits.get(effect["Name"], 1), ceiling / raw)
        if not edits:
            continue
        actor["Name"] = cat.raw[slot]["Name"] = key
        for name, factor in edits.items():
            e = dict(effects[name], Name=key+"_"+name)
            for field in ("AttackRate", "ElementRate"):
                if e[field]:
                    e[field] = max(1, round(e[field]*factor))
            add("MonsterAffect", e)
        for move in source:
            new = dict(move, Key=key)
            if move["AffectName"] in edits:
                new["AffectName"] = key+"_"+move["AffectName"]
            add("MonsterAction", new)


def apply(tables, csvs, *, balance_rifts=False):
    cat = world.Catalog(tables, csvs)
    wind_actions(tables, csvs)
    wind_actions(tables, csvs, "Insidious", "WindProwler", "ProwlerWind_")
    regular = 0
    rift_powers = {}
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
                    hp,power=patrol_stats(cat,qi,model)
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
                    if regular_leader(cat, qi, slot, len(leaders)):
                        regular += 1
                    elif balance_rifts:
                        rift_powers[slot] = _rift_leader(cat, qi, slot, len(leaders))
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
    regular += regular_leader(cat, 20063, world_rules.campaign_id(20063,4), 1)
    assert regular == 55
    if balance_rifts:
        assert len(rift_powers) == 48 and _LINKED <= rift_powers.keys()
        _campaign_hits(cat, rift_powers)
    # Finale retains the scripted story encounter and its original UIDs.
    for seat,model in enumerate(world.ROSTER[-1][:3]):
        slot=world_rules.campaign_id(20063,seat)
        actor,record=cat.mob[slot],cat.raw[slot]
        hp,total=patrol_stats(cat,20063,model)
        stats=actor["Ability"]
        phys=round(total*stats["AttackPower"]/max(1,stats["AttackPower"]+stats["ElementPower"]))
        actor["MaxHP"]=hp
        stats.update(AttackPower=float(phys),ElementPower=float(total-phys))
        record.update(MaxHP=str(hp),AttackPower=str(phys),ElementPower=str(total-phys))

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
