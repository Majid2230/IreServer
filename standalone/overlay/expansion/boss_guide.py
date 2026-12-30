"""Complete the two native ATK slots after the final combat tables are built."""
from . import bosses, rifts, world
from .bridge_guide import PHYSICAL


def attack_names(existing, actor):
    # Never replace a two-target hint (the Empty Throne uses both slots).
    if len(existing) == 2:
        return existing
    suggested, _ = bosses.counters(actor)
    if len(suggested) == 1 and existing != ['NOBODYKNOWS']:
        return existing
    if existing != ['NOBODYKNOWS'] and not existing[0].endswith('ABNORMAL'):
        # Keep the stage's element, which can account for enemies on the way.
        return existing + suggested[1:]
    # Some cards previously named only a status. Avoid implying a physical
    # weakness when all damage channels tie, e.g. Lyrius in Deeper.
    stats = actor['Ability']
    if len({stats[field] for field in bosses._RESIST.values()}) == 1:
        return suggested[1:] or existing
    if suggested[0] == 'ATTACKPOWER':
        suggested[0] = PHYSICAL
    return suggested


def bake(tables, csvs):
    cat = world.Catalog(tables, csvs)
    cards = {r['Index'] for r in tables['Crack']}
    for key, quest in cat.q.items():
        kind = cat.qcsv[key]['QuestType']
        if kind == 'TimeSpaceCrack':
            if key[0] not in cards:
                continue
        elif kind not in ('WorldBoss', 'Normal', 'Dungeon') or not quest['Boss']:
            continue
        actor = cat.mob[quest['Boss']]
        if kind == 'TimeSpaceCrack' and rifts.scene_id(key[0]) == key[0]:
            # Native Rift cards reuse a species ID across depths. Resolve the
            # primary spawn by resource and level, as in _build_boss_spawn_data.
            resource = cat.mob[quest['Monsters'][0]]['Resource']
            actor, = (m for i, m in cat.mob.items() if m['Resource'] == resource
                      and m['Level'] == quest['RecommendLevel'] and not 181000 <= i < 183000)
        names = attack_names(quest['RecommendAttack'], actor)
        if not 1 <= len(names) <= 2 or not set(names) <= cat.keys or 'NOBODYKNOWS' in names:
            raise ValueError(('Invalid pre-fight recommendation', key, names))
        quest['RecommendAttack'] = names
        cat.qcsv[key]['RecommendAttack'] = ','.join(names)
