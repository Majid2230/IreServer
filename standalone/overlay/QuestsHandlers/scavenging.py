"""Solo petrified merchants. No original server probability table survives."""
from random import Random

# Independent of the sequence that assigns enemy rewards and companions.
_rng = Random()


def resources(level):
    """Grade D through S+ in the six campaign cycles. Use the middle shard of each grade."""
    if not 1 <= level <= 6:
        raise ValueError("Invalid campaign cycle")
    tier = level - 1
    return 96500 + tier, 97002 + 5 * tier, 97102 + 5 * tier


def pickup(level, stage_item):
    """One roll only at the creation of an equipment-bearing chest."""
    ore, weapon, armor = resources(level)
    roll = _rng.randrange(100)
    if roll < 5:
        return stage_item
    if roll < 30:
        return ore
    return weapon if roll < 65 else armor
