"""Solo Discovery uses the loot the server actually offered in this encounter."""
from random import choice, randint, randrange

from WorldUtilities.item_handler import item_type_num_for_index


def rewards(chance_bp, loot):
    """One roll per completed encounter, separate from collected pickups.

    The supplied skill specifies a chance of up to three extra drops. The
    original weights are missing, so draw a uniform count and give each
    distinct offered item equal weight on each draw. Use the encounter's
    persisted budget, never item indices or quantities in the result packet.
    """
    if not chance_bp or not loot:
        return []
    pool = [int(key) for key, count in loot.items() if count > 0 and int(key) > 0]
    if not pool or randrange(10000) >= chance_bp:
        return []
    return [dict(inven_sn=0, item_index=index, item_count=1,
                 item_type=item_type_num_for_index(index))
            for index in (choice(pool) for _ in range(randint(1, 3)))]
