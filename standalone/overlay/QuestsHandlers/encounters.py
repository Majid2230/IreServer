"""Scene helpers for equipment, ally and drop data used by multiple game modes."""
from collections import Counter
from functools import lru_cache
import json
import os
import time
from pathlib import Path
from struct import Struct

from player_db import db
from expansion import gear
from WorldUtilities.item_handler import build_inventorydata, item_type_num_for_index, _buy_price_one, grant_box_item
from WorldUtilities.postfriend_handler import other_character


def equipped(card):
    """CorruptSpawner/CompanionSpawner abandon actors missing any of these six slots."""
    parts = {item_type_num_for_index(i["item_index"]) for i in card["wear_item"]}
    return bool(parts.intersection(range(7))) and set(range(100, 105)).issubset(parts)


def actor(sn):
    result = other_character(int(sn))
    card = result.get("character_data")
    if card and equipped(card):
        return card
    return None


@lru_cache(maxsize=1)
def _npc_templates():
    root = os.environ.get("IRE_DB_DATA_DIR", Path(__file__).resolve().parents[1] / "DB_Data")
    path = Path(root, "Android251_Actors.json")
    return json.loads(path.read_text())["templates"] if path.is_file() else []


def _npc(template):
    # These are local, nonpersistent actors. The NPC serials (1–15) are
    # distinct from the player serial space, which starts at 10000.
    gear = [build_inventorydata(dict(inven_sn=n, item_index=idx, item_count=1, item_state=1))
            for n, idx in enumerate(template["gear"], 1)]
    return dict(error_code=0, character_sn=template["id"], character_name=template["name"].split("_")[1],
                character_exp=template["exp"], last_login_date="1970-01-01T00:00:00Z",
                is_login=False, guild_name="", guild_emblem=0, wear_item=gear)


def solo():
    """The Mac player uses the solo profile. Legacy fixture runs can still replay old saves."""
    return os.environ.get("IRE_SOLO", "1") != "0"


_FLOAT32 = Struct("f")


def _single(value):
    return _FLOAT32.unpack(_FLOAT32.pack(value))[0]


def level_rewards(player, row):
    """Match Util.GetPlayerLevelRevise and the Android XP and gold previews."""
    if not solo():
        return row["exp"], row["gold"]
    from expansion import festival
    row=festival.rewards(player,row)
    gap = min(16, max(0, min(player["character_level"], 120) - row["recommend_level"] - 3))
    if not gap:
        return row["exp"], row["gold"]

    # Unity multiplies and adds in single precision before Mathf.Floor.
    # At -60%, for example, a 665 XP rift displays 265 instead of 266.
    revise = _single(-5 * gap / 100)

    def adjusted(amount):
        base = _single(amount)
        return int(_single(base + _single(base * revise)))

    return adjusted(row["exp"]), adjusted(row["gold"])


def npc_card(sn):
    """Never create a database account for a computer-controlled character."""
    for template in _npc_templates():
        if type(sn) is int and template["id"] == sn and 0 < sn < 10000:
            card = _npc(template)
            label = template["name"].removeprefix("NPC_").replace("_02", " II")
            card["character_name"] = "NPC " + label
            return card if equipped(card) else None
    return None


def npc_cards(level, count=5):
    """Order complete original loadouts by distance from the player's level."""
    templates = sorted(_npc_templates(), key=lambda t: (abs(t["level"] - level), t["id"]))
    cards = []
    for template in templates:
        if len(cards) >= count:
            break
        card = npc_card(template["id"])
        if card:
            cards.append(card)
    return cards


# AddFriend contains string aliases, not actor serials. Guide 187171 names
# Morgan. The other four are local pairings with original Android loadouts.
_STORY_BOONS = {
    "NPC_05": 1,   # Morgan
    "NPC_04": 6,   # Weyland
    "NPC_01": 9,   # Lyrius
    "NPC_02": 15,  # Mugen
    "NPC_03": 11,  # Udaeus
}


@lru_cache(maxsize=1)
def _boon_stages():
    from .quests_handler import quests
    return [(f"{index}:{level}", _STORY_BOONS[row["add_friend"]])
            for (index, level), row in sorted(quests.by_key.items()) if row["add_friend"] in _STORY_BOONS]


def pending_boons(player):
    """Derive invitations from actual clears, including interrupted older saves."""
    from .quests_handler import _collect_cleared_map
    cleared = _collect_cleared_map(player.get("quests"))
    answered = player.get("boons", {})
    return [sn for key, sn in _boon_stages() if cleared.get(key) and str(sn) not in answered and npc_card(sn)]


def friend_alert(player):
    return bool(pending_boons(player) if solo() else player.get("friend_req_in"))


def solo_helpers(player):
    # Earned allies retain their serials and cooldowns after a level change.
    # Fill empty slots with nearby NPCs until there are two optional allies.
    answered = player.get("boons", {})
    roster = [card for sn, accept in answered.items() if accept and (card := npc_card(int(sn)))]
    if len(roster) >= 2:
        return roster
    excluded = set(pending_boons(player)) | {int(sn) for sn in answered}
    for card in npc_cards(player["character_level"], len(excluded) + 2):
        if card["character_sn"] not in excluded:
            roster.append(card)
            if len(roster) >= 2:
                break
    return roster


def solo_boons(udid, pid, req):
    from WorldUtilities.postfriend_handler import _friend_card
    player = db.get_player(udid)
    pending = pending_boons(player)
    if pid == 80603:
        return dict(error_code=0, request_data=[_friend_card(npc_card(sn)) for sn in pending])
    if pid == 80609:
        sn, accept = req.get("request_sn"), req.get("is_accept")
        if type(sn) is not int or type(accept) is not bool or sn not in pending:
            return {"error_code": 704 if not npc_card(sn) else 706}
        player.setdefault("boons", {})[str(sn)] = accept
        pending.remove(sn)
        tutorial = player.get("tutorial", {})
        if sn == _STORY_BOONS["NPC_05"] and tutorial.get("index") in (187170, 187171):
            # The UI proceeds on either choice. Never resume at an empty Accept overlay.
            tutorial["index"] = 187172
        # RequestFriendsTabControl refreshes the pending list from friends_data.
        return dict(error_code=0, friends_data=[_friend_card(npc_card(s)) for s in pending],
                    friends_current_count=len(solo_helpers(player)))
    if pid == 80611:
        sn = req.get("character_sn_friend")
        if type(sn) is not int or sn not in {c["character_sn"] for c in solo_helpers(player)}:
            return {"error_code": 704}
        if summon_until(player, sn):
            return {"error_code": 707}
        player.setdefault("boons", {})[str(sn)] = False
        return summon_list(udid)
    return {"error_code": 704}


def allies(udid, spawners, serials=None):
    """Explicit requests must be unique friends who can actually spawn.

    The quest and Despair create packets have no friend selector. Their
    optional tombstone uses one equipped friend if available.
    """
    points = [s for s in spawners if s["type"] == "Companion"]
    player = db.get_player(udid)
    if solo():
        if not points and serials is None:
            return []
        friends = [c["character_sn"] for c in solo_helpers(player)]
    else:
        friends = [db.data["players"][key]["character_sn"] for key in player.get("friends", [])
                   if key in db.data["players"] and db.data["players"][key].get("character_sn")]
    friends = [sn for sn in friends if not summon_until(player, sn)]
    selected = friends if serials is None else serials
    if solo() and serials is None:
        # A tombstone is optional. Explicit rift or expedition selections
        # can use both companions, but one tombstone must cost only one use.
        selected = friends[:1]
    if serials is not None and (not isinstance(serials, list) or len(serials) > len(points)
                                or any(type(sn) is not int or sn not in friends for sn in serials)
                                or len(serials) != len(set(serials))):
        return None
    result = []
    for sn in selected:
        if len(result) == len(points):
            break
        card = npc_card(sn) if solo() else actor(sn)
        if not card:
            if serials is not None:
                return None
            continue
        result.append(dict(uid=points[len(result)]["guid"], spawner_type=4, comrade_data=card))
    return result


@lru_cache(maxsize=1)
def _atone_lookup():
    # The CSV omits Lookup.SkillPoints. tests/test_solo_atone.py exports
    # the positive type-29 values from the supplied 251 Unity item table.
    root = os.environ.get("IRE_DB_DATA_DIR", Path(__file__).resolve().parents[1] / "DB_Data")
    path = Path(root, "Android251_Atone.json")
    return json.loads(path.read_text()) if path.is_file() else {"gear": {}, "shards": {}}


def atone_points(player):
    """Count equipped Atone as AbilityCalculator.GetSkillPoint does, up to 100."""
    lookup = _atone_lookup()
    points = 0
    for slot in player["inventory"]:
        if slot.get("item_state") != 1:
            continue
        # Match 80203, including deterministic minimum rolls on old saves.
        item = build_inventorydata(slot)
        points += lookup["gear"].get(str(item["item_index"]), 0)
        points += sum(lookup["shards"].get(str(s["socket_index"]), 0)
                      for s in item["items_socket"])
        for skill in item["items_skill"]:
            value = skill.get("skill_point")
            if skill.get("skill_index") == 29 and type(value) is int and value > 0:
                points += value
    return min(points, 100)


def corrupts(udid, spawners, level, required=False, *, atone=False):
    """Use distinct local opponents. Corrupt-only Despair floors also work offline."""
    points = [s for s in spawners if s["type"] == "Corrupt"]
    current = db.get_player(udid)
    if solo():
        if not required:
            if not atone or not points:
                return []
            # Local opt-in on a Normal replay. Despair uses all required
            # spawners, while a replay can have at most one NPC opponent.
            points = points[:1]
        helpers = {c["character_sn"] for c in solo_helpers(current)}
        available = [c for c in npc_cards(level, len(points) + len(helpers))
                     if c["character_sn"] not in helpers]
        return [dict(uid=point["guid"], spawner_type=3, comrade_data=card)
                for point, card in zip(points, available)]
    candidates = [p for key, p in db.data["players"].items()
                  if key != udid and key not in current.get("friends", []) and p.get("character_sn")]
    candidates.sort(key=lambda p: abs(p["character_level"] - level))
    result = []
    for opponent in candidates:
        if len(result) >= len(points) or (result and not required):
            break
        card = actor(opponent["character_sn"])
        if card:
            result.append(dict(uid=points[len(result)]["guid"], spawner_type=3, comrade_data=card))
    if required:
        # Local fallback for maps with only CorruptSpawner enemies. The
        # loadouts and EXP are supplied data, the nearest-level choice is local.
        templates = sorted(_npc_templates(), key=lambda t: abs(t["level"] - level))
        for point, template in zip(points[len(result):], templates):
            result.append(dict(uid=point["guid"], spawner_type=3, comrade_data=_npc(template)))
    return result


def loot_budget(*groups):
    """Upper bounds on the pickup totals that QuestRecorder groups by item index."""
    totals = Counter()
    for group in groups:
        for spawn in group:
            for item in [*spawn.get("drop_items", []), spawn.get("parts1_item"),
                         spawn.get("parts2_item"), spawn.get("parts3_item")]:
                if item and item["item_index"] > 0:
                    totals[str(item["item_index"])] += item["item_count"]
    return dict(totals)


def valid_pickups(allowed, drops):
    if not isinstance(drops, list):
        return False
    available = dict(allowed)
    for item in drops:
        if not isinstance(item, dict):
            return False
        key = str(item.get("item_index"))
        count = item.get("item_count")
        if type(count) is not int or not 0 < count <= available.get(key, 0):
            return False
        available[key] -= count
    return True


def grant(udid, entries):
    """Report all changed slots once, even when stacks split or several pickups merge."""
    inventory = db.get_player(udid)["inventory"]
    before = {i["inven_sn"]: i["item_count"] for i in inventory}
    for item in entries:
        # Save direct accessory bonuses and sockets just like a box reward.
        award = grant_box_item if gear.is_regalia(item["item_index"]) or 3090600 <= item["item_index"] <= 3090603 else db.add_item
        award(udid, item["item_index"], item["item_count"])
    return [build_inventorydata(dict(slot, get_item_count=slot["item_count"] - before.get(slot["inven_sn"], 0)))
            for slot in inventory if slot["item_count"] > before.get(slot["inven_sn"], 0)]


def summon_until(player, sn):
    end = player.get("summons", {}).get(str(sn), 0)
    return end if end > time.time() else 0


def summon_list(udid, reset=False):
    """FriendsSection.ResetSummon reads the cost from catalog item 96007."""
    from WorldUtilities.postfriend_handler import friend_list, _date
    player = db.get_player(udid)
    if solo():
        from WorldUtilities.postfriend_handler import _friend_card
        cards = [_friend_card(c) for c in solo_helpers(player)]
        result = dict(error_code=0, friends_data=cards, friends_current_count=len(cards))
    else:
        result = friend_list(udid)
    cards = result["friends_data"]
    if reset:
        if not any(summon_until(player, c["character_sn"]) for c in cards):
            return {"error_code": 1010}
        price = _buy_price_one(96007)
        if price <= 0:
            return {"error_code": 301}
        if player["currency"]["gem"] < price:
            return {"error_code": 302}
        result["remain_gem"] = db.adjust_currency(udid, gem=-price)["gem"]
        if solo():
            for card in cards:
                player.get("summons", {}).pop(str(card["character_sn"]), None)
        else:
            player["summons"] = {}
    for card in cards:
        card["summon_date"] = _date(summon_until(player, card["character_sn"]))
    return result


def record_summons(player, serials):
    """Tip_037 says each boon may be summoned once per 24 hours."""
    if serials:
        expires = int(time.time()) + 86400
        player.setdefault("summons", {}).update({str(sn): expires for sn in serials})


def _companion_ids(active):
    return [r["comrade_data"]["character_sn"] for r in active.get("start", {}).get("comrade_data", [])
            if r["spawner_type"] == 4]


def valid_summons(active, packet):
    # QuestRecorder can only report the companion selected at creation.
    # It records each serial once, following the paid pickup request.
    seen = packet.get("summonedCompanions") or []
    return not seen or (active.get("summon_used") and seen == _companion_ids(active))


def paid_summon(player, active):
    # Campaign, boss and Despair tombstones call UseConsumable at pickup.
    # Crack and Plunder helpers spawn immediately on scene creation instead.
    record_summons(player, _companion_ids(active))
    active["summon_used"] = True


def _expired(battle):
    # PrologueMgr and EndingMgr both suppress the ordinary stage timer.
    if battle.get("mode") == "campaign" and battle.get("quest_index") in (20000, 20063):
        return False
    return battle.get("expires", 0) <= time.time()


def consumable_attempt(player):
    """Only the latest live battle may spend revival or summon resources."""
    if _expired(player.get("battle", {})):
        return None
    mode = player["battle"]["mode"]
    if mode == "campaign":
        return player["quests"].get("active")
    if mode == "boss":
        state = player["world_bosses"][str(player["current_boss"])]
        return state if state.get("active") else None
    if mode == "rift":
        return player["cracks"].get("active")
    if mode in ("salvation", "blood"):
        return player["battle"]
    return None


def end(player):
    """Drop a superseded attempt without closing the underlying rift or deleting results."""
    session = player.pop("battle", {})
    mode = session.get("mode")
    if mode in ("campaign", "gauntlet"):
        player["quests"]["active"] = None
    elif mode == "boss":
        for state in player["world_bosses"].values():
            state["active"] = False
            for key in ("start", "loot", "revives_used", "revive_potions", "summon_used"):
                state.pop(key, None)
    elif mode == "rift":
        player["cracks"].pop("active", None)
    elif mode == "dungeon":
        player["dungeon_state"]["session"] = {}
    elif mode in ("despair", "salvation"):
        state = player[mode]
        for key in ("start", "active", "summon_used"):
            state.pop(key, None)
    elif mode == "blood":
        player.pop("blood_active", None)
        player.pop("blood_start", None)
    elif mode == "plunder":
        from WorldUtilities.postfriend_handler import player_by_sn
        attack = player["exped_state"].pop("battle", None)
        if attack and not attack["retake"] and not attack.get("npc") and not solo():
            target = db.data["players"].get(player_by_sn(attack["sn"]), {})
            slots = target.get("exped_state", {}).get("invaded", {})
            key = str(attack["index"])
            occupant = slots.get(key, {})
            if occupant.get("pending") and occupant["sn"] == player["character_sn"]:
                del slots[key]


def combat_grace():
    """Only an opt-in emulator needs extra wall time for each Unity battle."""
    value = os.environ.get("IRE_CAMPAIGN_GRACE_SECONDS", "0")
    return min(int(value), 3600) if value.isdecimal() and len(value) <= 5 else 0


def begin(player, mode, row, until=None):
    # The Android result packets omit an attempt ID. Keep the existing paid
    # attempt for a retransmission; a different successful start replaces it.
    end(player)
    deadline = int(time.time()) + row["limit_time"]
    # Unity CheckTime counts active play, excluding loading screens, dialogue
    # and pauses. Do not extend rift lifetimes or absolute event cutoffs.
    if mode == "campaign" or solo():
        deadline += combat_grace()
    if until is not None:
        deadline = min(deadline, until)
    player["battle"] = dict(mode=mode, quest_index=row["index"], quest_level=row["level"], expires=deadline)
    from expansion import festival
    festival.snapshot(player)
    if mode == "rift":
        player["battle"]["rift_end"] = until


def reset_revive_clock(player, row):
    """GameMgr.RevivePlayer resets elapsed_time for quest kinds 0,3,5,8,9,11."""
    battle = player.get("battle", {})
    mode = battle.get("mode")
    if not solo() or mode not in ("campaign", "boss", "rift", "dungeon", "despair"):
        return
    if mode == "campaign" and battle["quest_index"] in (20000, 20063):
        return
    deadline = int(time.time()) + row["limit_time"] + combat_grace()
    if mode == "rift":
        # A revive refreshes combat time, never the purchased hour. Recover
        # the absolute cutoff from the open Rift on pre-upgrade solo saves.
        cutoff = battle.get("rift_end")
        if not cutoff:
            cracks = player.get("cracks", {})
            serial = cracks.get("active", {}).get("sn")
            cutoff = next((card["end_ts"] for card in cracks.get("open", [])
                           if card.get("crack_sn") == serial), battle["expires"])
        deadline = min(deadline, cutoff)
    battle["expires"] = deadline


def _solo_retry(player, mode):
    """An old start may include human actors. Preserve its timer, loot and paid entry."""
    if mode == "despair":
        active = player.get("despair")
    elif mode in ("campaign", "boss", "rift"):
        active = consumable_attempt(player)
    else:
        return
    start = (active or {}).get("start", {})
    actors = start.get("comrade_data") or []
    if not actors or all(0 < a["comrade_data"]["character_sn"] < 10000 for a in actors):
        return
    # Explicit rift helpers are optional. Do not spend an NPC summon on a
    # previously selected friend. Campaign and boss tombstones are optional too.
    retained = [a for a in actors if 0 < a["comrade_data"]["character_sn"] < 10000]
    if mode == "rift":
        active["friends"] = [a["comrade_data"]["character_sn"] for a in retained]
    elif mode == "despair":
        # Some floors have only corrupt spawners. Keep their scene bindings.
        used = {a["comrade_data"]["character_sn"] for a in retained}
        cards = iter(c for c in npc_cards(player["character_level"], 15) if c["character_sn"] not in used)
        for actor in actors:
            if actor["spawner_type"] == 3 and actor["comrade_data"]["character_sn"] >= 10000:
                card = next(cards, None)
                if card:
                    retained.append(dict(actor, comrade_data=card))
    start["comrade_data"] = retained


def expire(player):
    """Called before dispatch inside the save transaction."""
    now = int(time.time())
    battle = player.get("battle")
    if battle and _expired(battle):
        end(player)
    elif battle and solo():
        _solo_retry(player, battle["mode"])
    elif not battle:
        # Saves predating scoped attempts can have multiple orphaned
        # active flags and no verifiable end time. Close those flags once.
        # Never revoke progression, paid rift ownership or joined slots.
        orphaned = {
            "campaign": player.get("quests", {}).get("active"),
            "boss": any(s.get("active") for s in player.get("world_bosses", {}).values()),
            "rift": player.get("cracks", {}).get("active"),
            "dungeon": player.get("dungeon_state", {}).get("session"),
            "salvation": player.get("salvation", {}).get("active"),
            "despair": player.get("despair", {}).get("active"),
            "blood": player.get("blood_active"),
            "plunder": player.get("exped_state", {}).get("battle"),
        }
        for mode, active in orphaned.items():
            if active:
                player["battle"] = {"mode": mode}
                end(player)
    if player.get("summons"):
        player["summons"] = {k: t for k, t in player["summons"].items() if t > now}
