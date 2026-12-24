"""Build the Bridge guide from the final combat roster, after replacement and tuning."""
from collections import Counter
from .bosses import _ELEMENTS, _RESIST

VARIABLE = 'BRIDGEOPPONENT'
PHYSICAL = 'BRIDGEPHYSICAL'
ELEMENTS = {value: key.upper() for key, value in _ELEMENTS.items() if value >= 0}


def directions(monsters):
    # A Corrupt spawner gets an equipped NPC at entry. Its zero-stat placeholder
    # cannot identify that character's weapon or armour at stage selection.
    if [m['Index'] for m in monsters] == [300000]:
        return [VARIABLE], [VARIABLE]
    attacks, defenses = Counter(), Counter()
    for m in monsters:
        stats = m['Ability']
        weakest = min(_RESIST, key=lambda name: stats[_RESIST[name]])
        attacks[PHYSICAL if weakest == 'Defense' else weakest.upper()+'ELEMENTAL'] += 1
        if stats['AttackPower'] > 0:
            defenses[PHYSICAL] += stats['AttackPower']
        if stats['ElementPower'] > 0:
            defenses[ELEMENTS[m['ElementType']]+'RESIST'] += stats['ElementPower']
    # DespairGuide supports at most two names per line. Fail at build time
    # rather than silently hiding part of a new roster.
    if not (1 <= len(attacks) <= 2 and 1 <= len(defenses) <= 2):
        raise ValueError(('Review Bridge channels', [m['Index'] for m in monsters], attacks, defenses))
    # The original guide's narrow column clips the second resistance if both
    # include the RES suffix. The DEF heading already identifies protection.
    atk = [key for key, _ in attacks.most_common()]
    defense = [key for key, _ in defenses.most_common()]
    if len(defense) == 2:
        defense = [k.removesuffix('RESIST')+'ELEMENTAL' if k.endswith('RESIST') else k for k in defense]
    return atk, defense


def bake(tables, csvs):
    from scripts.local_tables import despair
    roster = {m['Index']: m for m in tables['Monster']}
    labels = {r['Keyword']: r for r in tables['Localize_EN']}
    for key, label in ((VARIABLE, 'Varies'), (PHYSICAL, 'Physical')):
        if key in labels:
            raise ValueError('Bridge guide already applied')
        tables['Localize_EN'].append(dict(Keyword=key, Name=label, Contents='', Tooltip=''))
    server = {(int(q['Index']), int(q['QuestLevel'])): q for q in csvs['Quest']}
    cards = {(q['QuestIndex'], q['QuestLevel']): q for q in tables['Despair']}
    if len(cards) != 250:
        raise ValueError('Review Bridge floor count')
    for quest in tables['Quest']:
        key = quest['Index'], quest['QuestLevel']
        if key not in cards:
            continue
        actors = [roster[i] for i in quest['Monsters'] if i]
        atk, defense = directions(actors)
        for field, values in (('RecommendAttack', atk), ('RecommendDefense', defense)):
            quest[field] = cards[key][field] = values
            server[key][field] = ','.join(values)
    if despair(tables['Quest']) != tables['Despair']:
        raise ValueError('Bridge guides, rewards and quest data must agree')
