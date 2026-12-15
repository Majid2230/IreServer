"""Final endurance pass for the expanded solo campaign.

Only tune generated opponents. Aggression, tells and counters belong to the
encounter, and the same opponent must take the same damage in every loadout.
"""
from . import bosses, bridge_floors, returns, rift_forge, rifts, world


# Percent added to total life in display order. Wearers of a full Legendary
# kit gain ~17% direct damage at max Codex and Aid when going from 60 to 100%
# skill power. Mythical adds a second status, then Chaos adds a second element.
# The pack, Lyrius + Dust, Morgan and Mot already have extra bodies. Budget
# them as whole rooms. The Throne's two wardens split ONE encounter's budget.
_RIFT = {
    4: (15, 17, 19, 20, 21, 23, 24, 8, 26),
    5: (30, 32, 34, 36, 38, 40, 42, 12, 46, 4),
    6: (54, 59, 64, 69, 73, 77, 81, 86, 36),
}


def schedule():
    """Yield each live actor exactly once, including partners and summons."""
    by_card = {rifts.index(d, p): pct for d, order in returns.ORDER.items()
               for p, pct in zip(order, _RIFT[d], strict=True)}
    for card, actor, _ in rift_forge.curve():
        if card in by_card:
            yield actor, by_card[card]

    # Three fifteen-grade routes. Early statues can be unlocked before NG+5.
    # Continue smoothly across the grade 5/6 and 10/11 material boundaries.
    for slot in range(3):
        for grade in range(1, 16):
            yield bosses.world(slot, grade)[0], 8 + 5 * (grade - 1)

    # Only the high-level bounty tail and named NG+5 checkpoints. Never
    # lengthen the seal waves, the scripted finale ally or the base campaign.
    for grade in range(9, len(world.HUNTS) + 1):
        yield 182900 + grade, min(9, 3 * (grade - 8))
    for stage in world.OATHS:
        roster = world.ROSTER[stage - 1]
        for seat in range(4 if stage == 63 else 2, len(roster)):
            yield world.campaign_id(20000 + stage, seat), 23 + stage // 2

    # The Bridge has short timers. Keep repeated vanguard waves, rivals,
    # fairies and seal stones unchanged. Concentrate the extra time in duels.
    for band in range(3):
        for floor in range(1, 51):
            step = 50 * band + floor - 1
            extra = {'key': 29 + 2 * step // 5, 'siege': 18 + step // 4,
                     'leader': 9 + step // 6, 'pair': 7 + step // 8,
                     'escort': 7 + step // 8}
            for slot, _, role in bridge_floors._foes(band, floor):
                if role in extra:
                    yield 350000 + band * 10000 + floor * 10 + (1, 2, 5, 6)[slot], extra[role]


def apply(tables, csvs, out=None):
    """Write both catalog representations before Unity serialization."""
    actors = {row['Index']: row for row in tables['Monster']}
    export = {int(row['Index']): row for row in csvs['Monster']}
    seen = set()
    for key, pct in schedule():
        if key in seen:
            raise ValueError(f"Duplicate endurance adjustment for {key}")
        seen.add(key)
        actor, row = actors[key], export[key]
        old = actor['MaxHP']
        new = (old * (100 + pct) + 50) // 100
        # Yellow break gain tracks damage. Preserve its share of health,
        # including zero on actors which were never breakable. The native
        # white bar recovers in proportion to HP, so compensate its coefficient
        # instead of erasing the player's pressure between openings.
        values = {
            'MaxHP': new,
            'GroggyResist': round(actor['GroggyResist'] * new / old),
            'DecStability': round(actor['Ability']['DecStability'] * old / new),
        }
        # No Mythical Night or physical drops before Morgan. A physical
        # Mythical hammer is his own prize. Leave Night and Fire best on
        # their respective targets, but also let the available hammers
        # and King's Sword beat the 600s timer. His two knights can still
        # channel the ward. Hitting either interrupts it.
        leader = returns.actor(5, 12)
        if key == leader or key in (guard for _, guard, _ in returns.GUARDS):
            ceiling = 32000 if key == leader else 28300
            for field in bosses._RESIST.values():
                limit = 24800 if field == 'DefensePower' else ceiling
                values[field] = min(limit, int(actor['Ability'][field]))
        for name, value in values.items():
            target = actor if name in actor else actor['Ability']
            if int(row[name]) != target[name]:
                raise ValueError(f"Monster {key} has mismatched {name}")
            target[name] = type(target[name])(value)
            row[name] = str(value)
