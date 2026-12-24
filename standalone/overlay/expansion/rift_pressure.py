"""Tune only independent Rift IV–VI actors after campaign cloning.

Damage is attack * hit coefficient, not a comparison of the attack columns.
Numbers below target the actors' actual 2.5.1 physical / elemental mix.
"""
from . import returns, rifts, rift_forge

# Final powers for outliers. Keep existing elements. Western's physical-only tackle needs a real physical channel.
POWER = {
    183505: (31000, 0),      # Three simultaneous attackers in this room
    183506: (10750, 21500),
    183507: (11000, 26900),
    183510: (10500, 21000),  # Klaus, IV
    183511: (32500, 15400),  # Dainn
    183512: (33000, 21000),  # Bloodwed has four quarter-power wind hits
    183513: (40900, 8600),
    183525: (8750, 27200),   # Lyrius with Dust / Pale
    183526: (25100, 25100),
    183527: (15100, 30200),
    183531: (11700, 23400),  # Klaus, V
    183532: (55500, 0),      # Morgan's ground hits vs his two knights
    183592: (28500, 0),
    183593: (24100, 0),
    183545: (17700, 36900),
    183546: (14700, 30650),
    183547: (14500, 36300),
    183548: (0, 51000),
    183590: (17900, 44700),
    183591: (24200, 0),
}
# Budget for the entire room, including the 1.2x in EncounterHealth.Spawn.
# Each partner gets the same multiplier. Don't spend the encounter's full
# ten minutes on HP when phase changes, wards and follow-ups cost uptime.
HEALTH = {175305: .82, 175405: .89, 175412: .78, 175505: .94,
          175506: .80, 175507: .86}
DEFENCES = ('DefensePower','FireResist','WindResist','ElectronicResist','DarknessResist')
FIELDS = set(DEFENCES) | {'MaxHP', 'AttackPower', 'ElementPower', 'GroggyResist',
                          'Stability', 'DecStability', 'Force'}

def schedule():
    depths = {rifts.index(d, p): d for d, order in returns.ORDER.items() for p in order}
    for card, idx, _ in rift_forge.curve():
        if card in depths:
            yield card, idx, depths[card]

def changes(card, idx, depth, row):
    read = lambda k: int(row[k])
    out = {}
    step = depth - 4
    native = idx in POWER
    hp = max(1, round(read('MaxHP') * HEALTH.get(card, 1)))
    if native:
        out['AttackPower'], out['ElementPower'] = POWER[idx]
        out['MaxHP'] = hp
        # Yellow break accrues from damage. Keep group shares and zero
        # thresholds, and leave room for at least two breaks in solo duels.
        ratio = read('GroggyResist') / read('MaxHP')
        out['GroggyResist'] = round(hp * ratio * (1.08 if idx in
            (183510,183511,183512,183513,183527,183531,183545,183546,183547) else 1))
    else:
        for key in ('AttackPower', 'ElementPower'):
            out[key] = round(read(key) * 1.005)
    # Preserve elemental ties, weaknesses and already-budgeted timed fights.
    weakest = min(map(read, DEFENCES))
    for key in DEFENCES:
        base = read(key)
        if native:
            extra = .02 if base == weakest else .10 + .02*step
        else:
            extra = 0 if base == weakest or card == 175504 else .025
        if card == 175508:
            # Keep both bodies above the Sun's combined life. Give a real
            # advantage to the counter (physical on foot, fire on horseback)
            # instead of extending the timer or trimming his final health.
            out[key] = 20000 if base==weakest else 23600 if base < 40000 else 59800
        else:
            out[key] = round(base * (1 + extra))
    out['Force'] = round(read('Force') * (1.06 + .03*step))
    out['Stability'] = round(read('Stability') * (1.05 + .025*step))
    if native:
        # White poise starts draining two seconds after contact. The engine
        # measures recovery in units of max health, not max poise.
        out['DecStability'] = max(1,round(out['Stability'] * (.075+.005*step)*10000 / hp))
    return out

def apply(tables, csvs):
    unity = {r['Index']: r for r in tables['Monster']}
    exported = {int(r['Index']): r for r in csvs['Monster']}
    seen = set()
    for card, idx, depth in schedule():
        if idx in seen or (idx >= 183500 and idx not in POWER):
            raise ValueError(('Unexpected Rift actor', card, idx))
        seen.add(idx)
        m, row = unity[idx], exported[idx]
        for key, val in changes(card, idx, depth, row).items():
            dest = m if key in m else m['Ability']
            if dest[key] != int(row[key]):
                raise ValueError((idx, key, dest[key], row[key]))
            dest[key] = type(dest[key])(val)
            row[key] = str(val)
    assert len(seen)==36 and POWER.keys() <= seen
