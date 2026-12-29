"""Local guilds. The caller holds PlayerDB.packet for the whole BMNet exchange.

Membership and applications use decimal character serials as JSON keys. Only a
player's public guild fields are mirrored into their character record.
"""
import csv
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import os
from pathlib import Path
import time

from player_db import db
from .item_handler import build_inventorydata


DAY = 86400
KST = timezone(timedelta(hours=9))  # SystemData_Localize_EN, Tip_109
MASTER, OFFICER, MEMBER = range(3)
# The Android 2.5.1 Create button displays this amount beside the gem icon.
SOLO_CREATE_GEMS = 200
# GuildInfoTabControl.OnAttendance gets the amount from the server. The APK
# has no attendance rate, so solo check-ins match the level-one supply.
SOLO_ATTENDANCE_TRIBUTE = 1
# DonateGuildCoin.cs rates and SERVER_ERROR shortage codes
PRICES = {0: ("gold", 1000, 303), 1: ("gem", 2, 302), 2: ("bone", 5, 317)}


def ok(**fields):
    return {"error_code": 0, **fields}


def error(code):
    return {"error_code": code}


def date(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def text(value, limit, minimum=0, *, multiline=False):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not minimum <= len(value.encode("utf-16-le")) // 2 <= limit:
        return None
    # GuildInceptionTabControl sends the localized, multiline GUILDINTRO
    # unchanged when the player only edits the name.
    if multiline:
        value = value.replace("\r\n", "\n").replace("\r", "\n")
        return value if value.replace("\n", "").isprintable() else None
    return value if value.isprintable() else None


@lru_cache(maxsize=1)
def catalog(directory):
    def rows(name):
        path = Path(directory, "SystemData_" + name + ".csv")
        if not path.is_file():
            return []
        with path.open(encoding="utf-8-sig", newline="") as data:
            return list(csv.DictReader(data))

    supplies = {int(r["Level"]): r for r in rows("Player")}
    limits = {int(r["MemberLimit"]): int(r["GuildCoin"]) for r in rows("GuildMemberLimit")}
    caps = {int(r["GuildLevel"]): int(r["LimitGuildCoin"]) for r in rows("GuildLevel")}
    return supplies, limits, caps


@lru_cache(maxsize=1)
def rank_prizes(directory):
    with Path(directory, "SystemData_GuildRank.csv").open(encoding="utf-8-sig", newline="") as f:
        return [tuple(int(row[k]) for k in ("MinRank", "MaxRank", "RewardGuildCoin", "RewardGem"))
                for row in csv.DictReader(f)]


def settle(guild, players, rank_no, bands):
    """Distribute the previous season's gem pool proportionally to member tribute."""
    coins, gems = next(((coin, gem) for lo, hi, coin, gem in bands if lo <= rank_no <= hi), (0, 0))
    total = fame(guild)
    awards = []
    for key, member in guild["members"].items():
        if not member["contribution"]:
            continue
        share, remainder = divmod(gems * member["contribution"], total)
        awards.append(dict(identity(players[key]), **member, reward_gem=share, remainder=remainder))
    # Break equal remainders deterministically so distributed gems equal the rank pool.
    awards.sort(key=lambda a: (-a["remainder"], a["character_sn"]))
    bonus = gems - sum(a["reward_gem"] for a in awards)
    for i, row in enumerate(awards):
        del row["remainder"]
        row["reward_gem"] += int(i < bonus)
        row["is_get_reward"] = int(row["reward_gem"] == 0)
    guild["rank_reward"] = dict(rank_no=rank_no, list=awards)
    if coins:
        sn = guild.get("next_post_sn", 1)
        guild["next_post_sn"] = sn + 1
        guild.setdefault("post", []).append(dict(post_sn=sn, post_type=103, reward_type=101, reward_count=coins))


def season(guilds, now):
    """Reset monthly tribute at the first midnight UTC+9, keeping the roster and treasury."""
    from expansion.guild_supply import tier
    current = datetime.fromtimestamp(now, KST)
    key = current.strftime("%Y-%m")
    next_month = (current.replace(day=1) + timedelta(days=32)).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0)
    previous = (current.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    finished = [g for g in guilds.values() if g.get("season") == previous and fame(g)]
    if finished:
        players = {str(p["character_sn"]): p for p in db.data["players"].values() if p.get("character_sn")}
        directory = os.environ.get("IRE_DB_DATA_DIR", Path(__file__).resolve().parents[1] / "DB_Data")
        bands = rank_prizes(directory)
        for rank_no, guild in enumerate(sorted(finished, key=lambda g: (-fame(g), g["sn"])), 1):
            settle(guild, players, rank_no, bands)
    for guild in guilds.values():
        if guild.get("season") != key:
            if guild.get("season") != previous or not fame(guild):
                guild.pop("rank_reward", None)
            guild["prior_tribute"] = guild.get("prior_tribute", 0) + fame(guild)
            for member in guild["members"].values():
                member["contribution"] = 0
            guild["season"] = key
        guild["level"] = tier(guild)
        guild["applications"] = {k: ts for k, ts in guild["applications"].items() if ts + 2 * DAY > now}
    return key, int(next_month.timestamp()) - now


def join(guilds, guild, player, grade):
    sn = str(player["character_sn"])
    for other in guilds.values():
        other["applications"].pop(sn, None)
    guild["members"][sn] = {"grade": grade, "contribution": 0}
    player.update(guild_sn=guild["sn"], guild_name=guild["name"], guild_emblem=guild["emblem"])


def leave(guild, player, now):
    del guild["members"][str(player["character_sn"])]
    player.update(guild_sn=0, guild_name="", guild_emblem=0, guild_reapply_at=now + DAY)


def identity(player):
    return dict(character_sn=player["character_sn"], character_name=player["character_name"],
                character_lev=player["character_level"])


def roster(guild, players):
    return [dict(identity(players[key]), **member, last_update_time=date(players[key].get("last_login", 0)))
            for key, member in guild["members"].items()]


def master_name(guild, players):
    master = next(k for k, m in guild["members"].items() if m["grade"] == MASTER)
    return players[master]["character_name"]


def fame(guild):
    return sum(m["contribution"] for m in guild["members"].values())


def ranks(guilds, players):
    ordered = sorted(guilds.values(), key=lambda g: (-fame(g), g["sn"]))
    return [dict(rank_no=i, guild_sn=g["sn"], guild_name=g["name"], guild_lev=g["level"],
                 guild_fame=fame(g), emblem=g["emblem"], master_name=master_name(g, players),
                 member_count=len(g["members"])) for i, g in enumerate(ordered, 1)]


def pledge(player, member, guild, req, now, cap):
    if player["character_level"] < 30:
        return error(1125)
    amount = int(req["give_coin"])
    trade = int(req["trade_type"])
    if trade not in PRICES or not 1 <= amount <= 100:
        return error(9999)
    day = datetime.fromtimestamp(now, KST).date().isoformat()
    donated = player.get("guild_donated", 0) if player.get("guild_day") == day else 0
    if donated + amount > 100:
        return error(1111)
    if guild["coin"] + amount > cap:
        return error(1112)
    kind, price, shortage = PRICES[trade]
    balance = player["currency"]
    if balance[kind] < price * amount:
        return error(shortage)
    balance[kind] -= price * amount
    player.update(guild_donated=donated + amount, guild_day=day)
    guild["coin"] += amount
    member["contribution"] += amount * 5
    return ok(remain_gem=balance["gem"], remain_gold=balance["gold"], remain_bone=balance["bone"])


def supply(player, member, guild, udid, now, supplies, cap):
    # GuildLevelRewardConfirm.cs reads one level at a time. Track the next
    # eligible level on the player so changing guilds cannot repeat a claim.
    level = player.get("guild_reward_level", 1)
    if level > player["character_level"] or player.get("guild_supply_at", 0) > now:
        return error(1120)
    row = supplies.get(level)
    if not row:
        return error(9995)
    index = int(row["GuildMember_LevelupExpSupport"]) + int(row["GuildMember_LevelupGoldSupport"])
    coins = int(row["GuildMember_LevelupGuildCoin"])
    if not index:
        return error(9995)
    if guild["coin"] + coins > cap:
        return error(1112)
    slot = db.add_item(udid, index, 1)
    item = build_inventorydata(dict(slot, get_item_count=1))
    member["contribution"] += int(row["GuildMember_LevelupContribution"])
    guild["coin"] += coins
    player.update(guild_reward_level=level + 1, guild_supply_at=now + DAY)
    return ok(item_list=[item])


def visible_guilds(player):
    from QuestsHandlers.encounters import solo
    groups = db.data.get("guilds", {})
    if not solo():
        return groups
    key = str(player.get("guild_sn", 0))
    own = groups.get(key)
    if own and set(own["members"]) == {str(player["character_sn"])}:
        return {key: own}
    return {}


def isolate_membership(player):
    """Keep the old guild and roster intact when importing a shared save."""
    if not visible_guilds(player):
        # The client disables guild creation whenever the profile has a guild.
        player["archived_guild"] = {k: player.get(k) for k in ("guild_sn", "guild_name", "guild_emblem")}
        player.update(guild_sn=0, guild_name="", guild_emblem=0)


def handle(pid, req, udid):
    player = db.data["players"].get(udid)
    if not player or not player.get("character_sn"):
        return error(203)
    players = {str(p["character_sn"]): p for p in db.data["players"].values() if p.get("character_sn")}
    me = str(player["character_sn"])
    from expansion import journey
    now = int(time.time())
    from QuestsHandlers.encounters import solo
    stored = db.data.setdefault("guilds", {})
    guilds = visible_guilds(player)
    if solo():
        players = {me: player}
        if pid in (84107, 84111, 84113, 84123, 84131):
            return error(1115)
        if pid == 84105 and player.get("guild_sn"):
            return error(1106)
    current, remaining = season(guilds, now)
    guild = guilds.get(str(player.get("guild_sn", 0)))
    directory = os.environ.get("IRE_DB_DATA_DIR", Path(__file__).resolve().parents[1] / "DB_Data")
    supplies, limits, caps = catalog(directory)

    if pid in (84101, 84127):
        query = text(req.get("search_name"), 16, 2) if pid == 84127 else ""
        if query is None:
            return error(1131)
        return ok(guild_list=[
            dict(guild_sn=g["sn"], name=g["name"], info=g["intro"], master_name=master_name(g, players),
                 now_member=len(g["members"]), max_member=g["limit"], emblem=g["emblem"])
            for g in guilds.values() if query.casefold() in g["name"].casefold()
            and (query or (g["open"] and len(g["members"]) < g["limit"]))])
    if pid == 84133:
        return ok(remain_sec=remaining, list=ranks(guilds, players))
    if pid == 84143:
        other = guilds.get(str(int(req["guild_sn"])))
        return ok(member=roster(other, players)) if other else error(1126)
    if pid in (84105, 84107):
        if guild:
            return error(1106)
        if player.get("guild_reapply_at", 0) > now:
            return error(1107)
        if pid == 84107:
            other = guilds.get(str(int(req["guild_sn"])))
            if not other:
                return error(1126)
            if not other["open"]:
                return error(1115)
            if len(other["members"]) >= other["limit"]:
                return error(1128)
            if me in other["applications"]:
                return error(1127)
            other["applications"][me] = now
            return ok()
        name = text(req.get("guild_name"), 16, 2)
        intro = text(req.get("guild_info", ""), 100, multiline=True)
        emblem = int(req.get("emblem", 0))
        if not name:
            return error(1101)
        if any(g["name"].casefold() == name.casefold() for g in guilds.values()):
            return error(1100)
        if not 1 <= emblem <= 2147483647:
            return error(1102)
        if intro is None:
            return error(1103)
        price = SOLO_CREATE_GEMS if solo() else 0
        if player["currency"]["gem"] < price:
            return error(302)
        sn = db.data.get("next_guild_sn", 1)
        db.data["next_guild_sn"] = sn + 1
        new = dict(sn=sn, name=name, intro=intro, emblem=emblem, open=not solo(), notice="", coin=0,
                   level=1, limit=min(limits, default=5), members={}, applications={}, season=current)
        stored[str(sn)] = new
        join(guilds, new, player, MASTER)
        player["currency"]["gem"] -= price
        return ok(remain_gem=player["currency"]["gem"], channel_url="")

    if not guild or me not in guild["members"]:
        return error(1130)
    members = guild["members"]
    member = members[me]
    grade = member["grade"]
    if pid in (84109, 84111, 84119, 84125, 84131) and grade > OFFICER:
        return error(1110)
    if pid in (84115, 84123) and grade != MASTER:
        return error(1110)
    if pid == 84103:
        rank = next(r["rank_no"] for r in ranks(guilds, players) if r["guild_sn"] == guild["sn"])
        return ok(guild_sn=guild["sn"], guild_name=guild["name"], guild_lev=guild["level"],
                  master_name=master_name(guild, players), member_count=len(members), limit_count=guild["limit"],
                  notice=guild["notice"], introduce=guild["intro"], coin=guild["coin"], fame=fame(guild),
                  grade=grade, reward_level=player.get("guild_reward_level", 1), rank_no=rank,
                  emblem=guild["emblem"], attend_time=max(0, player.get("guild_attend_at", 0) - now),
                  post=guild.get("post", []) if grade == MASTER else [])
    if pid == 84129:
        return ok(member=roster(guild, players))
    if pid == 84109:
        return ok(invate_able=not solo() and guild["open"], character_list=[
            dict(identity(players[k]), reg_date=date(ts)) for k, ts in guild["applications"].items()
            if k in players and not players[k].get("guild_sn")])
    if pid == 84131:
        if type(req.get("status")) is not bool:
            return error(9999)
        guild["open"] = req["status"]
        return ok()
    if pid in (84111, 84113, 84123):
        target = str(int(req["target_character_sn"]))
        op = int(req["proc_type"])
        if pid == 84111:
            if target not in guild["applications"] or target not in players:
                return error(1119)
            if op == 1:
                del guild["applications"][target]
            elif op == 0:
                if players[target].get("guild_sn"):
                    return error(1106)
                if len(members) >= guild["limit"]:
                    return error(1105)
                join(guilds, guild, players[target], MEMBER)
            else:
                return error(9999)
            return ok()
        if target not in members:
            return error(1116)
        target_grade = members[target]["grade"]
        if pid == 84113:
            if op == 0 and target == me:
                if grade == MASTER:
                    return error(1123)
            elif op != 1 or grade >= target_grade:
                return error(1110)
            leave(guild, players[target], now)
            return ok()
        if target == me:
            return error(1124)
        if op == MASTER:
            member["grade"] = MEMBER
        elif op == OFFICER:
            if target_grade != MEMBER:
                return error(1124)
            if sum(m["grade"] == OFFICER for m in members.values()) >= 2:
                return error(1117)
        elif op != MEMBER or target_grade != OFFICER:
            return error(9999)
        members[target]["grade"] = op
        return ok()
    if pid == 84115:
        if len(members) > 1:
            return error(1108)
        leave(guild, player, now)
        del stored[str(guild["sn"])]
        return ok()
    if pid == 84125:
        op = int(req["proc_type"])
        if op not in (0, 1):
            return error(9999)
        value = text(req.get("text_value"), 100 if op else 200, multiline=True)
        if value is None:
            return error(1103)
        guild["intro" if op else "notice"] = value
        return ok()
    if pid == 84121:
        if player.get("guild_attend_at", 0) > now:
            return error(1114)
        player["guild_attend_at"] = now + DAY
        tribute = SOLO_ATTENDANCE_TRIBUTE if solo() else 0
        member["contribution"] += tribute
        return ok(contribution=tribute)
    cap = caps.get(guild["level"], 2147483647)
    if pid == 84117:
        return pledge(player, member, guild, req, now, cap)
    if pid == 84139:
        if journey.local():
            return error(1120)  # Superseded by the atomic Claim All route.
        return supply(player, member, guild, udid, now, supplies, cap)
    if pid == 84119:
        if guild["limit"] not in limits:
            return error(9995)
        next_limit = min((n for n in limits if n > guild["limit"]), default=None)
        if not next_limit:
            return error(1113)
        price = limits[guild["limit"]]
        if guild["coin"] < price:
            return error(1109)
        guild["coin"] -= price
        guild["limit"] = next_limit
        return ok()
    if pid == 84135:
        reward = guild.get("rank_reward", dict(rank_no=0, list=[]))
        if solo():
            return ok(rank_no=reward["rank_no"], list=[r for r in reward["list"] if r["character_sn"] == int(me)])
        return ok(**reward)
    if pid == 84137:
        awards = guild.get("rank_reward", {}).get("list", [])
        prize = next((a for a in awards if a["character_sn"] == int(me)), None)
        if not prize or prize["is_get_reward"]:
            return error(1121)
        if player["currency"]["gem"] + prize["reward_gem"] > 2147483647:
            return error(9999)
        player["currency"]["gem"] += prize["reward_gem"]
        prize["is_get_reward"] = 1
        return ok(remain_gem=player["currency"]["gem"])
    if pid == 84141:
        if grade != MASTER:
            return error(1110)
        posts = guild.get("post", [])
        post = next((p for p in posts if p["post_sn"] == int(req["post_sn"])), None)
        if not post or post["reward_type"] != 101:
            return error(9999)
        if guild["coin"] + post["reward_count"] > cap:
            return error(1112)
        guild["coin"] += post["reward_count"]
        posts.remove(post)
        return ok()
    if pid in (84181, 84183, 84185, 84187, 84189, 84191, 84193, 84195):
        from . import raids
        return raids.handle(pid, req, udid, guild, players, me, now, directory)
    return error(9999)
