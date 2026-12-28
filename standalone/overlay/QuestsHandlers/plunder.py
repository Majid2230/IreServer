"""Local expedition raids. Use only real scene identifiers from the spawner catalog."""
import time as _clock

from player_db import db
from WorldUtilities.item_handler import _buy_price_one, build_inventorydata, single_stack_reward
from WorldUtilities.postfriend_handler import player_by_sn
from . import encounters
from .quests_handler import quests, spawner_index, monsters
from .otherquests_handler import (expedition_task, _ensure_exped_state, _current_expedition,
                                  _grant_expedition_reward, exped)

HOURS = {96020: 6, 96021: 24, 96022: 48, 96023: 72}


def time():
    # Resolve on each call so a clock patched during module import cannot
    # leak into later sessions.
    return _clock.time()


def ok(**data):
    return {"error_code": 0, **data}


def fail(code):
    return {"error_code": code}


# Rows are ordered by the facility symbol's increasing level. The first
# unlocks are level 1 in the local expedition data, while the symbols keep
# their original combat levels. All 52 subsequent grade/level pairs match.
_SYMBOLS = {185010: (2, "GoldMineSymbol", 3, 20), 185020: (3, "CatacombSymbol", 9, 19),
            185030: (4, "RefinerySymbol", 20, 17)}


def symbol(index, grade):
    if index not in _SYMBOLS:
        return None
    kind, name, first_level, count = _SYMBOLS[index]
    total = exped.max_grade(kind)
    if total not in (count, count + 6) or not 1 <= grade <= total:
        return None
    monsters._load()
    rows = [m for m in monsters._ordered if m["resource"] == "PlunderSymbol/" + name]
    if len(rows) != total:
        return None
    row = rows[grade - 1]
    facility = exped.get(kind, grade)
    expected = first_level + 5 * (grade - 1) if grade <= count else 120 + 5 * (grade-count)
    if (not facility or facility["index"] != index or row["level"] != expected
            or facility["require_level"] not in (1, expected)):
        return None
    return row["index"]


def scene(index, grade=1):
    entries = spawner_index.find_spawners_for_quest(index, None)
    result = {kind: [s for s in entries if s["type"].lower() == kind and s.get("guid")]
              for kind in ("corrupt", "companion", "object")}
    facility = symbol(index, grade)
    if (not facility or len(result["object"]) != 1 or not result["corrupt"]
            or result["object"][0].get("script") != "PlunderSpawner"):
        return None
    result["object"] = [dict(result["object"][0], index=facility)]
    return result


def card(player, row, amount):
    return dict(expedition_index=row["index"], expedition_level=row["grade"],
                total_product=amount, isLogin=player.get("is_login", time() - player.get("last_login", 0) < 300),
                **{k: player[k] for k in ("character_sn", "character_exp", "character_name",
                                          "guild_name", "guild_emblem")})


def produced(row, task):
    cycle = max(1, row["play_time"])
    return max(0, cycle - task["remain_sec"]) * row["reward_amount"] // cycle


def _capacity_error(player, row):
    if row["reward_type"].lower() == "item":
        return single_stack_reward(player, row["reward_index"], row["reward_amount"], preview=True)[0]
    return 0


def reward(udid, row, amount):
    if amount and encounters.solo() and row["reward_type"].lower() == "item":
        player = db.get_player(udid)
        error, slot = single_stack_reward(player, row["reward_index"], amount)
        if error:
            return fail(error)
        currency, items = player["currency"], [slot]
    else:
        currency, items = _grant_expedition_reward(udid, {**row, "reward_amount": amount}) if amount else (
            db.get_currency(udid), [])
    # InventoryMgr.AddItem adds the delta to the current stack on the client.
    item = dict(items[0], get_item_count=amount) if items else {"item_index": row["reward_index"], "item_count": 0}
    return dict(expedition_index=row["index"], expedition_level=row["grade"], get_count=amount,
                remain_count=currency.get(row["reward_type"].lower(), item.get("item_count", 0)),
                get_item=build_inventorydata(item))


def _npc_targets(player, row):
    # Solo facilities mirror the player's grade and start with a full cycle
    # of production. PlunderSection auto-selects two eligible companions,
    # so those same NPCs must not also be offered as defenders.
    if not scene(row["index"], row["grade"]):
        return []
    helpers = {a["character_sn"] for a in encounters.solo_helpers(player)}
    return [card(a, row, row["reward_amount"]) for a in encounters.npc_cards(player["character_level"], count=15)
            if a["character_sn"] not in helpers]


def _player_targets(udid, index):
    candidates = []
    for device, target in db.data["players"].items():
        if device == udid or not target.get("character_sn"):
            continue
        other = _current_expedition(device, index)
        if not other or not scene(index, other["grade"]) or not encounters.actor(target["character_sn"]):
            continue
        status = expedition_task(device, other)
        if not status["shield_remain_sec"] and not status["expedition_status"]:
            candidates.append(card(target, other, produced(other, status)))
    return candidates


def _restore_search(state, row, now):
    """Restore exactly the purchased NPC selection once after Android login."""
    index = row["index"]
    battle = state.get("battle", {})
    if battle.get("npc") and battle["index"] == index and battle["end"] > now:
        # Once combat has begun only the saved defender can be resumed.
        ids = [battle["sn"]]
        grade = battle["grade"]
    else:
        ids = state.get("targets", {}).get(str(index))
        grade = state.get("npc_grade")
    if not ids or not grade:
        return []
    offered = exped.get(row["type"], grade)
    return [card(encounters.npc_card(sn), offered, offered["reward_amount"]) for sn in ids]


def defender_status(udid, row):
    if encounters.solo():
        return 0, ""
    key = str(row["index"])
    state = _ensure_exped_state(udid)
    slot = state.get("invaded", {}).get(key)
    if not slot:
        return 0, ""
    if slot.get("pending") and slot["end"] <= time():
        del state["invaded"][key]
        return 0, ""
    return (1 if slot.get("pending") else 2), slot["name"]


def handle(pid, req, udid):
    p = db.get_player(udid)
    st = _ensure_exped_state(udid)
    now = int(time())
    solo = encounters.solo()
    # Never resolve a stored NPC serial as a player or finish a two-player
    # attack in solo mode. Leave earned, unclaimed production intact.
    if st.get("battle") and st["battle"].get("npc", False) != solo:
        del st["battle"]
        if p.get("battle", {}).get("mode") == "plunder":
            encounters.end(p)
    if pid == 82623:
        message = int(req["plunder_message"])
        if not 0 <= message <= 255:
            return fail(9999)
        st["message"] = message
        return ok()
    held = st.setdefault("held", {})
    if pid == 82601:
        tasks = [dict(expedition_index=int(k), expedition_level=v["grade"], total_sec=v["cycle"],
                      remain_sec=max(0, v["end"]-now), shield_remain_sec=0, expedition_status=2,
                      plunder_name=v["name"]) for k, v in held.items()]
        return ok(plunder=tasks, plunder_massage=st.get("message", 0))
    active = st.get("battle") if pid in (82609, 82611) else None
    if pid in (82609, 82611) and not active:
        return fail(9997)
    index = active["index"] if active else int(req["expedition_index"])
    key = str(index)
    row = _current_expedition(udid, index)
    if not row or row["type"] not in (2, 3, 4) or row["index"] != index:
        return fail(9995)
    task = expedition_task(udid, row)
    own = None if solo else st.setdefault("invaded", {}).get(key)
    if pid == 82621:
        item = int(req["item_index"])
        cost = _buy_price_one(item)
        if item not in HOURS or cost <= 0:
            return fail(306)
        if own:
            return fail(1013)
        if p["currency"]["gem"] < cost:
            return fail(302)
        cur = db.adjust_currency(udid, gem=-cost)
        st.setdefault("shields", {})[key] = now + task["shield_remain_sec"] + 3600 * HOURS[item]
        return ok(expedition=expedition_task(udid, row), remain_gem=cur["gem"])
    if pid == 82619:
        if not own or own.get("pending"):
            return fail(1001)
        enemy = db.get_player(player_by_sn(own["sn"]))
        return ok(plunder_data=card(enemy, row, row["reward_amount"]),
                  plunder_massage=enemy["exped_state"].get("message", 0),
                  is_retake=own.get("attempted", False) or own["end"] <= now)
    if pid == 82617:
        if not own or own.get("pending") or req["plunder_name"] != own["name"]:
            return fail(1014)
        if own["end"] > now:
            return fail(1007)
        del st["invaded"][key]
        st["last_collect"][str(row["type"])] = own["end"]
        return ok(expedition=expedition_task(udid, row))
    if pid == 82615:
        if key not in held:
            return fail(1015)
        if held[key]["end"] > now:
            return fail(1007)
        claim = held[key]
        awarded = exped.get(row["type"], claim["grade"])
        if solo and (error := _capacity_error(p, awarded)):
            return fail(error)
        del held[key]
        return ok(**reward(udid, awarded, claim["amount"]))
    if pid == 82603:
        if key in held:
            return fail(1006)
        # SearchTarget and Research send identical packets. Reopen the saved
        # offer once, then an explicit refresh rotates and charges normally.
        if solo and st.pop("restore_search", False):
            saved = _restore_search(st, row, now)
            if saved:
                return ok(target_list=saved, remain_gold=p["currency"]["gold"],
                          remain_bone=p["currency"]["bone"], expedition=task)
        # Avoid charging the search fee for scenes the supplied data cannot populate.
        if not scene(index):
            return fail(1001)
        candidates = _npc_targets(p, row) if solo else _player_targets(udid, index)
        if not candidates:
            return fail(1001)
        for currency, code in (("gold", 303), ("bone", 317)):
            if p["currency"][currency] < row["plunder_"+currency]:
                return fail(code)
        if solo and (error := _capacity_error(p, row)):
            return fail(error)
        cur = db.adjust_currency(udid, gold=-row["plunder_gold"], bone=-row["plunder_bone"])
        if solo and p.get("battle", {}).get("mode") == "plunder":
            # A newly purchased search supersedes the pending defender.
            encounters.end(p)
        st.setdefault("shields", {}).pop(key, None)
        offset = st.get("cursor", 0) % len(candidates)
        choices = (candidates[offset:] + candidates[:offset])[:5]
        st["cursor"] = offset + len(choices)
        st["targets"] = {key: [c["character_sn"] for c in choices]}
        if solo:
            # Freeze the quoted facility through upgrades, reloads and retries.
            st["npc_grade"] = row["grade"]
        else:
            st.pop("npc_grade", None)
        return ok(target_list=choices, remain_gold=cur["gold"], remain_bone=cur["bone"],
                  expedition=expedition_task(udid, row))
    if pid == 82605:
        sn = req.get("target_character_sn")
        retake = bool(req.get("is_retake"))
        if type(sn) is not int or sn <= 0 or (solo and retake):
            return fail(1001)
        friends = req.get("friends")
        if friends is None:
            friends = []
        if not isinstance(friends, list) or any(type(friend) is not int for friend in friends):
            return fail(1002)
        prior = st.get("battle", {})
        if prior.get("end", 0) > now:
            if (prior.get("start") and prior["index"] == index and prior["sn"] == sn and
                    prior["retake"] == retake):
                if prior.get("friends", []) != friends:
                    if not solo or not p.get("battle", {}).get("android_resume"):
                        return fail(1005)
                    # The new friends panel auto-selects from the ready list.
                    # Never replace, reset or spend the party already paid for.
                    mapping = scene(index, prior["grade"])
                    if (not mapping or sn in friends or len(friends) > 2
                            or encounters.allies(udid, mapping["companion"], friends) is None):
                        return fail(1002)
                if solo:
                    return dict(prior["start"], eco_buff_remain_sec=max(0, st["buffs"]["eco_end_ts"] - now))
                return prior["start"]
            return fail(1005)
        if retake and (not own or own.get("pending") or own["sn"] != sn or own["end"] <= now):
            return fail(1001)
        if not retake and (sn not in st.get("targets", {}).get(key, []) or key in held
                           or solo != ("npc_grade" in st)):
            return fail(1001)
        if solo:
            row_to_raid = exped.get(row["type"], st["npc_grade"])
            defender = encounters.npc_card(sn)
        else:
            device = player_by_sn(sn)
            if not device or device == udid:
                return fail(1001)
            other_state = _ensure_exped_state(device)
            if retake:
                if own.get("attempted"):
                    return fail(1009)
                own["attempted"] = True
                row_to_raid = row
            else:
                row_to_raid = _current_expedition(device, index)
                if not row_to_raid:
                    return fail(1001)
                status = expedition_task(device, row_to_raid)
                if status["shield_remain_sec"] or status["expedition_status"]:
                    return fail(1003)
            defender = encounters.actor(sn)
        if not row_to_raid or not defender:
            return fail(1001)
        if solo and (error := _capacity_error(p, row_to_raid)):
            return fail(error)
        mapping = scene(index, row_to_raid["grade"])
        if not mapping:
            return fail(1001)
        if len(friends) > min(2, len(mapping["companion"])) or len(set(friends)) != len(friends):
            return fail(1002)
        helpers = encounters.allies(udid, mapping["companion"], friends)
        if helpers is None or sn in friends:
            return fail(1010)
        quest = quests.get_exact(index, 1)
        encounters.begin(p, "plunder", quest)
        end = p["battle"]["expires"]
        encounters.record_summons(p, friends)
        if not retake:
            if not solo:
                other_state.setdefault("invaded", {})[key] = {
                    "pending": True, "end": end, "sn": p["character_sn"], "name": p["character_name"]}
            st.pop("targets", None)
            st.pop("npc_grade", None)
            st.pop("restore_search", None)
        st["battle"] = dict(index=index, sn=sn, retake=retake, end=end, grade=row_to_raid["grade"], npc=solo)
        actors = [dict(uid=mapping["corrupt"][0]["guid"], spawner_type=3, comrade_data=defender), *helpers]
        start = ok(expedition_index=index, expedition_level=row_to_raid["grade"], comrade_data=actors,
                  object_data=[dict(uid=s["guid"], spawner_type=5, index=int(s["index"])) for s in mapping["object"]],
                  eco_buff_remain_sec=max(0, st["buffs"]["eco_end_ts"] - now))
        st["battle"].update(friends=friends, start=start)
        return start
    if not active:
        return fail(9999)
    del st["battle"]
    encounters.end(p)
    if solo:
        target = active["start"]["comrade_data"][0]["comrade_data"]
    else:
        device = player_by_sn(active["sn"])
        if not device:
            return fail(9997)
        target = db.get_player(device)
        other_state = _ensure_exped_state(device)
        taken = other_state.get("invaded", {}).get(key)
        if not active["retake"] and (not taken or not taken.get("pending") or taken["sn"] != p["character_sn"]):
            return fail(9997)
    if pid == 82611:
        if not solo and not active["retake"]:
            del other_state["invaded"][key]
        return ok(achieve_update_datas=[])
    if active["end"] <= now:
        return fail(9997)
    if active["retake"]:
        if not own or own["end"] <= now or key not in other_state.get("held", {}):
            return fail(1004)
        amount = row["reward_amount"] // 2
        other_state["held"][key].update(amount=row["reward_amount"]-amount, end=now)
        del st["invaded"][key]
        st["last_collect"][str(row["type"])] = now
    else:
        if solo:
            row = exped.get(row["type"], active["grade"])
            if error := _capacity_error(p, row):
                return fail(error)
            amount = row["reward_amount"]
        else:
            row = _current_expedition(device, index)
            amount = produced(row, expedition_task(device, row))
            taken.update(pending=False, end=now + row["play_time"])
            other_state["last_collect"][str(row["type"])] = now
        end = now + row["play_time"]
        held[key] = dict(grade=row["grade"], end=end, cycle=row["play_time"], amount=row["reward_amount"],
                         name=target["character_name"])
    return ok(**reward(udid, row, amount), achieve_update_datas=[], shop_index=0,
              defender_character_name=target["character_name"], isplunder=not active["retake"])
