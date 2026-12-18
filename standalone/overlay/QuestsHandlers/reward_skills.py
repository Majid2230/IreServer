"""Convert Android 2.5.1 equipment skill points into solo clear bonuses."""
from random import randrange
from typing import NamedTuple


class Bonuses(NamedTuple):
    exp: int
    gold: int
    bone: int = 0
    discovery_bp: int = 0


def _atone(active, kills, points):
    # ComradeController.OnDie and QuestRecorder.AddKillCorrupt record each
    # opponent once. A companion, unknown ID or repeat never earns a roll.
    # Solo campaign starts usually have no corrupts. Old saved starts can.
    if not points or not active or not isinstance(kills, list):
        return 0
    spawned = {entry["comrade_data"]["character_sn"]
               for entry in active.get("start", {}).get("comrade_data", [])
               if entry["spawner_type"] == 3}
    defeated = spawned.intersection(sn for sn in kills if type(sn) is int and sn > 0)
    return sum(points == 100 or randrange(10000) < points * 100 for _ in defeated)


def bonuses(packet, reward_exp, reward_gold, *, world_boss=False, active=None):
    """Return None on impossible client counts. Call before committing a win.

    WebController sends AbilityCalculator.GetSkillPoint totals. PlayerSkill
    26/27/28/29 contribute 30/30/50/100 basis points per point respectively.
    XP and gold each round down against the level-adjusted preview. SubQuest
    XP is independent and never boosts or multiplies equipment bonuses.
    """
    xp = packet.get("add_reward_exp", 0)
    gold = packet.get("add_reward_gold", 0)
    discovery = packet.get("add_reward_item", 0)
    atone = packet.get("add_reward_bone", 0)
    if world_boss:
        # WebController.SuccessWorldboss alone writes 26 into item, 28 into exp.
        xp, discovery = discovery, xp
    if any(type(n) is not int or not 0 <= n <= limit
           for n, limit in ((xp, 200), (gold, 100), (discovery, 100), (atone, 100))):
        return None
    return Bonuses(reward_exp * xp * 30 // 10000, reward_gold * gold * 30 // 10000,
                   _atone(active, packet.get("killedCorrupts"), atone), discovery * 50)


def clear_gold(base, extra, eligible=True):
    """Scale exactly once after level adjustments and equipment rounding."""
    return (2 * base, 2 * extra) if eligible else (base, extra)


def bridge_boss(index):
    # The five ninth-floor player doubles use a placeholder boss ID.
    # The other exceptions to the five-floor cadence are the floor 38 fights.
    floor = index - 270000
    return 1 <= floor <= 50 and (floor % 5 == 0 or floor == 38)
