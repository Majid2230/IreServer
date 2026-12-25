"""Late Rift stat pass. Run after campaign copies and all earlier Rift passes."""
from . import balance76, rift_pressure

# Physical, Fire, Wind, Lightning, Night. The first weakness and the HUD stay
# consistent. Secondary elements give split weapons another way into a fight.
# The three groups of companions share a physical route. The Throne also has
# opposing Night and Lightning openings. Never impose a mid-fight gear change.
DEFENSE = {
    # IV
    181000: (33200, 19400, 48600, 47500, 28300),  # Neris
    181001: (48800, 49200, 25000, 50100, 20000),  # Torv
    181002: (50100, 48200, 50200, 20500, 24800),  # Breakwater
    183511: (31500, 24400, 23000, 54200, 23800),  # Dainn
    181003: (22600, 27200, 52900, 51000, 30400),  # Vey
    183512: (53500, 21800, 52100, 54600, 31000),  # Bloodwed
    181004: (52000, 21600, 23200, 51700, 25000),  # Bell
    183510: (32900, 55000, 22200, 53300, 55000),  # Klaus
    183505: (28000, 53200, 20500, 54000, 54600),  # Rifthound
    183506: (27800, 20100, 53300, 53600, 54500),  # Soldier
    183507: (28000, 54100, 53200, 20500, 53800),  # Faint
    # V
    181005: (53400, 23800, 22600, 54300, 54600),  # Serit
    181006: (55100, 25400, 25100, 57000, 22800),  # Orren
    181007: (57300, 56400, 24100, 55200, 24500),  # Crucible
    181008: (24200, 25400, 57100, 56700, 25900),  # Bride
    181009: (57800, 54600, 59100, 23900, 24800),  # Ashmouth
    183531: (58000, 59800, 24100, 59100, 25400),  # Klaus
    183527: (59800, 25400, 24200, 59200, 59900),  # Gatekeeper
    183525: (31400, 53200, 57400, 59200, 23700),  # Lyrius
    183526: (31500, 23800, 56800, 59000, 51000),  # Dust
    183591: (31000, 23300, 55800, 58200, 49600),  # Pale
    183513: (59200, 58400, 25900, 24000, 26100),  # Kerr
    183532: (27800, 35840, 37900, 38300, 24300),  # Morgan
    183592: (27800, 24276, 33500, 34000, 31696),  # Sword
    183593: (27800, 24276, 34000, 33500, 31696),  # Polearm
    # VI
    181010: (59700, 60900, 57100, 25100, 26300),  # Ophir
    181011: (61500, 24500, 32800, 63000, 31300),  # Comet
    181012: (29909, 54900, 55200, 36600, 24760),  # Crown
    181018: (29909, 55200, 54900, 24760, 36600),  # Veil
    181013: (25900, 30400, 60000, 61400, 37900),  # Astronomer
    183545: (63800, 62100, 31100, 27500, 31400),  # Vidar
    183546: (63200, 25400, 64200, 33800, 32800),  # Destroyer
    183547: (27300, 35400, 62100, 62400, 39700),  # Western Shadow
    181014: (65200, 66300, 25000, 64000, 26100),  # Sun
    183590: (23600, 20000, 45100, 66700, 67100),  # Mot, mounted
    183548: (20000, 23600, 61600, 67300, 44600),  # Mot, on foot
}

# Added health is for early solo duels with time to spare. Leave multi-target
# fights alone and keep a break available at the same share of spawned life.
HP_PERCENT = {
    181000: 108, 181001: 108, 181002: 106, 183511: 105,
    181003: 108, 183512: 104, 181004: 106, 183510: 105,
    181005: 105, 181006: 106, 181007: 106, 181008: 108,
    181009: 104, 183531: 102, 183527: 102,
    181010: 105, 181011: 103, 181013: 104, 183545: 107, 183547: 104,
}

STATUS = ('StunResist', 'WeakResist', 'PoisonResist', 'ExplosionResist')
# Poison and Burst deal a share of maximum HP. Single-status gear can keep
# proccing them on every short chain at late levels. Rate-limit buildup via
# the individual target's threshold, never by changing the player's rolls.
# Each tuple gives percentages for Stun, Curse, Poison and Burst.
STANDARD = {4: (107, 115, 118, 119), 5: (111, 123, 128, 131),
            6: (116, 128, 141, 143)}
VULNERABLE = {4: (112, 127, 143, 137), 5: (117, 165, 184, 178),
              6: (123, 192, 232, 222)}
# These foes inherit stronger percentage effects than other opponents.
# Use existing, milder effect rows only on their independent Rift copies.
POISON = {181002: 'Poison2', 183511: 'Poison2', 181007: 'Poison2',
          181008: 'Poison1', 183513: 'Poison1', 183532: 'Poison2',
          183592: 'Poison2', 183593: 'Poison2', 181011: 'Poison2',
          181018: 'Poison1', 181013: 'Poison1'}
BURST = {i:'Explosion2' for i in (181002,183511,183512,181007,181008,181009,
         183513,183525,183591,183532,183592,183593,181011,181018,181013)}

def scale(n, percent):
    return (n * percent + 50) // 100

def changes(idx, depth, row):
    defenses = DEFENSE[idx]
    old = [int(row[key]) for key in rift_pressure.DEFENCES]
    if defenses.index(min(defenses)) != old.index(min(old)):
        raise ValueError(('Rift counter changed', idx))
    out = dict(zip(rift_pressure.DEFENCES, defenses))
    low = min(int(row[k]) for k in STATUS)
    for j, key in enumerate(STATUS):
        value = int(row[key])
        table = VULNERABLE if value == low else STANDARD
        threshold = scale(value, table[depth][j])
        # The longest curse windows and strongest poison builds bypassed
        # too much of the fight. These are still the easiest effects to land.
        if key == 'WeakResist' and idx in (183511, 181004, 181007, 181014):
            threshold = scale(threshold, 140)
        if key == 'PoisonResist' and idx in (181008, 183531, 183513, 183545):
            threshold = scale(threshold, 117)
        out[key] = threshold
    if idx in POISON:
        out['PoisonAffect'] = POISON[idx]
    if idx in BURST:
        out['ExplosionAffect'] = BURST[idx]
    if idx in HP_PERCENT:
        hp = int(row['MaxHP'])
        out['MaxHP'] = scale(hp, HP_PERCENT[idx])
        out['GroggyResist'] = round(int(row['GroggyResist']) * out['MaxHP'] / hp)
    # Retain the native white-meter drain rate and the custom recovery grace.
    # Keep the Throne, companion fights and Mot's two stages at their current
    # poise. A stagger must still land before a partner's next attack.
    if idx in HP_PERCENT or idx in (183513,183546,181014):
        out['Stability'] = scale(int(row['Stability']), 103 + depth - 4)
        if idx in balance76.RECOVERY:
            hp = out.get('MaxHP', int(row['MaxHP']))
            out['DecStability'] = max(1,round(out['Stability'] * balance76.RECOVERY[idx] * 10000 / hp))
        elif 'MaxHP' in out:
            out['DecStability'] = max(1,round(int(row['DecStability']) * int(row['MaxHP']) / out['MaxHP']))
    return out

def apply(tables, csvs):
    unity = {m['Index']:m for m in tables['Monster']}
    rows = {int(m['Index']):m for m in csvs['Monster']}
    effects = {r['Name'] for r in tables['MonsterAffect']}
    schedule = list(rift_pressure.schedule())
    if len(schedule) != len(DEFENSE) or {i for _,i,_ in schedule} != DEFENSE.keys():
        raise ValueError('Room list changed, review the late Rift stats')
    for card, idx, depth in schedule:
        row, actor = rows[idx], unity[idx]
        for key, value in changes(idx, depth, row).items():
            dest = actor if key in actor else actor['Ability']
            if str(dest[key]) != row[key] and float(dest[key]) != float(row[key]):
                raise ValueError((card, idx, key, dest[key], row[key]))
            if key.endswith('Affect') and value not in effects:
                raise ValueError(('Missing Rift effect', idx, value))
            dest[key] = type(dest[key])(value)
            row[key] = str(value)
