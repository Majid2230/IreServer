"""Private-server Mot raids, using the supplied scene bindings and local balance tables.

The client picks its difficulty for each attempt. All members deplete one shared
HP pool. The dispatcher holds db.packet() across each operation.
"""
from bisect import bisect_right
from functools import lru_cache
import random

from player_db import _item_stack_limit, _level_starts
from QuestsHandlers import encounters
from QuestsHandlers.otherquests_handler import get_character_buffs
from QuestsHandlers.quests_bosscrack_handler import _empty_itemdata, _itemdata_entry, _limit_boss_pickups
from QuestsHandlers.quests_handler import spawner_index
from QuestsHandlers.raid_rules import MOT, MOT_PERIOD, MOT_PRIZES, guild_rows
from .guilds import MEMBER, OFFICER, error, ok
from .item_handler import build_inventorydata

PLAY, SUCCESS, FAIL = 1, 2, 3

# Chests, tribute, Deathly Set box percent, identical in the preview and settlement.
MOT_BOXES = (160020, 160021, 160022)


def _record_mot(raid, session, record, row, credited):
    """Credit actual raid HP once. A large last strike cannot change earlier work."""
    maximum = row["TotalHealthPoint"]
    actual = min(credited, max(0, maximum-raid["damage"]))
    step = session["mot_step"]
    damage = record.setdefault("mot_damage", [0, 0, 0])
    damage[step-1] += actual
    if actual+raid["damage"] < maximum:
        return
    # Old saves lack a breakdown. Unknown past damage counts only toward Step 1.
    earned = 3 if 2*damage[2] >= maximum else 2 if 2*sum(damage[1:]) >= maximum else 1
    _chests, _tribute, chance = MOT_PRIZES[earned]
    record["mot_earned"] = earned
    record["mot_bonus"] = (random.choice(MOT_BOXES) if chance and
                           random.randrange(100) < chance else 0)


def _bonus_mail(player, record, now):
    if record.get("mot_bonus") in MOT_BOXES:
        from expansion.books import _mail
        _mail(player, record["mot_bonus"], 1, now, "Mot Deathly Set")


def preview(player, packet):
    """Read-only preview for the native difficulty picker and single-item result panel."""
    from .guilds import visible_guilds
    if (set(packet) != {"profile", "character", "step", "action"} or
            any(type(packet[k]) is not int for k in ("step", "action", "character")) or
            packet["action"] != 0 or packet["character"] != player["character_sn"]):
        raise ValueError("Invalid Mot request")
    guild = visible_guilds(player).get(str(player.get("guild_sn",0)))
    if not guild:
        raise ValueError("Guild required")
    step = packet["step"]
    raid = guild.get("raid", {})
    if step in MOT_PRIZES:
        chests, fame, chance = MOT_PRIZES[step]
        return f"P|{step}|{chests}|{fame}|{chance}"
    if step!=0 or raid.get("index")!=MOT or raid.get("status")!=SUCCESS:
        return "N"
    record = raid["players"].get(str(player["character_sn"]), {})
    earned = record.get("mot_earned")
    if earned not in MOT_PRIZES:
        return "N"  # Keep the original panel for an old completed raid.
    count, fame, _chance = MOT_PRIZES[earned]
    return f"R|{earned}|{count}|{fame}|{record.get('mot_bonus',0)}"



@lru_cache(maxsize=2)
def catalog(directory, *, solo_raid=False):
    raids = guild_rows(directory, "GuildRaid", solo_raid=solo_raid)
    rewards = guild_rows(directory, "GuildRaidReward", solo_raid=solo_raid)
    return ({(r["RaidIndex"], r["Difficulty"]): r for r in raids},
            {r["RewardIndex"]: r for r in rewards})


def stats(raid, serial):
    return raid["players"].setdefault(serial, dict(plays=0, summons=0, attack=0, help=0,
                                                   claimed=False, closed=False))


def points(record):
    return record["attack"] + record["help"]


def _solo_helpers(player):
    # The summon picker is distinct from the guild roster and contribution board.
    return {str(card["character_sn"]): card for card in encounters.solo_helpers(player)}


def _last_attempt(raid, record, player, rows, now):
    """Validate the saved attempt before Android checks either Start button."""
    session = record.get("session")
    if not session:
        return None
    if not encounters.solo():
        if session.get("solo"):
            del record["session"]
        return None
    battle = player.get("battle", {})
    if (not session.get("solo") or
            raid["status"] != PLAY or session.get("until", 0) <= now
            or battle.get("mode") != "raid" or battle.get("expires", 0) <= now
            or battle.get("quest_index") != raid["index"]
            or battle.get("quest_level") != session["level"]):
        # A superseding stage, expired marker or profile change consumes the
        # play. The old guild session cannot grant a retry or a late finish.
        del record["session"]
        return None
    limit = rows[raid["index"], session["level"]]["LimitBattleCount"]
    return session if session.get("start") and record["plays"] == limit else None


def members(guild, raid, players, now, for_battle, me, retry):
    if for_battle and encounters.solo():
        # Android displays spwan_count / LimitHelpChance, independent of a
        # friend's ordinary campaign summon cooldown.
        used = raid.get("npc_summons", {})
        if retry:
            # The picker selects up to two by level. Only the party already
            # charged for this last fight can resume it, including an empty one.
            cards = [actor["comrade_data"] for actor in retry["start"]["comrade_data"]]
            offered = {str(card["character_sn"]): card for card in cards}
            used = {key: max(0, used.get(key, 0) - 1) for key in offered}
        else:
            offered = _solo_helpers(players[me])
        return [dict(character_sn=int(key), character_name=card["character_name"],
                     character_level=bisect_right(_level_starts(), card["character_exp"]),
                     grade=MEMBER, islogin=False, spwan_count=used.get(key, 0))
                for key, card in offered.items()]
    result = []
    for key, member in guild["members"].items():
        if for_battle and key == me:
            continue
        player, record = players[key], stats(raid, key)
        row = dict(character_sn=int(key), character_name=player["character_name"],
                   character_level=player["character_level"], grade=member["grade"])
        if for_battle:
            row.update(spwan_count=record["summons"], islogin=0 <= now - player.get("last_login", 0) < 300)
        else:
            row.update(attack_point=record["attack"], help_point=record["help"])
        result.append(row)
    return result


def _mot_window(guild, raid, row, now):
    """Share one deadline between play, results and the next solo summon."""
    if (not encounters.solo() or raid["index"] != MOT or
            row["BattleEndTimer"] != MOT_PERIOD or "mot_ready_at" in raid):
        return
    if raid["status"] == PLAY:
        # An older paid run keeps its damage, party and remaining attempts.
        # The upgrade can shorten the window once, never renew an expired run.
        ready = min(raid["expires"], now + MOT_PERIOD)
    else:
        # Old results lasted a day from the actual victory or timeout.
        finished = raid["expires"] - 86400
        ready = finished + (MOT_PERIOD if raid["status"] == SUCCESS else 0)
        guild["raid_next_at"] = ready
    raid["mot_ready_at"] = raid["expires"] = ready


def end(guild, raid, row, status, now):
    raid.update(status=status, expires=raid.get("mot_ready_at", now + row["RaidEndTimer"]))
    guild["raid_next_at"] = raid.get("mot_ready_at", now + row["ResummonTimer"])
    for record in raid["players"].values():
        record.pop("session", None)


def info(guild, raid, me, now, index, retry):
    cooldown = max(0, guild.get("raid_next_at", 0) - now)
    result = ok(raid_type=0, raid_boss_index=0, minus_boss_hp=0, boss_spawn=[],
                remain_play_sec=0, play_count=0, getrewad=False, my_rank=0,
                attack_point=0, help_point=0)
    if raid:
        record = stats(raid, me)
        if not record["closed"]:
            ranked = sorted((s for s in guild["members"] if points(stats(raid, s)) > 0),
                            key=lambda s: (-points(stats(raid, s)), int(s)))
            result.update(raid_type=raid["status"], raid_boss_index=raid["index"],
                          minus_boss_hp=raid["damage"], remain_play_sec=max(0, raid["expires"] - now),
                          # The last paid attempt is still playable. Only the
                          # menu count changes. The saved counter stays spent.
                          play_count=record["plays"] - (1 if retry else 0), getrewad=record["claimed"],
                          attack_point=record["attack"], help_point=record["help"],
                          my_rank=ranked.index(me) + 1 if me in ranked else 0)
        else:
            cooldown = max(cooldown, raid["expires"] - now)
    if cooldown:
        result["boss_spawn"] = [dict(boss_index=index, remain_sec=cooldown)]
    return result


def create(udid, guild, raid, req, row, record, me, now, player):
    if raid["status"] != PLAY:
        return error(1057)
    solo = encounters.solo()
    requested = req.get("friends")
    if requested is None:
        requested = []
    if not isinstance(requested, list) or len(requested) > 2:
        return error(9999)
    if any(type(sn) is not int for sn in requested):
        return error(1122)
    session = record.get("session", {})
    if session.get("until", 0) > now:
        if (solo and session.get("solo") and session.get("start") and
                session["level"] == row["Difficulty"] and
                # GuildRaidTabControl re-sorts by level on every opening.
                sorted(map(str, requested)) == sorted(session["helpers"])):
            return dict(session["start"], character_buff=get_character_buffs(udid))
        return error(1051)
    if record["plays"] >= row["LimitBattleCount"]:
        return error(1053)
    scene = spawner_index.find_spawners_for_quest(raid["index"], None)
    companions = [s for s in scene if s["type"] == "Companion"]
    bosses = {s["name"]: s["guid"] for s in scene if s["type"] == "Boss"}
    if len(requested) > len(companions):
        return error(9999)
    offered = _solo_helpers(player) if solo else guild["members"]
    helpers, allies = [], []
    for sn, point in zip(requested, companions):
        key = str(sn)
        if key == me or key in helpers or key not in offered:
            return error(1122)
        used = raid.get("npc_summons", {}).get(key, 0) if solo else stats(raid, key)["summons"]
        if used >= row["LimitHelpChance"]:
            return error(1055)
        card = offered[key] if solo else encounters.actor(sn)
        if not card:
            return error(1116)
        helpers.append(key)
        allies.append(dict(uid=point["guid"], spawner_type=4, comrade_data=card))

    # The 251 scene contains a mounted phase and a second, dismounted phase.
    # SystemData_Monster lists three consecutive grades per phase.
    quantity = row["Difficulty"] if solo and raid["index"] == MOT else 1
    actors = []
    for phase, (name, first) in enumerate((("[Boss] HorseRider", 179900), ("[Boss] Falsegod", 179903))):
        if name not in bosses:
            return error(9995)
        loot = [_itemdata_entry(idx, quantity) for idx in row["DropItems"][phase::2]]
        # Only the dismounted model has three breakable part rolls. Each
        # pickup must resolve to a real item in DropItem.PickUp.
        parts = [_itemdata_entry(idx, quantity) for idx in row["DropItems"]] if phase else [_empty_itemdata()] * 3
        if len(parts) != 3:
            return error(9995)
        actors.append(dict(uid=bosses[name], spawner_type=2, index=first + row["Difficulty"] - 1,
                           drop_items=loot, parts1_item=parts[0], parts2_item=parts[1], parts3_item=parts[2]))
    _limit_boss_pickups(actors)
    record["plays"] += 1
    for helper in helpers:
        if solo:
            counts = raid.setdefault("npc_summons", {})
            counts[helper] = counts.get(helper, 0) + 1
        else:
            stats(raid, helper)["summons"] += 1
    # Include scene loading and a short return window around the in-game timer.
    timer = row["IngameBattleTimer"] + 120
    stage = ok(boss_index=raid["index"], boss_level=row["Difficulty"], boss_data=actors,
               comrade_data=allies, character_buff=get_character_buffs(udid))
    session = record["session"] = dict(level=row["Difficulty"], helpers=helpers,
                                       until=min(raid["expires"], now + timer), loot=encounters.loot_budget(actors))
    if solo:
        # Use the same single active battle and loading allowance as other
        # Unity modes, while keeping the guild's absolute deadline.
        battle = dict(index=raid["index"], level=row["Difficulty"], limit_time=timer)
        encounters.begin(player, "raid", battle, until=raid["expires"])
        session.update(solo=True, start=stage, until=player["battle"]["expires"])
        if raid["index"] == MOT:
            session["mot_step"] = row["Difficulty"]
    return stage


def finish(udid, guild, raid, req, row, record, now):
    session = record.get("session")
    if raid["status"] != PLAY or not session or session["until"] <= now:
        return error(1057)
    damage = req.get("attack_damage")
    drops, helpers = req.get("items_drop") or [], req.get("helper") or []
    if (type(damage) is not int or not 0 <= damage <= 2147483647
            or not isinstance(helpers, list) or not encounters.valid_pickups(session["loot"], drops)):
        return error(9999)
    assists = {}
    for item in helpers:
        if not isinstance(item, dict):
            return error(9999)
        sn, value = item.get("character_sn"), item.get("attack_damage")
        key = str(sn)
        if (type(sn) is not int or key not in session["helpers"] or key in assists
                or type(value) is not int or value < 0):
            return error(9999)
        assists[key] = value
    # WebController.FinishRaid already includes helpers in attack_damage.
    if sum(assists.values()) > damage:
        return error(9999)
    credited = min(damage, row["MaxContribution"])
    if not session.get("solo"):
        for key, value in assists.items():
            stats(raid, key)["help"] += value * credited // max(1, damage)
    # GuildRaidEnd subtracts the recorder's entire last hit sum to display
    # previous damage. Overkill counts on that screen, but not for rewards.
    total = record.get("total_damage", record["attack"]) + damage
    if session.get("solo"):
        record["total_damage"] = min(2147483647, total)
    if session.get("solo") and raid["index"] == MOT and "mot_step" in session:
        _record_mot(raid, session, record, row, credited)
    record["attack"] += credited
    del record["session"]
    raid["damage"] = min(row["TotalHealthPoint"], raid["damage"] + credited)
    if raid["damage"] >= row["TotalHealthPoint"]:
        end(guild, raid, row, SUCCESS, now)
    return ok(total_damage=record["total_damage"] if session.get("solo") else record["attack"],
              total_remain_items=encounters.grant(udid, drops),
              achieve_update_datas=[])


def _award_chests(player, index, count):
    # Res_GuildRaidReward has one InventoryData field. Filling a partial stack
    # and putting the rest in a second slot would leave Android out of sync.
    limit = _item_stack_limit(index)
    if not 0 < count <= limit:
        return error(304)
    inventory = player["inventory"]
    slot = next((s for s in inventory if s["item_index"] == index and not s.get("item_state")
                 and s["item_count"] + count <= limit), None)
    if slot is None:
        if len(inventory) >= player["inven_index"]:
            return error(324)
        slot = dict(inven_sn=player["next_inven_sn"], item_index=index, item_count=0,
                    item_state=0, is_lock=False)
        player["next_inven_sn"] += 1
        inventory.append(slot)
    slot["item_count"] += count
    return ok(reward_item=build_inventorydata(dict(slot, get_item_count=count)))


def _prize(raid, record, reward):
    if raid["status"] != SUCCESS or record["attack"] < reward["RewardCondition_Group5"]:
        return None
    if raid["index"] == MOT and record.get("mot_earned") in MOT_PRIZES:
        count, fame, _chance = MOT_PRIZES[record["mot_earned"]]
        return reward["RewardItemIndex_Group1"], count, fame
    group = next(i for i in range(1, 6) if points(record) >= reward[f"RewardCondition_Group{i}"])
    return (reward[f"RewardItemIndex_Group{group}"], reward[f"RewardItemAmount_Group{group}"],
            reward[f"RewardGuildFame_Group{group}"])


def _settle_mot(guild, raid, reward, me, player, now):
    # A kill in the final seconds must still pay out even if the player
    # cannot reach Claim before the next window. Cleanup and mail are atomic.
    record = raid["players"].get(me)
    if not record or record["claimed"]:
        return
    prize = _prize(raid, record, reward)
    if prize:
        from expansion.books import _mail
        item, count, fame = prize
        _mail(player, item, count, now, "Mot Guild Raid")
        _bonus_mail(player, record, now)
        guild["members"][me]["contribution"] += fame
        record["claimed"] = True


def handle(pid, req, udid, guild, players, me, now, directory):
    rows, rewards = catalog(directory, solo_raid=encounters.solo())
    raid = guild.get("raid")
    if raid:
        row = rows[raid["index"], 1]
        _mot_window(guild, raid, row, now)
        if raid["status"] == PLAY and now >= raid["expires"]:
            end(guild, raid, rows[raid["index"], 1], FAIL, raid["expires"])
        if now >= raid["expires"]:
            if "mot_ready_at" in raid and encounters.solo():
                _settle_mot(guild, raid, rewards[row["RewardIndex"]], me, players[me], now)
            # GuildRaidTabControl.CheckResultTimer enables End only at zero.
            # Let that click close this result before automatic cleanup.
            if pid == 84185 and encounters.solo():
                index, level = int(req["boss_index"]), int(req["boss_level"])
                if index != raid["index"] or (index, level) not in rows:
                    return error(9995)
                del guild["raid"]
                return ok()
            del guild["raid"]
            raid = None
    retry = None
    if raid:
        record = stats(raid, me)
        player = players[me]
        retry = _last_attempt(raid, record, player, rows, now)
    if pid == 84181:
        return info(guild, raid, me, now, 750000, retry)
    if pid == 84183:
        if guild["members"][me]["grade"] > OFFICER:
            return error(1110)
        index, level = int(req["boss_index"]), int(req["boss_level"])
        row = rows.get((index, level))
        if not row:
            return error(9995)
        if raid or guild.get("raid_next_at", 0) > now:
            return error(1051)
        if guild["coin"] < row["SummonPrice"]:
            return error(1109)
        guild["coin"] -= row["SummonPrice"]
        guild["raid"] = dict(index=index, status=PLAY, damage=0, players={},
                             expires=now + row["BattleEndTimer"])
        _mot_window(guild, guild["raid"], row, now)
        return ok(remain_guild_coin=guild["coin"])
    if not raid:
        return error(1056 if pid == 84195 else 1057)
    if record["closed"]:
        return error(1056)
    if pid in (84187, 84189):
        return ok(mem_list=members(guild, raid, players, now, pid == 84187, me, retry))
    if pid == 84193:
        level = record.get("session", {}).get("level", 1)
        result = finish(udid, guild, raid, req, rows[raid["index"], level], record, now)
        if encounters.solo() and not result["error_code"]:
            encounters.end(player)
        return result
    index, level = int(req["boss_index"]), int(req["boss_level"])
    if index != raid["index"] or (index, level) not in rows:
        return error(9995)
    if pid == 84191:
        return create(udid, guild, raid, req, rows[index, level], record, me, now, player)
    # Result screens use difficulty 1 even if members fought at another grade.
    reward = rewards[rows[index, 1]["RewardIndex"]]
    prize = _prize(raid, record, reward)
    if pid == 84195:
        if not prize or record["claimed"]:
            return error(1056)
        item, count, fame = prize
        result = _award_chests(player, item, count)
        if result["error_code"]:
            return result
        _bonus_mail(player, record, now)
        guild["members"][me]["contribution"] += fame
        record["claimed"] = True
        return result
    if pid == 84185:
        if raid["status"] == PLAY or (prize and not record["claimed"]):
            return error(1058)
        record["closed"] = True
        if all(not r["attack"] or r["closed"] for s, r in raid["players"].items() if s in guild["members"]):
            del guild["raid"]
        return ok()
    return error(9999)
