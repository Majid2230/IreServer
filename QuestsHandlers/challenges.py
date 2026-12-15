"""Local challenge state and rankings. Use the supplied quest and spawner catalogs."""
from datetime import datetime, timezone
import math
import json
from pathlib import Path
from functools import lru_cache
import time

from player_db import db
from . import encounters, reward_skills
from .leagues import leagues
from .quests_handler import spawner_index, _scene_objects, monsters, _collect_cleared_map
from WorldUtilities.item_handler import _buy_price_one, item_type_num_for_index
from WorldUtilities.postfriend_handler import _seed_posts_if_empty
from .otherquests_handler import get_character_buffs, DB_DIR
from .quests_handler import quests, _add_character_exp, _build_spawn_monsters_from_spawner_index
from .quests_bosscrack_handler import _build_boss_spawn_data


def ok(**fields):
    return {"error_code": 0, **fields}


def _story_cleared(player, index):
    # Util.IsClearedQuest(index, 1) checks the highest cleared difficulty.
    # Restored saves may have only the higher difficulty recorded.
    cleared = _collect_cleared_map(player.get("quests"))
    return any(cleared.get(f"{index}:{level}") for level in range(1, 7))


def players(me):
    # NPCs have no season scores. Legacy save profiles must not affect
    # the solo rankings or the rank-based price of a Salvation challenge.
    if encounters.solo():
        return [me]
    return [p for p in db.data["players"].values() if p.get("character_sn")]


def identity(p):
    return {key: p[key] for key in ("character_sn", "character_name", "guild_emblem", "guild_name")}


def utc_date(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def day_left():
    return 86400 - int(time.time()) % 86400


def _league(player):
    # BRONZETERMS through ULTIMATETERMS in SystemData_Localize_EN.csv.
    return min(5, 1 + (player["character_level"] - 1) // 20)


def _season(day, days):
    # The local cycle begins on Monday UTC. The original season epoch is unknown.
    return (day + 3) // days


def _season_end(day, days):
    return ((_season(day, days) + 1) * days - 3) * 86400


def _season_left(day, days):
    return _season_end(day, days) - int(time.time())


# Guides 187290 and 187318. The client displays Hunt prizes as gems and
# Feronia's Splinters, and Despair prizes as bones and Feronia's Shreds.
_HUNT_DAYS = 14
_DESPAIR_DAYS = 7
_SEASON_PRIZES = {row["League"]: row for row in leagues()}


def _record_solo_score(state, today, days):
    """Only positive solo results qualify. Keep the final leaderboard league."""
    season = _season(today, days)
    if encounters.solo() and season > state.get("settled_season", -1):
        state["solo_prize"] = dict(season=season, league=state["league"])


def deliver_season_rewards(udid):
    """Mail one first-place prize per scored solo season, even after a long absence."""
    if not encounters.solo():
        return
    player = db.get_player(udid)
    now = int(time.time())
    for mode, days, post_type, currency, material in (
        ("salvation", _HUNT_DAYS, 110, "gem", 97250),
        ("despair", _DESPAIR_DAYS, 170, "bone", 97251),
    ):
        state = player.get(mode, {})
        prize = state.get("solo_prize")
        if not prize or prize["season"] >= _season(now // 86400, days):
            continue
        # Abyssal through Eclipse retain the Supreme rank payout. Their
        # extra rewards come from the climb, independently of Hunt.
        reward = _SEASON_PRIZES[min(5, prize["league"])]
        _seed_posts_if_empty(udid)
        posts = player["posts"]
        sn = 1 + max(post["post_sn"] for post in posts)
        # PostBox.SetList displays one attachment per card. LeagueRanker
        # and DespairReward both use day_count for the rank shown in the title.
        attachments = (
            {currency: reward["RewardGroup1"]},
            {"items": [dict(item_index=material, item_count=reward["PeroniaRewardGroup1"])]},
        )
        for offset, attachment in enumerate(attachments):
            posts.append(dict(attachment, post_sn=sn + offset, post_type=post_type, day_count=1,
                              created_at=now, expire_at=0, is_attach_received=False))
        state["settled_season"] = state.pop("solo_prize")["season"]


def deliver_blood_rewards(udid):
    """Settle one solo first-place award per completed daily rotation.

    BLOODMEMORYREWARD sends rank rewards to the inbox after the event.
    Only new solo wins set this marker. Legacy shared results carry no
    entitlement, and claiming a letter never reopens a settled event.
    """
    if not encounters.solo():
        return
    player = db.get_player(udid)
    today = int(time.time()) // 86400
    for key, record in player.get("blood_records", {}).items():
        if record.get("day", today) >= today or not record.get("winner_item"):
            continue
        _seed_posts_if_empty(udid)
        posts = player["posts"]
        posts.append(dict(post_sn=max(m["post_sn"] for m in posts)+1,
                          post_type=8, quest_index=int(key), title="1",
                          created_at=int(time.time()), expire_at=0, is_attach_received=False,
                          items=[dict(item_index=record.pop("winner_item"), item_count=1)]))


def blood_event():
    indices = sorted(index for (index, level), row in quests.by_key.items()
                     if row["quest_type"] == "BloodMemory" and level == 1)
    if not indices:
        return {"status": 0, "bm_index": 0, "remain_sec": 0}
    index = indices[(int(time.time()) // 86400) % len(indices)]
    return {"status": 1, "bm_index": index, "remain_sec": day_left()}


def blood_ranks(index, me, day):
    rows = []
    own = None
    for p in players(me):
        data = p.get("blood_records", {}).get(str(index), {})
        if data.get("day", 0) != day:
            data = {}
        row = dict(identity(p), rank_no=0, try_count=data.get("tries", 0),
                   clear_time=data.get("time", 0.0), try_count_new_record=data.get("record_try", 0),
                   date_new_record=utc_date(data.get("record_date", 0)))
        if p is me:
            own = row
        if row["clear_time"] > 0:
            rows.append(row)
    rows.sort(key=lambda r: (r["clear_time"], r["try_count_new_record"], r["character_sn"]))
    for n, entry in enumerate(rows, 1):
        entry["rank_no"] = n
    return rows, own


def blood_memory(pid, req, udid):
    p = db.get_player(udid)
    if pid in (82105, 82107):
        index = p.pop("blood_active", 0)
        if not index:
            return {"error_code": 9997}
    else:
        index = int(req.get("bm_index") or blood_event()["bm_index"])
    row = quests.get_exact(index, 1)
    if not row or row["quest_type"] != "BloodMemory":
        return {"error_code": 401}
    today = int(time.time()) // 86400
    records = p.setdefault("blood_records", {})
    record = records.get(str(index), {})
    if pid == 82101:
        if p.get("blood_active") == index and p.get("blood_start"):
            if encounters.solo():
                # Preserve boss rolls and the paid attempt, but WebController
                # replaces local balances and buffs from the start response.
                cur = db.get_currency(udid)
                return dict(p["blood_start"], ranks=blood_ranks(index, p, record["day"])[0],
                            remain_bone=cur["bone"], remain_gold=cur["gold"],
                            character_buff=get_character_buffs(udid))
            return p["blood_start"]
        if encounters.solo():
            # BloodMemory.CreateBloodMemory requires level 50 and a live event.
            if p["character_level"] < 50:
                return {"error_code": 9996}
            if index != blood_event()["bm_index"]:
                return {"error_code": 513}
            # A live run expired or was superseded after the free Start
            # button appeared. Require a fresh price before spending bones.
            if record.get("day") == today and record.get("resume_offer"):
                return {"error_code": 9997}
            # Settle older records even if the same boss rotates back in
            # before the player next opens the inbox.
            deliver_blood_rewards(udid)
        if record.get("day") != today:
            record = records[str(index)] = dict(day=today, tries=0)
        bosses = _build_boss_spawn_data(row, index, 1)
        if not bosses:
            return {"error_code": 9995}
        cost = _buy_price_one(96015) * record["tries"]
        if p["currency"]["bone"] < cost:
            return {"error_code": 317}
        cur = db.adjust_currency(udid, bone=-cost)
        record["tries"] += 1
        # BLOODMEMORY counts runs begun before closure, even when the
        # result reaches us afterwards. Keep the normal scene time limit.
        encounters.begin(p, "blood", row)
        p["blood_active"] = index
        ranks, _ = blood_ranks(index, p, today)
        p["blood_start"] = ok(bm_index=index, revive_count=row["revive_limit"], remain_gold=cur["gold"],
                              remain_bone=cur["bone"], boss_data=bosses, ranks=ranks,
                              character_buff=get_character_buffs(udid))
        return p["blood_start"]
    if pid == 82105:
        record.pop("resume_offer", None)
        encounters.end(p)
        return ok(quest_index=index, achieve_update_datas=[])
    if pid == 82107:
        seconds = float(req["play_time_sec"])
        if not math.isfinite(seconds) or not 0 < seconds <= row["limit_time"]:
            return {"error_code": 9999}
        drops = req.get("items_drop") or []
        budget = encounters.loot_budget(p.pop("blood_start", {}).get("boss_data", []))
        if not encounters.valid_pickups(budget, drops):
            return {"error_code": 306}
        record.pop("resume_offer", None)
        encounters.end(p)
        items = encounters.grant(udid, drops)
        # BLOODMEMORYCLEARREWARD is immediate on first success only.
        first = "time" not in record
        if first and encounters.solo():
            # WinnerReward in scripts/local_tables.py, delivered after close.
            record["winner_item"] = 97200
        if seconds < record.get("time", math.inf):
            record.update(time=seconds, record_try=record["tries"], record_date=int(time.time()))
        gold = row["gold"] if first else 0
        cur = db.adjust_currency(udid, gold=gold)
        _, mine = blood_ranks(index, p, record["day"])
        return ok(quest_index=index, quest_level=1, get_gold=gold, remain_gold=cur["gold"],
                  total_remain_items=items, achieve_update_datas=[], play_time_sec=seconds, rank=mine["rank_no"])
    ranks, mine = blood_ranks(index, p, today)
    if pid == 82111 and encounters.solo() and record.get("day") == today:
        # BloodMemory.SetData uses myrank.try_count only for the Start
        # price. The leaderboard renders try_count_new_record. Never reset
        # the actual number of starts, even on the uncharged first run.
        if p.get("blood_active") == index and p.get("blood_start"):
            record["resume_offer"] = True
            mine = dict(mine, try_count=0)
        else:
            record.pop("resume_offer", None)
    return ok(bm_index=index, ranks=ranks, myrank=mine)


def despair_ranks(league, me):
    rows = []
    for p in players(me):
        state = p.get("despair", {})
        if state.get("league", 1) == league:
            rows.append(dict(identity(p), league=league, soul_point=state.get("points", 0),
                             last_floor=state.get("floor", 0)))
    rows.sort(key=lambda x: (-x["soul_point"], -x["last_floor"], x["character_sn"]))
    for n, row in enumerate(rows, 1):
        row["rank_no"] = n
    return rows


@lru_cache(maxsize=1)
def _despair_rules():
    # Shared with scripts/local_tables.py, which builds the Android bundle.
    return json.loads(Path(DB_DIR, "DespairRules.json").read_text(encoding="utf-8"))


def _despair_consumable(udid, st, req):
    kind, trade = int(req["use_type"]), int(req["trade_type"])
    player = db.get_player(udid)
    if kind == 305 and trade == 1:
        if st["revives"] <= 0:
            return {"error_code": 502}
        row = quests.get_exact(*st["active"])
        # DespairRevivePopup uses DeathCount * BuyPrice * 6.
        price = (row["revive_limit"] - st["revives"] + 1) * _buy_price_one(95001) * 6
        if player["currency"]["gem"] < price:
            return {"error_code": 302}
        cur = db.adjust_currency(udid, gem=-price)
        st["revives"] -= 1
        encounters.reset_revive_clock(player, row)
        return ok(remain_count=st["revives"], return_type=kind, remain_gem=cur["gem"])
    if kind in (307, 350) and trade == 2:
        if kind == 307 and (st.get("summon_used") or not any(
                x["spawner_type"] == 4 for x in st["start"]["comrade_data"])):
            return {"error_code": 1010}
        price = _buy_price_one(96001 if kind == 307 else 96006)
        if player["currency"]["bone"] < price:
            return {"error_code": 317}
        cur = db.adjust_currency(udid, bone=-price)
        if kind == 307:
            encounters.paid_summon(player, st)
        return ok(remain_count=cur["bone"], return_type=kind, remain_gem=cur["gem"])
    return {"error_code": 9999}


_BRIDGE_LEVELS = {6: 91, 7: 101, 8: 111}


def _bridge_advance(player, st):
    """Remember cleared gates across seasons, including pre-expansion saves."""
    if st.get("active"):
        return
    league = st["league"]
    if st["floor"] == 50 and league >= 5:
        player["beyond_unlocked"] = True
        st["bridge_cleared"] = max(st.get("bridge_cleared", 0), league)
    if not player.get("beyond_unlocked"):
        return
    # The old solo save already recorded Supreme victory, even if a later
    # Monday reset its floor. Unlock one new league at a time, at its level.
    cleared = max(5, st.get("bridge_cleared", 5))
    target = min(cleared + 1, 8)
    if (target > league and player["character_level"] >= _BRIDGE_LEVELS[target]
            and quests.get_exact(270001, target)):
        st.update(league=target, floor=0, tries=0)


def _bridge_week(st, week):
    """Only the new leagues renew seals. Never reset the fragment balance."""
    if st.get("bridge_weekly", {}).get("week", -1) < week:
        for league in _BRIDGE_LEVELS:
            st.get("bridge_marks", {}).pop(str(league), None)
        st["bridge_weekly"] = dict(week=week, milestones=[], seals=False, packages={})


def _bridge_fragments(st, league, floor):
    """Share the five floor prizes and one seal prize across leagues 6–8."""
    weekly = st["bridge_weekly"]
    earned = 0
    if floor % 10 == 0 and floor not in weekly["milestones"]:
        weekly["milestones"].append(floor)
        earned += 1 + floor // 10
    if not weekly["seals"] and len(st.get("bridge_marks", {}).get(str(league), {})) == 50:
        weekly["seals"] = True
        earned += 5
    if earned:
        st["fragments"] = st.get("fragments", 0) + earned


def _despair_state(player, today, *, board=False):
    solo = encounters.solo()
    league = _league(player) if solo else 1
    st = player.setdefault("despair", dict(league=league, floor=0, points=0, tries=0, resets=0))
    day = st.setdefault("day", today)
    week = _season(today, _DESPAIR_DAYS)
    if solo:
        # Never change league on an auto-Next request from an unfinished
        # replay. A legacy save may already qualify for another league.
        if board or st["floor"] == 50:
            _bridge_advance(player, st)
        if st["league"] in _BRIDGE_LEVELS:
            _bridge_week(st, week)
    if solo and _season(day, _DESPAIR_DAYS) < week:
        # Guide 187318: weekly Strife scoring. Keep an unfinished solo
        # climb playable, and begin a new run once the last league is done.
        if st["floor"] == 50 and st["league"] >= 5:
            st.update(league=league if st["league"] == 5 else st["league"], floor=0)
        st.update(points=0)
    if day < today:
        st.update(day=today, tries=0, resets=0)
    return st


def _bridge_board(st, battle):
    """Leave the low 16 bits for the original counter.

    Android's fixed list packet has no extension fields. BridgeUI reads the
    optional solo metadata and restores the counter before native binding.
    Flags are display-only. Neither a list request nor a client-supplied
    counter can grant marks or determine the route on an existing ticket.
    """
    if not encounters.solo():
        return st["resets"]
    marks = st.get("bridge_marks", {}).get(str(st["league"]), {})
    pending = 1 + battle.get("bridge_route", 0) if st.get("active") else 0
    claimed = str(st["floor"] + 1) in marks
    return st["resets"] | (pending << 16) | (int(claimed) << 18) | (len(marks) << 19)


def _bridge_award(st, level, floor, route, rank, row):
    """One optional seal per floor per league, including across paid resets."""
    if route not in (1, 2) or not 1 <= rank <= (3 if route == 1 else 4):
        return 0, 0
    marks = st.setdefault("bridge_marks", {}).setdefault(str(level), {})
    if str(floor) in marks:
        return 0, 0
    marks[str(floor)] = route
    # Every fifth seal pays a larger bonus. Calculate from base amounts
    # independently of equipment skills, Strife and native milestone packages.
    rate = 30 if len(marks) % 5 == 0 else 20
    return row["exp"] * rate // 100, row["gold"] * rate // 100


def despair(pid, req, udid):
    p = db.get_player(udid)
    today = int(time.time()) // 86400
    deliver_season_rewards(udid)  # Settle before resetting the scoreboard.
    st = _despair_state(p, today, board=pid == 83101)
    if pid == 83101:
        ranks = despair_ranks(st["league"], p)
        mine = next((r["rank_no"] for r in ranks if r["character_sn"] == p["character_sn"]), 0)
        tries = st["tries"]
        if encounters.solo() and st.get("active") == [270001 + st["floor"], st["league"]] and st.get("start"):
            # comDespairList disables Start at zero remaining tickets.
            # Keep the last ticket selectable while its run is still live.
            # The stored count stays spent, including on expiry or failure.
            tries = min(tries, _despair_rules()["TryCount"] - 1)
        return ok(floor_status=st["floor"], soul_point=st["points"], try_count=tries,
                  reset_count=_bridge_board(st, p.get("battle", {})), league_type=st["league"], remaind_sec=_season_left(today, _DESPAIR_DAYS), my_rank=mine)
    if pid == 83109:
        return ok(rank_list=despair_ranks(int(req.get("league_type") or st["league"]), p))
    if pid == 83111:
        replay = encounters.solo() and st["league"] in _BRIDGE_LEVELS and st["floor"] > 0
        if (not st["tries"] and not replay) or st.get("active"):
            return {"error_code": 1018}
        price = _despair_rules()["ResetGem"]
        if p["currency"]["gem"] < price:
            return {"error_code": 302}
        # DESPAIRRESET refills tickets and resets floors, keeping Strife.
        st.update(tries=0, floor=0, resets=st["resets"]+1)
        return ok(remain_gem=db.adjust_currency(udid, gem=-price)["gem"])
    if pid == 83103:
        # DespairTaskViewer.ViewSection unlocks on 20032 at difficulty 1.
        if encounters.solo() and not _story_cleared(p, 20032):
            return {"error_code": 403}
        index, level = req.get("despair_index"), req.get("despair_lev")
        if type(index) is not int or type(level) is not int:
            return {"error_code": 1018}
        # Only the solo create packet can opt into a challenge. Never change
        # the saved league, quest ID, result packet or consumed ticket count.
        route = 0
        if encounters.solo() and (101 <= level <= 108 or 201 <= level <= 208):
            route, level = divmod(level, 100)
        if level > 5 and (not encounters.solo() or level not in _BRIDGE_LEVELS):
            return {"error_code": 1018}
        row = quests.get_exact(index, level)
        if not row or row["quest_type"] != "Despair" or level != st["league"] or index != 270001 + st["floor"]:
            return {"error_code": 1018}
        if st.get("active") == [index, level] and st.get("start"):
            if encounters.solo():
                if p.get("battle", {}).get("bridge_route", 0) != route:
                    return {"error_code": 1018}
                # WebController replaces Player.Buff before deciding if
                # Echo may enable automatic play, including on a reopen.
                return dict(st["start"], character_buff=get_character_buffs(udid))
            return st["start"]
        if st["tries"] >= _despair_rules()["TryCount"]:
            return {"error_code": 1017}
        points = spawner_index.find_spawners_for_quest(index, None)
        mobs = _build_spawn_monsters_from_spawner_index(row)
        foes = encounters.corrupts(udid, points, row["recommend_level"], required=not mobs)
        if level >= 6 and foes:
            from expansion import bridge_floors
            bridge_floors.arm_rivals(foes, level, index - 270000)
        if not mobs and not foes:
            return {"error_code": 9995}
        # The five Fairy rows for each league progress in ten-floor bands.
        # The serialized FairySpawner controls activation probability locally.
        fairy = 300001 + (level - 1) * 10000 + (index - 270001) // 10
        if (monsters.get(fairy) or {}).get("name") == "Fairy":
            mobs.extend(dict(uid=sp["guid"], spawner_type=1, index=fairy, drop_items=[])
                        for sp in points if sp["type"] == "Fairy")
        start = ok(monster_data=mobs, comrade_data=foes + encounters.allies(udid, points),
                   object_data=_scene_objects(row, points), character_buff=get_character_buffs(udid))
        encounters.begin(p, "despair", row)
        if route:
            p["battle"]["bridge_route"] = route
        st.update(active=[index, level], tries=st["tries"]+1, revives=row["revive_limit"], start=start)
        return start
    if not st.get("active"):
        return {"error_code": 9997}
    if pid == 83113:
        return _despair_consumable(udid, st, req)
    index, level = st["active"]
    route = p.get("battle", {}).get("bridge_route", 0)
    encounters.end(p)
    if pid == 83107:
        return ok(achieve_update_datas=[])
    if (type(req.get("despair_index")) is not int or type(req.get("despair_level")) is not int
            or (req["despair_index"], req["despair_level"]) != (index, level)):
        return {"error_code": 1018}
    row = quests.get_exact(index, level)
    # WebController.RequestSuccessDespair sends SS..D as 1..6.
    # DespairSuccess.SetData rounds the displayed extra souls down.
    rank = req.get("clear_rank", 0)
    if type(rank) is not int or not 0 <= rank <= 6:
        return {"error_code": 9999}
    bonus_percent = (0, 30, 20, 15, 10, 5, 0)[rank]
    slots = []
    advanced = index - 270000 > st["floor"]
    if advanced:
        from . import despair_prizes
        slots = despair_prizes.grant(udid, index, level, st.get("bridge_weekly"))
        if slots is None:
            return {"error_code": 9995}
        st["floor"] += 1
        st["points"] += level + level * bonus_percent // 100
        st["tries"] = 0
        if st["floor"] == 50:
            if level < 5:
                st.update(league=level+1, floor=0)
            elif encounters.solo():
                _bridge_advance(p, st)
        _record_solo_score(st, today, _DESPAIR_DAYS)
    if encounters.solo():
        # DespairSuccess only displays the fixed milestone packages.
        bonuses = reward_skills.bonuses(req, row["exp"], row["gold"])
        if bonuses is None:
            return {"error_code": 9999}
        extra_exp, extra_gold = bonuses.exp, bonuses.gold
        if advanced and route:
            xp, gold = _bridge_award(st, level, index - 270000, route, rank, row)
            extra_exp += xp
            extra_gold += gold
        if advanced and level in _BRIDGE_LEVELS:
            _bridge_fragments(st, level, index - 270000)
    else:
        extra_exp = int(req.get("add_reward_exp", 0))
        extra_gold = int(req.get("add_reward_gold", 0))
        if not (0 <= extra_exp <= 200 and 0 <= extra_gold <= 100):
            return {"error_code": 9999}
    cur = db.adjust_currency(udid, gold=row["gold"]+extra_gold)
    exp = _add_character_exp(udid, row["exp"]+extra_exp)
    return ok(reward_exp=row["exp"], get_exp=extra_exp, remain_exp=exp, reward_gold=row["gold"],
              get_gold=extra_gold, remain_gold=cur["gold"], total_remain_items=slots, achieve_update_datas=[], shop_index=0)


def salvation_ranks(player):
    rows = []
    for p in players(player):
        st = p.get("salvation", {})
        if not encounters.solo() and st.get("day", 0) != int(time.time()) // 86400:
            st = {}
        rows.append(dict(identity(p), win_count=st.get("wins", 0), lose_count=st.get("losses", 0),
                         iswin=st.get("won", False), loop_count=st.get("streak", 0), total_point=st.get("points", 0)))
    rows.sort(key=lambda r: (-r["total_point"], r["character_sn"]))
    for n, entry in enumerate(rows, 1):
        entry["rank"] = n
    return rows


def _salvation_targets(player, results):
    # Salvation.SetMatchList and the two result dialogs have three visible
    # positions. Draw from five local opponents so a loss does not block the
    # daily three-victory achievement. The cards never become player records.
    solo = encounters.solo()
    roster = encounters.npc_cards(player["character_level"], count=5) if solo else players(player)
    targets = []
    for other in roster:
        if other["character_sn"] == player["character_sn"]:
            continue
        gear = other["wear_item"] if solo else other["inventory"]
        head = next((item["item_index"] for item in gear
                     if item.get("item_state") and item_type_num_for_index(item["item_index"]) == 100), 55000)
        key = str(other["character_sn"])
        targets.append(dict(identity(other), head_item_index=head, isplay=key in results,
                            iswin=results.get(key, False), win_point=1, lose_point=0))
    # A daily refresh may otherwise push an unfinished paid opponent
    # out of the three visible buttons. Keep the other choices available.
    active = player["salvation"].get("active") if solo else None
    targets.sort(key=lambda card: (card["isplay"], card["character_sn"] != active))
    return targets


def salvation(pid, req, udid):
    p = db.get_player(udid)
    me = p["character_sn"]
    today = int(time.time()) // 86400
    solo = encounters.solo()
    deliver_season_rewards(udid)  # A new Hunt may precede the next mailbox visit.
    st = p.setdefault("salvation", {"wins": 0, "losses": 0, "points": 0, "results": {}})
    day = st.setdefault("day", today)
    # Guide 187290 gives the Hunt a two-week season. Refresh the solo
    # opponent pool daily for achievement 120002, retaining season scores.
    league = _league(p) if solo else 1
    if day < today:
        st.update(day=today, results={})
        if not solo or _season(day, _HUNT_DAYS) < _season(today, _HUNT_DAYS):
            st.update(wins=0, losses=0, points=0, won=False, streak=0, league=league)
    league = st.setdefault("league", league)
    remaining = _season_left(today, _HUNT_DAYS) if solo else day_left()
    if pid == 80553:
        requested = int(req.get("league_type") or league)
        return ok(rank_list=salvation_ranks(p) if requested == league else [])
    if pid == 80555:
        target = int(req["target_character_sn"])
        index, level = int(req.get("quest_index") or 29700), int(req.get("quest_level") or 1)
        quest = quests.get_exact(index, level)
        points = spawner_index.find_spawners_for_quest(index, ("Corrupt",))
        if not quest or quest["quest_type"] != "Salvation" or not points:
            return {"error_code": 401}
        # SalvationTaskViewer.ViewSection unlocks on 20025 at difficulty 1.
        if solo and not _story_cleared(p, 20025):
            return {"error_code": 403}
        if str(target) in st["results"]:
            return {"error_code": 653}
        if solo:
            visible = _salvation_targets(p, st["results"])[:3]
            if not any(card["character_sn"] == target for card in visible):
                return {"error_code": 601}
        retry = st.get("active") == target and bool(st.get("start"))
        if not solo and retry and st.get("index") == index:
            return st["start"]
        price = int(req["use_bone"])
        if price < 0:
            return {"error_code": 9999}
        if solo or req.get("quest_index"):
            # Salvation.SetPrice derives the shown cost from the current rank.
            rank = next(x["rank"] for x in salvation_ranks(p) if x["character_sn"] == me)
            expected = 1 if rank <= 0 or rank > 100 else 3 if rank > 50 else 4 if rank > 10 else 5
            if price != expected:
                return {"error_code": 9999}
        other = encounters.npc_card(target) if solo else encounters.actor(target)
        if not other or target == me:
            return {"error_code": 601}
        if solo and retry:
            # Salvation.StartSalvation rerolls Util.GetSalvationIndex even
            # on reopening. Rebind the opponent to that scene's spawner
            # without buying another fight or extending the season.
            p["battle"]["quest_index"] = index
            cur = db.get_currency(udid)
        else:
            if price > p["currency"]["bone"]:
                return {"error_code": 317}
            encounters.begin(p, "salvation", quest, until=(today+1)*86400)
            if solo:
                # SalvationMgr.CheckTime immediately returns. The daily
                # roster still resets, but this fight lasts until a result,
                # a different encounter or the actual Hunt season boundary.
                p["battle"]["expires"] = _season_end(today, _HUNT_DAYS)
            st["active"] = target
            cur = db.adjust_currency(udid, bone=-price)
        st["index"] = index
        st["start"] = ok(remain_bone=cur["bone"], character_buff=get_character_buffs(udid),
                         corrupt_data={"uid": points[0]["guid"], "spawner_type": 3, "comrade_data": other})
        return st["start"]
    if pid in (80559, 80561):
        target = st.pop("active", None)
        st.pop("start", None)
        if not target or (encounters.solo() and not encounters.npc_card(target)):
            return {"error_code": 9997}
        encounters.end(p)
        st["streak"] = 1 + (st.get("streak", 0) if st.get("won") == (pid == 80559) else 0)
        st["won"] = pid == 80559
        st["wins" if st["won"] else "losses"] += 1
        st["results"][str(target)] = st["won"]
        gained = 1 if st["won"] else 0
        st["points"] += gained
        if gained:
            _record_solo_score(st, today, _HUNT_DAYS)
    ranks = salvation_ranks(p)
    rank = next(x for x in ranks if x["character_sn"] == me)
    targets = _salvation_targets(p, st["results"])
    if pid == 80551:
        return ok(league_type=league, remain_season_end_sec=remaining, my_rank=rank, salvation_data=targets[:3])
    opponent = next((t for t in targets if t["character_sn"] == target), None)
    if not opponent:
        return {"error_code": 601}
    extra = int(req.get("add_reward_exp", 0)) if st["won"] else 0
    if not 0 <= extra <= 200:
        return {"error_code": 9999}
    if encounters.solo():
        # Hunt awards Faith. A percentage of zero base XP is still zero.
        extra = 0
    return ok(item_index=opponent["head_item_index"], character_name=opponent["character_name"],
              get_fame=gained, reward_fame=0, remain_fame=st["points"], get_exp=extra, reward_exp=0,
              remain_exp=_add_character_exp(udid, extra), salvation_data=targets[:3], achieve_update_datas=[],
              shop_index=0, isbloodyDay=False, issalvationsseasonend=False, remain_season_end_sec=remaining,
              my_rank=rank["rank"])
