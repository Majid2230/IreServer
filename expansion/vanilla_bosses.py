"""Optional stock-client battle choreography for supplied Ire 2.5.1 assets.

Call apply(tables, csvs) after bosses, rifts and world. Feed the original
MonsterAction and MonsterAffect from gamedata.10birds to both inputs and
serialize them back beside the normal Monster and localization changes.
The default is for a stock player. Pass managed=True when BossDance is
present to keep its authored arena warnings, suppress duplicate floor
pulses and retain the edition's own combat hints.

The stock engine resolves Monster.Name -> MonsterAction.Key, then looks up
the exact Name from an animation event. A move may request a Floor action
at its ending position. DotAction starts immediately and calls Destroy on
its final tick. A one-tick, no-target, harmless first Floor therefore makes
a timed beacon. Its own NextAction lays one blockable pulse at that point.
The supplied animation and tree determine which moves an actor attempts.
New travel paths are projectile movement, not custom skeletal animation.
No changes to the APK, OBB, old monsters, saved progress, or loot logic.
"""
from typing import NamedTuple

from . import bosses


class Pattern(NamedTuple):
    # Event suffixes at which the boss can leave a mark. Only names actually
    # emitted by the supplied controller, excluding encounter and death states.
    events: tuple
    anchor: str
    warning: str
    delay: float
    rate: int
    clue: str


# A marker particle with no autonomous destructor disappears at the exact
# handoff to its burst. Each burst has the game's normal particle cleanup.
_FX = {
    "spark": ("Fireball_02_Lightning", "FireExplosion_02_Lightning"),
    "ember": ("Fireball_02", "FireExplosion_02"),
    "venom": ("Goupa_Poison_01", "Drum_Explosion_Poison"),
    "star": ("Morgan_Skill5_Light_01", "Morgan_Skill5_Explosion_01"),
    "ash": ("Fireball_02", "Golem_Ground_Explosion_02"),
}

_PATTERNS = (
    # Drowned City
    Pattern(("Attack_01_3", "Skill_06_2"), "Projectile", "star", 2., 1900,
            "She brought the drowned home by lantern. Keep moving when a light comes to rest."),
    Pattern(("Skill_03_1", "Attack_01_3"), "WeaponCol_Blaze", "spark", 1.875, 1900,
            "Three knocks on the hull. Leave the last spark behind as you dodge the volley."),
    Pattern(("Attack_02_3", "Skill_05_1"), "Projectile", "star", 1.75, 1700,
            "All that remains of the harbor guard. The first lights run ahead of the last."),
    Pattern(("Skill_01_DropPoison", "Skill_04_Left"), "WeaponCol_L", "venom", 1.875, 1850,
            "Vey walks the old riverbed backwards. Lure the green light away from the bank."),
    Pattern(("Attack_02_2", "Skill_03_Fin"), "WeaponCol_01_2", "venom", 2.25, 1600,
            "Who still pulls the rope beneath the sea? Wait for the fourth chime before returning."),
    # Last Foundry
    Pattern(("Shot2", "Skill2"), "WeaponCol_Spout", "ember", 1.625, 1950,
            "Her mark once freed a prisoner. Cross the first blade and watch the returning fire."),
    Pattern(("Skill_04_Hit",), "WeaponCol_Blaze", "spark", 1.75, 1450,
            "Orren lost count of his apprentices. He still lays out three places at the anvil."),
    Pattern(("Attack_01_3", "Skill_05_3", "Skill_05_8"), "Projectile", "ash", 1.625, 1650,
            "A thousand helms went into that shell. Break left or right before the slow lights catch up."),
    Pattern(("Skill_02_1_Hit", "Attack_02_3"), "WeaponCol_Skill3_Shot", "ember", 2., 1650,
            "A bridal train of sparks follows her. Keep clear of where the procession stops."),
    Pattern(("Attack_01_2", "Skill_02_2"), "WeaponCol_RightLeg", "ash", 1.75, 2050,
            "It breathes through the broken chimneys. Its last breath follows you beyond the roar."),
    # Vanished Sun
    Pattern(("Attack_02_3", "Skill_01", "Skill_06_2"), "Projectile", "star", 1.375, 2150,
            "Ophir hunts by the shadows of the living. Flee the still lights before they wake."),
    Pattern(("Shot1", "Skill4_Tackle"), "WeaponCol_Spout", "spark", 1.625, 1850,
            "A falling star followed the king home. Cross its path before the light returns."),
    Pattern(("Skill_03_1", "Attack_01_2", "Skill_04_Hit"), "WeaponCol_Blaze", "spark", 1.5, 1600,
            "The realm still kneels. Leave the scorched ground before the crown falls."),
    Pattern(("Attack_01_3", "Skill_03_Hit"), "WeaponCol_Skill_03", "venom", 1.5, 1900,
            "She maps the stars that never rose. The second star changes course as you run."),
    Pattern(("Shot2", "Skill1", "Skill4_Tackle"), "WeaponCol_Spout", "ember", 1.375, 2000,
            "It is always noon at the end of the world. The second blade casts a burning shadow."),
    # World bosses have three movements, one for each band of five grades.
    Pattern(("Attack_02_2", "Skill_02_2"), "WeaponCol_LeftLeg", "star", 2., 1600,
            "It scrapes the names from drowned headstones. Cut across the white wake."),
    Pattern(("Attack_01_1", "Skill_03_1_Hit"), "WeaponCol_Attack1", "ember", 2.125, 1650,
            "The foundry calls its children home. Let the sparks settle before you turn back."),
    Pattern(("Attack_01_4", "Skill_03_Hit"), "WeaponCol_Skill_03", "venom", 1.875, 1550,
            "A bell rings for a sun no one can see. Leave a clear road between each pair of lights."),
)

_EARLY = (
    "An empty boat has come ashore. Step away when its lantern comes to rest.",
    "The bell answers from below the tide. Watch for the spark at the end of his swing.",
    "A ferryman has paid your fare with a dead king’s tooth. Slip between the lights.",
)


def _roster():
    for i, enc in enumerate(bosses.RIFTS):
        yield 181000 + i, enc, i, 0
    # Veil uses the Munin skeleton and its matching native action event
    # names. BossArt uses the actor index to select her own combat behavior.
    yield bosses.VEIL, bosses.VEIL_SPEC, 13, 0
    for slot, enc in enumerate(bosses.WORLDS):
        for grade in range(1, 16):
            yield bosses.world(slot, grade)[0], enc, 15 + slot, (grade - 1) // 5
    for i in range(3):
        yield 182000 + i, bosses.RIFTS[i], i, -1


def _key(i, band):
    return "Tide%02d%s" % (i, ("A", "B", "C", "Prelude")[band])


def _power(i):
    # Use the highest grade for each world so a new five-grade movement
    # never lowers its attack. Prelude actors use a much smaller stat block.
    world = i >= len(bosses.RIFTS)
    enc = (bosses.RIFTS + bosses.WORLDS)[i]
    stats = bosses._stats(enc, 14 if world else i, 188 if world else 173 + 2 * i, world)
    return stats['AttackPower'], stats['ElementPower']


def _score(source, prototype, effects, i, band, managed):
    """Build one action list using only the original rig's own dummies."""
    p = _PATTERNS[i]
    key = _key(i, band)
    data = [dict(a, Key=key) for a in source]
    rows = {a['Name'].split("_001_")[-1]: a for a in data}
    if len(rows) != len(data) or not rows:
        raise ValueError("Missing or ambiguous action group: " + key)
    early = band < 0
    pace = max(0, band)
    delay = 2.5 if early else p.delay - .125 * pace
    rate = 950 if early else p.rate + 100 * pace
    fx, burst = _FX[p.warning]
    damage = []
    physical, elemental = _power(i)
    power = physical + elemental
    # Raw before resistance, phase buffs and criticals. A stock pulse is
    # a secondary threat, with no stagger or buildup to trap a dodging hero.
    rate = min(rate, 2700 * 10000 // power) if not early else rate

    def low_hit(suffix, amount):
        # Keep familiar i-frames, guard and contact handling. Added hits
        # never stun, inflict ailments, break stability or apply damage over time.
        name = key + suffix
        damage.append(dict(prototype, Name=name, AttackRate=amount, ElementRate=amount,
                           AbnormalRate=0, Force=0, NormalAttackLevel=1, GuardAttackLevel=1,
                           Hitanistep=0, Defensible=1, Parryable=0, Fatal=0))
        return name

    def seek(event, bone, speed, reach, turn, amount):
        # Only PlayAction events. StartBodyAction needs its matching End.
        # A larger Angle turns more slowly in the stock HommingAction.
        a = rows[event]
        if a["Type"] != 12 or a["Target"] != 2:
            raise ValueError("Expected an independent hit event: " + event)
        a.update(Type=3, ProjectileName=bone, Speed=float(speed), Distance=float(reach),
                 Angle=turn, HoldTime=0., NumDot=1, Stick=0., Aim=0, EffectName=fx,
                 AffectName=low_hit(event, min(amount, (2100 if i == 4 else 5200) * 10000 // power)))

    if i in (0, 10):
        # A brief fading ring followed by a fast lantern or a tight dark hook.
        rows["Skill_05"].update(HoldTime=5. if early else 9. if i == 0 else 8.,
                                NumDot=4 if early else 9 if i == 0 else 10)
        seek("Skill_06_2", "Projectile", 7 if early else 11 if i == 0 else 9,
             11 if early else 21, 32 if early else 24 if i == 0 else 11, 950 if early else 2600)
    elif i in (1, 6, 12):
        # Change the landing order of the twelve outward arcs. The thirteenth
        # projectile remains aimed by its stock routine and never turns in air.
        curves = {
            1: ((7, 18), (10, 24), (13, 33), (16, 39)),
            6: ((14, 36), (7, 20), (11, 29)),
            12: ((16, 18), (14, 25), (11, 32), (7, 39)),
        }[i]
        for n in range(1, 13):
            reach, angle = curves[((n - 1) // 2) % len(curves)]
            rows["Skill_06_" + str(n)].update(Distance=float(reach), Angle=angle)
        rows["Skill_04"].update(Speed=11. if early else {1: 18., 6: 13., 12: 21.}[i],
                                Distance=16. if early else 24., Angle={1: 26, 6: 16, 12: 33}[i])
        # Modest reduction to the number of hits on the large self-centered zone.
        for event in ("Skill_05_floor", "Skill_05_floor2"):
            rows[event].update(HoldTime=2.5, NumDot=3 if early else 4)
    elif i in (2, 7):
        # Nine simultaneous launch points form two gates or three waves.
        speeds = (6, 6, 6, 7, 7, 7, 8, 8, 8) if early else (
            (12, 6, 12, 6, 12, 6, 12, 6, 9) if i == 2 else (5, 8, 11, 5, 8, 11, 5, 8, 11))
        for n, speed in enumerate(speeds, 1):
            rows["Skill_05_" + str(n)].update(Speed=float(speed), Distance=16. if early else 24.,
                                             Angle=35 if early else 18 + 5 * (n % 3))
        # Even the dormant sockets on this controller respect the lifetime
        # budget in case an alternate client emits their animation events.
        for n in range(10, 17):
            rows["Skill_05_" + str(n)].update(Distance=16. if early else 22.)
        # Avoid carrying the stock's forty-second repeaters into a long solo fight.
        for a in data:
            if a["Type"] == 10 and a["Target"] == 2:
                a.update(HoldTime=4. if early else 6. if i == 2 else 8., NumDot=3 if early else 6 if i == 2 else 8)
    elif i == 3:
        seek("Skill_01_DropPoison", "Projectile", 7, 16, 20, 1300)
        seek("Skill_02_DropPoison", "Projectile", 10, 15, 28, 950)
    elif i == 4:
        # Four contacts become four spaced, low-force chimes.
        seek("Skill_01", "WeaponCol_01_2", 7, 14, 35, 1050)
    elif i in (5, 11, 14):
        # One blade flies straight while its counterpart sweeps back. Use
        # the shipped Tachi names. The old Elite_ aliases do not resolve.
        speeds, chase, angle = {5: ((23, 13), 2, 19), 11: ((16, 28), 1, 29),
                                14: ((19, 14), 2, 12)}[i]
        for n, speed in enumerate(speeds, 1):
            rows["Shot" + str(n)].update(Type=3 if n == chase else 1, Speed=float(speed),
                                         Distance=16. if n == chase else 11., Angle=angle if n == chase else 0,
                                         EffectName='EasternAdvocate_Tachi_Shot_0' + str(n))
        rows["Spout"].update(Speed=22. if i == 5 else 25. if i == 11 else 18., Distance=25., Angle=24, EffectName=fx)
        rows['Spout_Hit'].update(EffectName='EasternAdvocate_Tachi_Tornado_01')
    elif i in (8, 16):
        # One lance snapshots the target, one continues correcting its course.
        for n in (2, 3):
            chase = n == (2 if i == 8 else 3)
            rows["Skill_0%d_1" % n].update(Type=3 if chase else 1,
                                           Angle=27 - 4 * pace if chase else 0, Aim=int(not chase),
                                           Distance=17. + pace, Speed=float((14 if chase else 22) + pace * 2))
    elif i in (9, 15):
        rows["Skill_01"].update(HoldTime=3. if i == 9 else 4., NumDot=3 if i == 9 else 3 + pace)
        seek("Skill_02_2", p.anchor, 13 if i == 9 else 9 + pace * 2,
             20 if i == 9 else 16 + pace * 2, 22 if i == 9 else 28 - pace * 5, 2100)
    elif i in (13, 17):
        for event in ("Skill_03_1", "Skill_03_2", "Attack_02_4"):
            follow = event == ("Skill_03_2" if i == 13 else "Skill_03_1")
            rows[event].update(Type=3 if follow else 1, Distance=14. + pace if follow else 10.,
                               Speed=float((12 if follow else 21) + pace * 2), Angle=26 - 4 * pace if follow else 0)
    else:
        raise ValueError("Unsupported choreography")

    # Stock ranged contacts assumed short, often straight trajectories.
    # Spend less of a hit on each member of a volley. Do not import the
    # old 98,010-force knockdown onto a newly curving projectile. Leave
    # melee, party status, invulnerability and encounter events alone.
    distinct = {}
    for action in data:
        secondary = action['Name'] == 'Vidar_Boss_001_Skill_06_Explosion'
        if action['Type'] not in (1, 2, 3) and not secondary:
            continue
        source_hit = effects.get(action['AffectName'])
        if source_hit is None:  # Newly created no-stagger projectile.
            continue
        if source_hit['Type'] != 0 or source_hit['NumDot'] != 1:
            raise ValueError("Unexpected projectile affect: " + source_hit['Name'])
        if secondary or action['Type'] == 2:
            budget = 2100 if secondary else 1750
        elif i in (2, 7):
            budget = 1350
        elif action['Name'].endswith('_Spout'):
            budget = 6900
        else:
            budget = 5100 if action['Type'] == 3 else 5900
        raw = physical * source_hit['AttackRate'] + elemental * source_hit['ElementRate']
        if not raw:
            continue
        scale = min(1., budget * 10000 / raw, .5 if early else 1.)
        revised = dict(source_hit,
                       AttackRate=int(source_hit['AttackRate'] * scale),
                       ElementRate=int(source_hit['ElementRate'] * scale),
                       AbnormalRate=min(900, int(source_hit['AbnormalRate'] * scale)),
                       NormalAttackLevel=min(source_hit['NormalAttackLevel'], 3),
                       GuardAttackLevel=min(source_hit['GuardAttackLevel'], 3),
                       Force=min(source_hit['Force'], 90 if budget > 3000 else 0),
                       Hitanistep=min(source_hit['Hitanistep'], 1 if budget > 3000 else 0),
                       Defensible=1)
        signature = tuple(sorted((k, v) for k, v in revised.items() if k != "Name"))
        if signature not in distinct:
            distinct[signature] = key + "_Arc" + str(len(distinct))
            damage.append(dict(revised, Name=distinct[signature]))
        action['AffectName'] = distinct[signature]

    if managed:
        return data, damage

    # Avoid redirecting any stock chain. Hook its final _Hit if necessary.
    for event in p.events[:1] if early else p.events:
        row = rows[event]
        if row["NextAction"]:
            raise ValueError("Conflicting action exit: " + row["Name"])
        row["NextAction"] = key + "_Mark"
    floor = dict(Key=key, Name=key + "_Mark", ProjectileName=p.anchor, Target=0,
                 Type=10, Angle=0, Distance=0., Speed=0., HoldTime=delay, NumDot=1,
                 Aim=0, Stick=0., NextAction=key + "_Break", EffectName=fx, AffectName="")
    data.extend([floor, dict(floor, Name=key + "_Break", Target=2, HoldTime=0., NextAction="",
                             EffectName=burst, AffectName=low_hit("_Pulse", rate))])
    return data, damage

def _csv(row):
    return {k: str(int(v)) if k in ('Speed', 'Stick', 'OptimalDistance') else str(v)
            for k, v in row.items()}


def apply(tables, csvs, *, managed=False):
    """Append battle assets and select their keys on the new actors only.

    Run on unmodified combat tables. Requiring the sixty-one roster rows catches
    build-order mistakes. The three early encounters are optional as a group.
    """
    mm, db = ({int(v['Index']): v for v in source['Monster']} for source in (tables, csvs))
    affected = {182000, 182001, 182002}
    early = bool(affected & (mm.keys() | db.keys()))
    source = {}
    for row in tables['MonsterAction']:
        source.setdefault(row['Key'], []).append(row)
    affects = {a['Name']: a for a in tables['MonsterAffect']}
    # Same guard reaction and damage class as the stock low-force floor light.
    hit = affects['Morgan_Boss_001_Attack_01_1_Light']
    if hit['Type'] or hit['NumDot'] != 1 or hit['HoldTime']:
        raise ValueError("Incompatible pulse prototype")
    actions, damage, names, fixes = [], [], {}, {}
    seen = set()
    for ident, enc, i, band in _roster():
        if band == -1 and not early:
            continue
        model = mm[enc.model]
        actor = mm[ident]
        if any(a['Name'] != model['Name'] or a['Resource'] != model['Resource']
               for a in (actor, db[ident])):
            raise ValueError("Unexpected rig or existing choreography on %d" % ident)
        key = _key(i, band)
        names[ident] = key
        if key in seen:
            continue
        seen.add(key)
        group, effects = _score(source[model['Name']], hit, affects, i, band, managed)
        actions.extend(group)
        damage.extend(effects)
        if managed:
            continue
        if band == -1:
            from .rifts import EARLY
            fixes[EARLY[i][1]] = _EARLY[i]
        else:
            fixes[enc.clue] = _PATTERNS[i].clue

    for data in tables, csvs:
        if seen.intersection(a['Key'] for a in data['MonsterAction']):
            raise ValueError("Stock action group collision")
        if set(a['Name'] for a in damage).intersection(a['Name'] for a in data['MonsterAffect']):
            raise ValueError("Stock affect collision")

    all_effects = set(affects) | {a['Name'] for a in damage}
    if len(all_effects) != len(affects) + len(damage):
        raise ValueError("Ambiguous affect name")
    lookup = {(a['Key'], a['Name']): a for a in actions}
    if len(lookup) != len(actions):
        raise ValueError("Ambiguous action name")
    for a in actions:
        if a['AffectName'] and a['AffectName'] not in all_effects:
            raise ValueError("Unknown affect " + a['AffectName'])
        chain = set()
        while a['NextAction']:
            a = lookup[a['Key'], a['NextAction']]
            if a['Type'] != 10 or a['Name'] in chain:
                raise ValueError("Invalid floor chain")
            chain.add(a['Name'])

    for ident, key in names.items():
        mm[ident]['Name'] = db[ident]['Name'] = key
    for table, rows in (('MonsterAction', actions), ('MonsterAffect', damage)):
        tables[table].extend(rows)
        csvs[table].extend(_csv(r) for r in rows)
    if managed:
        return
    for data in tables, csvs:
        for row in data.get('Localize_EN', ()):
            for field in ('Contents', 'Tooltip'):
                text = row.get(field)
                if text:
                    for old, new in fixes.items():
                        if old in text:
                            row[field] = text.replace(old, new)
                            break

