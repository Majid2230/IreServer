"""Player-level supplies, daily claims and permanent solo guild progress."""
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
import os
import time
from pathlib import Path

# All payments are generated from these rows, including the in-game previews.
WEAPON, ARMOUR, ACCESSORY, SKILL = 163025, 163125, 163226, 163326
KEY, RIFT = 97400, 96200
C, B, A, S = 97200, 97201, 97202, 97203
II, III, IV, V = 97751, 97752, 97753, 97754
NAMES = {WEAPON:"S+ weapon boxes", ARMOUR:"S+ armour boxes", ACCESSORY:"S+ accessory boxes",
         SKILL:"S+ skill shard boxes", KEY:"Expansion Keys", RIFT:"Rift Shards",
         C:"Lesser Amber", B:"Amber (B)", A:"Greater Amber", S:"Refined Amber",
         II:"Memory II", III:"Memory III", IV:"Memory IV", V:"Memory V"}
# Player level -> gold, gems, items. Separate from the original 150 level rewards.
MILESTONES = {
    10: (100_000, 0, {}),
    20: (200_000, 0, {B:10}),
    30: (300_000, 0, {KEY:5}),
    40: (400_000, 1500, {}),
    50: (500_000, 1000, {KEY:5, WEAPON:5}),
    60: (600_000, 0, {II:60}),
    70: (700_000, 0, {A:70}),
    80: (800_000, 0, {II:80}),
    90: (900_000, 0, {S:9, SKILL:9}),
    100: (1_000_000, 1000, {III:100}),
    110: (1_100_000, 1100, {WEAPON:5, ARMOUR:6}),
    120: (1_200_000, 1200, {III:120}),
    130: (1_300_000, 1300, {IV:30}),
    140: (1_400_000, 1400, {IV:40}),
    150: (10_000_000, 10_000, {WEAPON:10, ARMOUR:10, ACCESSORY:10, SKILL:10,
                                II:300, III:200, IV:100, V:50}),
}
# First level, base gold, amber index, amber quantity, Expansion Keys, Rift Shards.
DAILY = (
    (1,    15_000, C,  5, 0,  0),
    (30,   37_500, C, 10, 0,  4),
    (50,   75_000, B,  3, 0,  6),
    (70,  112_500, B,  5, 0, 10),
    (90,  150_000, A,  1, 1, 12),
    (110, 187_500, A,  2, 2, 16),
    (120, 225_000, A,  3, 3, 20),
    (130, 300_000, A,  4, 3, 24),
    (140, 375_000, A,  5, 3, 30),
    (150, 450_000, A,  6, 4, 40),
)
THRESHOLDS = (0, 500, 1500, 3000, 5000, 8000, 12000, 18000, 25000, 40000)
BONUSES = (0, 2, 4, 6, 8, 10, 13, 16, 20, 25)
COIN_CAP = 10_000
DAY = 86400
VIEW, LEVELS, DAILY_CLAIM = range(3)


class Refused(Exception):
    """Rollback with a player-facing explanation."""


def bake(tables, csvs):
    from . import gear
    items = {r["Index"]: r for r in tables["Item"]}
    rows = {int(r["Index"]): r for r in csvs["Item"]}
    labels = {r["Keyword"] for r in tables["Localize_EN"]}
    for idx, kind in ((ACCESSORY, "Accessory"), (SKILL, "Skill Shard")):
        if idx in items or str(idx) in labels:
            raise ValueError("Duplicate supply box")
        # Generic accessory and shard boxes include other rarities. Preserve those pools.
        item = deepcopy(items[idx-1])
        item.update(Index=idx, Localize=str(idx), Rarity="Normal")
        gear._emit(tables, csvs, rows[idx-1], item, "Guild S+ " + kind + " Box",
                   "Appraise for one Normal S+ " + kind.lower() + " from Guild Supply.", labels)
    if NAMES.keys() - {r["Index"] for r in tables["Item"]}:
        raise ValueError("Missing guild supply item")
    levels = [dict(GuildLevel=i+1, Exp=t-THRESHOLDS[max(0, i-1)], SumExp=t,
                   LimitGuildCoin=COIN_CAP) for i,t in enumerate(THRESHOLDS)]
    tables["GuildLevel"] = levels
    csvs["GuildLevel"] = [dict(row) for row in levels]
    for catalog in (tables, csvs):
        for row in catalog["Localize_EN"]:
            if row["Keyword"] == "GUILDLEVELREWARD":
                row["Contents"] = "Claim all earned level supplies and milestones. Daily supplies refresh 24 hours after collection."


def lifetime(guild):
    return guild.get("prior_tribute", 0) + sum(m["contribution"] for m in guild["members"].values())


def tier(guild):
    return bisect_right(THRESHOLDS, lifetime(guild))


def daily(level, guild_level):
    _, gold, amber, count, keys, shards = next(row for row in reversed(DAILY) if level >= row[0])
    items = {amber:count}
    if keys:
        items[KEY] = keys
    if shards:
        items[RIFT] = shards
    percent = BONUSES[guild_level-1]
    return gold, gold*percent//100, items


def pending(p, rows):
    level = p["character_level"]
    cursor = p.get("guild_reward_level", 1)
    last = p.get("guild_milestone", 0)
    gold = gems = coins = tribute = 0
    items = Counter()
    for n in range(cursor, level+1):
        row = rows[n]
        idx = int(row["GuildMember_LevelupExpSupport"]) + int(row["GuildMember_LevelupGoldSupport"])
        if not idx:
            raise ValueError("Invalid level supply")
        items[idx] += 1
        coins += int(row["GuildMember_LevelupGuildCoin"])
        tribute += int(row["GuildMember_LevelupContribution"])
    for n, (amount, premium, extra) in MILESTONES.items():
        if last < n <= level:
            gold += amount
            gems += premium
            items.update(extra)
    return gold, gems, coins, tribute, items


def _grant(uid, p, gold, gems, items):
    from player_db import db
    from .field_parcel import _fits
    if not _fits(p, items):
        raise Refused("Free inventory space and try again. Nothing was claimed.")
    if any(p["currency"][k]+v > 2147483647 for k,v in (("gold",gold), ("gem",gems))):
        raise Refused("Spend some gold or gems before claiming this supply.")
    for idx, count in items.items():
        db.add_item(uid, idx, count, whole_stack=True)
    db.adjust_currency(uid, gold=gold, gem=gems)


def _labels(items):
    return ", ".join("1 Expansion Key" if k == KEY and v == 1 else f"{v} {NAMES[k]}"
                     for k,v in items.items())


def _milestone(n, row):
    gold, gems, items = row
    line = f"{gold:,} gold" + (f", {gems:,} gems" if gems else "")
    if n == 150:
        line += ", 10 each of all four S+ boxes"
        items = {k:v for k,v in items.items() if k in (II,III,IV,V)}
    return line + (", " + _labels(items) if items else "")


def request(uid, p, packet):
    from player_db import db, _level_starts
    from WorldUtilities import guilds
    from . import journey, shop_clock
    fields = ("character", "action", "revision")
    if (not db._in_packet or not journey.local() or set(packet) != {"profile", *fields}
            or any(type(packet[k]) is not int for k in fields)
            or not 0 < packet["character"] == p["character_sn"]
            or packet["action"] not in (VIEW, LEVELS, DAILY_CLAIM)):
        raise Refused("Invalid supply request.")
    action = packet["action"]
    revision = p.get("guild_supply_revision", 0)
    if packet["revision"] != (revision if action else 0):
        raise Refused("Supplies changed. Refresh to see your current rewards.")
    groups = guilds.visible_guilds(p)
    g = groups.get(str(p.get("guild_sn", 0)))
    if not g or str(p["character_sn"]) not in g["members"]:
        raise Refused("Join a guild to collect supplies.")
    db.normalize_progression(p)
    now = shop_clock.now()
    # Rank seasons keep their existing calendar. Only the new daily cooldown uses elapsed time.
    guilds.season(groups, int(time.time()))
    directory = os.environ.get("IRE_DB_DATA_DIR", Path(__file__).resolve().parents[1]/"DB_Data")
    rows, _, caps = guilds.catalog(directory)
    starts = _level_starts()
    level = p["character_level"]
    if (not 1 <= level <= len(starts) or not 1 <= p.get("guild_reward_level", 1) <= len(starts)+1
            or p.get("guild_milestone", 0) not in (0, *MILESTONES)):
        raise Refused("Unable to read level progress.")
    coins = 0
    note = ""
    if action == LEVELS:
        gold, gems, coins, gain, items = pending(p, rows)
        if not items and not gold:
            raise Refused("All earned level supplies have been claimed.")
        _grant(uid, p, gold, gems, items)
        p["guild_reward_level"] = max(level+1, p.get("guild_reward_level", 1))
        p["guild_milestone"] = max(level//10*10, p.get("guild_milestone", 0))
        g["members"][str(p["character_sn"])]["contribution"] += gain
        note = f"Level supplies claimed. +{gold:,} gold, +{gems:,} gems, +{gain:,} tribute."
    elif action == DAILY_CLAIM:
        if p.get("guild_daily_at", 0) > now:
            raise Refused("Daily supply already claimed.")
        base, bonus, items = daily(level, tier(g))
        _grant(uid, p, base+bonus, 0, items)
        coins = 3
        p["guild_daily_at"] = now + DAY
        note = f"Daily supply claimed. +{base+bonus:,} gold."
    rank = g["level"] = tier(g)
    if action:
        # Preserve any excess in the guild, so a full treasury cannot block level rewards.
        due = coins + g.get("supply_reserve", 0)
        paid = min(max(0, caps[rank]-g["coin"]), due)
        g["coin"] += paid
        g["supply_reserve"] = due-paid
        revision += 1
        p["guild_supply_revision"] = revision
    base, bonus, daily_items = daily(level, rank)
    gold, gems, coins, gain, items = pending(p, rows)
    cursor, last = p.get("guild_reward_level", 1), p.get("guild_milestone", 0)
    wait = max(0, p.get("guild_daily_at", 0)-now)
    currency = p["currency"]
    # Only controlled numbers and static labels cross this delimiter.
    return "|".join(map(str, (
        "G", revision, level, rank, lifetime(g), THRESHOLDS[rank] if rank < len(THRESHOLDS) else 0,
        BONUSES[rank-1], g["coin"], guilds.fame(g), wait, cursor, last,
        currency["gold"], currency["gem"], level//10, base, bonus, 3, _labels(daily_items),
        gold, gems, coins, gain, g.get("supply_reserve", 0), note,
        *(_milestone(n,row) for n,row in MILESTONES.items())
    )))
