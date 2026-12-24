"""Read-only solo journal and first-time boss challenge rewards."""
import os

from . import rift_forge

RECORDS = "boss_marks"


def local():
    return os.environ.get("IRE_SOLO") == "1" and os.environ.get("IRE_EDITION_SOLO") == "1"


def mastery(player, index, request):
    """Called only from an accepted victory inside the normal reward transaction."""
    if not local():
        return []
    entry = player.setdefault(RECORDS, {}).setdefault(str(index), {"wins":0, "badges":0})
    baseline = player.get("exp_cards", {}).get(str(index), 0)
    entry["wins"] = max(entry["wins"], baseline) + 1
    count = request.get("recovery_use_count")
    mask = 1 | (2 if type(count) is int and count == 0 else 0) | (4 if entry["wins"] >= 5 else 0)
    # Do not issue another reward for an already earned mark on later victories.
    fresh = mask & ~entry["badges"]
    entry["badges"] |= mask
    # The Rift victory stack includes first-clear shards. World Bosses keep
    # their original one-time shard. Preserve the badges in either mode.
    if 175000 <= index < 176000:
        fresh &= ~1
    return [v for bit,v in ((1,96200),(2,rift_forge.BREAKS.get(index,97200)),(4,97202)) if bit & fresh]


def request_board(p, packet, now):
    """Read-only journal. Field 4 carries the earned Rift access mask."""
    tap = packet.get("tap", 0)
    if not local() or type(tap) is not int or tap != 0:
        raise ValueError("Invalid journal request")
    stats = {k:(v,0) for k,v in p.get("exp_cards",{}).items()}
    for k,v in p.get(RECORDS,{}).items():
        stats[k]=(v["wins"],v["badges"])
    from Shop_Handler.budget import status
    from .campaign_repair import gates
    return "|".join(["41", "0", status(p),
                     ",".join(f"{k}:{a}:{b}" for k,(a,b) in sorted(stats.items()) if k.isdecimal()),
                     str(gates(p))])
