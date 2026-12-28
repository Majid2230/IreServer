"""Solo player levels, matching client catalog and save conversions."""
from bisect import bisect_right
import json

CAP = 150
LEGACY_CAP = 120
BASE_CAP = 90
CURVE = 26
FIRST = 50
# Level starts from the original Android catalog. Retain the old scale in
# code so a save can be imported without a second install or old bundles.
# The builder checks every entry against the source before altering any XP.
OLD_STARTS = (
    292180, 327189, 366496, 410394, 459189, 513198, 572865, 646735, 728875, 823336,
    931966, 1056890, 1200552, 1365763, 1555756, 1774248, 2025514, 2517120, 3205368,
    4168914, 5421524, 7049917, 9003988, 11348873, 14045490, 17146600, 20712876,
    24814094, 29530494, 34954354, 41191793, 48364847, 56613859, 66100223, 77009542,
    89555258, 103982831, 120574540, 139655006, 161597541, 186831456,
)


def cost(level):
    """XP from this level to the next. Use the original table below 50."""
    if not FIRST <= level < CAP:
        raise ValueError('No extension step for level %s' % level)
    if level >= LEGACY_CAP:
        # Three ten-level bands with exact costs of 8M, 20M and 50M XP.
        band, step = divmod(level - LEGACY_CAP, 10)
        first, increment = ((350000, 100000), (1325000, 150000), (2750000, 500000))[band]
        return first + step * increment
    if level >= BASE_CAP:
        return 90000 + (level - BASE_CAP) * 4000
    # Cubic Hermite interpolation between 49 and 90. The gradients match
    # the last original increase (48->49) and the first new one (90->91).
    span = BASE_CAP - (FIRST - 1)
    x = (level - FIRST + 1) / span
    return round(21234 + (90000 - 21234) * x*x*(3-2*x)
                 + span*x*(1-x)*(1064*(1-x) - 4000*x))


NEW_START_90 = OLD_STARTS[0] + sum(map(cost, range(FIRST, BASE_CAP)))


def active(starts):
    """Historic bakes and unexpanded servers keep their original save format."""
    return len(starts) == CAP and starts[BASE_CAP - 1] == NEW_START_90


def migrate(player, starts):
    """Convert exactly once on access. The caller commits the entire packet."""
    if not active(starts) or player.get("xp_curve") == CURVE:
        return False
    if player.get("xp_curve", 0) > CURVE or "xp_legacy" in player:
        raise ValueError("Unknown XP curve or existing migration backup")
    xp = player.get("character_exp", 0)
    if type(xp) is not int or xp < 0:
        raise ValueError("Invalid saved XP")
    previous_level = player.get("character_level")
    if xp < OLD_STARTS[0]:
        target = xp
    elif xp < OLD_STARTS[-1]:
        i = bisect_right(OLD_STARTS, xp) - 1
        old_width = OLD_STARTS[i+1] - OLD_STARTS[i]
        j = FIRST - 1 + i
        new_width = starts[j+1] - starts[j]
        # Round down to an attainable XP tick. Never promote on conversion.
        target = starts[j] + (xp - OLD_STARTS[i]) * new_width // old_width
    else:
        # 90..120 have the same widths as editions 24/25. A pre-24
        # character capped at 90 may have accumulated unbounded excess.
        target = starts[BASE_CAP-1] + xp - OLD_STARTS[-1]
        if previous_level == BASE_CAP:
            target = min(target, starts[BASE_CAP] - 1)
        # Android divides by one on the cap bar. Retain all surplus in
        # xp_legacy and display a full bar without sending huge client XP.
        target = min(target, starts[LEGACY_CAP - 1] + 1)
    player.update(xp_curve=CURVE, xp_legacy=dict(character_exp=xp, character_level=previous_level),
                  character_exp=target, character_level=bisect_right(starts, target))
    return True


def remap_actors(path, players):
    """Regenerate NPC XP by level for companion, rival and raid cards."""
    roster = json.loads(path.read_text(encoding="utf-8"))
    for actor in roster["templates"]:
        row = players[actor["level"] - 1]
        if row["Level"] != actor["level"]:
            raise ValueError("Actor level missing from the active curve")
        actor["exp"] = row["Start_Exp"]
    path.write_text(json.dumps(roster, ensure_ascii=False), encoding="utf-8")


def _remap_shop(tables, csvs, players):
    # Android compares exact, inclusive XP boundaries. Some original offers
    # close at the first XP of level 80, others at the final XP of 50 or 65.
    # -1 and 900000000 are sentinels. Leave prices and grants unchanged.
    thresholds = {}
    for i, old in enumerate(OLD_STARTS):
        current = players[FIRST - 1 + i]["Start_Exp"]
        thresholds[old] = current
        thresholds[old - 1] = current - 1
    server = {int(r["Index"]): r for r in csvs["PremiumShop"]}
    for row in tables["PremiumShop"]:
        shadow = server[row["Index"]]
        for key in ("StartBuyExp", "EndBuyExp"):
            old = row[key]
            if old != int(shadow[key]):
                raise ValueError(("Mismatched shop XP", row["Index"], key))
            if old in thresholds:
                row[key] = thresholds[old]
                shadow[key] = str(row[key])
            elif OLD_STARTS[0] <= old < 900000000:
                raise ValueError(("Unknown shop XP cutoff", row["Index"], key, old))


def extend(tables, csvs, revision=CURVE):
    rows, exported = tables['Player'], csvs['Player']
    if [r['Level'] for r in rows] != list(range(1, BASE_CAP+1)) or len(exported) != BASE_CAP:
        raise ValueError('Expected the original player curve')
    # Spelling differs in the supplied Android and CSV data.
    aliases = {'Stabililty':'Stability', 'DecStabililty':'DecStability'}
    keys = tuple(exported[0])
    def mirror(r):
        return {k:str(r[aliases.get(k,k)]) for k in keys}
    if list(map(mirror, rows)) != exported:
        raise ValueError('Client and server player data disagree')
    if revision >= CURVE:
        if tuple(r["Start_Exp"] for r in rows[FIRST-1:]) != OLD_STARTS:
            raise ValueError("Legacy XP thresholds changed")
        xp = OLD_STARTS[0]
        for row in rows[FIRST-1:-1]:
            row["Start_Exp"] = xp
            xp += cost(row["Level"])
            row["End_Exp"] = xp - 1
        rows[-1]["Start_Exp"] = xp
        _remap_shop(tables, csvs, rows)
    root = rows[-1]
    xp = root['Start_Exp']
    cap = CAP if revision >= 92 else LEGACY_CAP
    for lv in range(BASE_CAP, cap+1):
        n = min(lv, LEGACY_CAP) - BASE_CAP
        end = xp + cost(lv) - 1 if lv < cap else xp
        # Maintain HP growth. Taper status resistance rather than eliminating
        # the status threat from the last Rifts. Room bounds stay solo.
        row = dict(root, Level=lv, Start_Exp=xp, End_Exp=end,
                   Max_HP=root['Max_HP']+100*n+20*max(0, lv-LEGACY_CAP),
                   RoomMinLevel=lv-10, RoomMaxLevel=lv,
                   QuickMinLevel=lv-15, QuickMaxLevel=lv,
                   GuildMember_LevelupGoldSupport=96529 if lv%10==0 else 96526,
                   GuildMember_LevelupContribution=lv, GuildMember_LevelupGuildCoin=lv//3+1)
        for name in ('StunResist', 'WeakResist', 'PoisonResist', 'ExplosionResist'):
            row[name]=root[name]+n*(110 if name=='ExplosionResist' else 100)
        if n == 0:
            assert row == dict(root, End_Exp=end)
            rows[-1] = row
        else:
            rows.append(row)
        xp = end + 1
    exported[:] = list(map(mirror, rows))


def dungeon_grade(level):
    # Unity Util.GetDungeonGrade, the paid start and Echo all share the band.
    if level <= LEGACY_CAP:
        return (level-1)//6 + 1
    return min(23, 21+(level-121)//10)


def limit_reward(player, previous, result):
    """Keep the Android final-level bar and the reward animation in sync.

    Camp divides XP above the last threshold by one. FindByExp returns the
    last row beyond that threshold. Preserve any historical excess on disk.
    """
    from player_db import _level_starts
    starts = _level_starts()
    if len(starts) != CAP or player['character_exp'] <= previous:
        return
    ceiling = starts[-1] + 1
    if previous >= starts[-1] and 'result_item' in result:
        # Do not consume XP items at cap. Rejected packets roll back atomically.
        result.clear()
        result['error_code'] = 306
        return
    earned = min(player['character_exp'], max(previous, ceiling))
    if earned == player['character_exp']:
        return
    player['character_exp'] = result['remain_exp'] = earned
    # Each results scene subtracts both fields to reconstruct the starting XP.
    if 'reward_exp' in result:
        result['reward_exp'] = min(earned - previous, result['reward_exp'])
        result['get_exp'] = earned - previous - result['reward_exp']
