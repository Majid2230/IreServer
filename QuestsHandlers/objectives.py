"""Android 2.5.1 quest results and per-run SubQuest bonuses."""
import csv
from functools import lru_cache

from WorldUtilities.postfriend_handler import ACHIEVEMENT_CSV
from .encounters import solo


def quest_rank(row, packet, revives, fallback=0):
    """Use the local clean-clear rule only for modes that report ClearRank."""
    # AchievementMgr.OnEndQuest asks for subject 34 in these four modes.
    # WebController reports damage and potion use, but the original server's
    # rank formula is unavailable. SS (1) is labeled S+ in English.
    recovery = packet.get("recovery_use_count")
    reported_revives = packet.get("revive_use_count", 0)
    if (solo() and row["quest_type"] in ("Normal", "Storyquest", "WorldBoss", "Dungeon")
            and packet.get("isdamage") is False and type(recovery) is int and recovery == 0
            and not revives and type(reported_revives) is int and reported_revives == 0):
        return 1
    # Preserve all existing non-SS results and legacy clear_star inputs.
    flags = packet.get("quest")
    stars = sum(bool(v) for v in flags) if isinstance(flags, list) else 0
    return max(2, 5 - max(0, stars or int(fallback or 0)))


@lru_cache(maxsize=1)
def _subquests():
    # AchievementMgr.InitSubQuest creates grade 1 sets only for single-row
    # objectives. The general achievement catalog omits the Exp reward type.
    with open(ACHIEVEMENT_CSV, encoding="utf-8-sig", newline="") as stream:
        return {
            int(row["Index"]): (int(row["Grade"]), int(row["SubjectCount"]), int(row["RewardAmount"]))
            for row in csv.DictReader(stream)
            if row["Type"] == "SubQuest" and row["RewardType"] == "Exp"
        }


def subquest_ids():
    """IDs excluded by AchievementMgr.Init from the persistent achievement list."""
    return tuple(_subquests())


def subquest_exp(row, packet, reward_exp):
    """Return extra XP only for completed objectives reported for this scene.

    WebController.GetAchievementUpdateData sends the absolute current count.
    AchievementSet.AddValue caps it at SubjectCount. The quest flags instead
    determine the clear rank. Sum unique rates against the level-adjusted XP
    preview, rounding down once so early low-XP stages retain partial bonuses.
    """
    if not solo() or row.get("quest_type") not in ("Normal", "WorldBoss", "TimeSpaceCrack"):
        return 0
    updates = packet.get("achieve_update_datas")
    if not isinstance(updates, list) or reward_exp <= 0:
        return 0
    valid = _subquests()
    remaining = set(row["subquests"][:3]).intersection(valid)
    rate = 0
    for update in updates:
        if not isinstance(update, dict):
            continue
        index, grade, count = update.get("index"), update.get("grade"), update.get("count")
        if type(index) is not int or type(grade) is not int or type(count) is not int:
            continue
        if index in remaining:
            expected_grade, required, reward = valid[index]
            if grade == expected_grade and count == required:
                remaining.remove(index)
                rate += reward
    # QuestGuide, WorldBossSection and CrackSection display RewardAmount
    # divided by 100 as a percentage (e.g. 2000 is 20%).
    return reward_exp * rate // 10000
