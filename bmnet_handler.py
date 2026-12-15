# bmnet_handler.py
from typing import Dict, Any
from player_db import db, inventory_tier_for_capacity
import os
from Shop_Handler import build_myshop_info, buy_shop_item_response, blackmarket_list_response, blackmarket_refresh_response  # export exists via __init__.py
from QuestsHandlers import *
from WorldUtilities import *
from WorldUtilities import daily, arena
from WorldUtilities.item_handler import _entry_inven_sn, deliver_package_milestones
# Explicit aliases to AVOID shadowing by wildcard imports above:
from QuestsHandlers.otherquests_handler import (
    get_character_buffs as world_get_character_buffs,
)
from QuestsHandlers import challenges, encounters, otherquests_handler as activities
from QuestsHandlers.world_handler import handle_worldzone_world as world_handle_worldzone

def _ok_base(): return {"error_code": 0, "result": 0, "success": True, "status": 0}


def _packet_inven_sn(payload: Dict[str, Any], default: int = 0) -> int:
    """Extract an inventory serial number from varied client field names."""
    return _entry_inven_sn(payload, default)



def _resolve_quest_context(udid: str, inner_in: Dict[str, Any]) -> Tuple[int, int, int]:
    """
    Returns (quest_index, quest_level, clear_star).
    Falls back to the player's active quest if the packet didn't carry index/level.
    Derives clear_star from 'quest' boolean array if not explicitly provided.
    """
    # 1) Try explicit fields from the packet
    qidx = int(inner_in.get("quest_index")
               or inner_in.get("questid")
               or inner_in.get("index")
               or 0)
    qlv  = int(inner_in.get("quest_level")
               or inner_in.get("level")
               or 1)

    # 2) Fallback to active quest if missing/zero
    if qidx <= 0:
        with db.lock:
            p = db.get_player(udid)
            act = (p.get("quests") or {}).get("active") or {}
            qidx = int(act.get("quest_index") or 0)
            qlv  = int(act.get("quest_level") or qlv or 1)

    # 3) Clear star
    star = int(inner_in.get("clear_star") or inner_in.get("star") or 0)
    if star <= 0:
        # Many clients send an array of booleans for sub-quests.
        qflags = inner_in.get("quest")
        if isinstance(qflags, list):
            try:
                star = min(3, sum(1 for v in qflags if bool(v)))
            except Exception:
                star = 0
    # Clamp 0..3
    star = max(0, min(3, star))
    return qidx, qlv, star


def _grant_items_drop(udid: str, drops: Any) -> List[Dict[str, Any]]:
    """
    Persist client-reported drop items into inventory.
    Returns the list of newly created inventory slots.
    """
    granted: List[Dict[str, Any]] = []
    for rec in (drops or []):
        try:
            idx = int(rec.get("item_index") or rec.get("index") or 0)
            cnt = int(rec.get("item_count") or rec.get("count") or 0)
        except Exception:
            idx, cnt = 0, 0
        if idx > 0 and cnt > 0:
            slot = db.add_item(udid, idx, cnt, equipped=False)
            granted.append(build_inventorydata(slot))
    return granted


def _apply_extra_reward_deltas(udid: str, inner_in: Dict[str, Any], out: Dict[str, Any]) -> None:
    """
    Apply additional deltas supplied by the client (exp/gold/bone).
    Updates 'out' so the client sees the final values.
    """
    extra_gold = int(inner_in.get("add_reward_gold", 0) or 0)
    extra_bone = int(inner_in.get("add_reward_bone", 0) or 0)
    extra_exp  = int(inner_in.get("add_reward_exp", 0)  or 0)

    if extra_gold or extra_bone:
        cur = db.adjust_currency(udid, gold=extra_gold, bone=extra_bone)
        out["remain_gold"] = int(cur.get("gold", 0))
        out.setdefault("remain_gem", int(cur.get("gem", 0)))

    if extra_exp:
        with db.lock:
            p = db.get_player(udid)
            p["character_exp"] = int(p.get("character_exp", 0)) + max(0, extra_exp)
            db._save()
            out["character_exp"] = int(p["character_exp"])
            
def _login_character(udid: str) -> Dict[str, Any]:
    return db.snapshot_character_data(udid)


TRADE_TYPES = {"None": -1, "Gold": 0, "Gem": 1, "Bone": 2, "Pay": 3, "Item": 4, "Mileage": 5}
MATCH_TYPES = {"None": 0, "FriendshipMatch1": 1, "DeathMatch2": 10, "DeathMatch3": 11}


def _enum_value(value, members):
    """JsonFx in the original APK writes enum names. Legacy capture tools use integers."""
    if isinstance(value, str) and value in members:
        return members[value]
    return int(value)


def _push_data(player):
    """Return exactly the two MyPushAgreeData flags, including for older saves."""
    saved = player.get("push_data")
    if not isinstance(saved, dict):
        saved = {}
    return {key: saved.get(key, True) in (True, "true", "True", "1")
            for key in ("push_all", "push_night")}


def handle(pid_in: int, inner_in: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    # Prefer UDID supplied by HTTP layer (cookie-aware) but fall back to packet too
    udid = (meta.get("udid")
            or inner_in.get("android_uid")
            or inner_in.get("device_uid")
            or inner_in.get("udid")
            or "no-udid")

    if pid_in in (80231, 82812) and "buy_type" in inner_in:
        inner_in["buy_type"] = _enum_value(inner_in["buy_type"], TRADE_TYPES)
    if pid_in == 85103:
        inner_in["match_type"] = _enum_value(inner_in.get("match_type", 0), MATCH_TYPES)
    # The 2.5.1 client reserves both IDs without packet classes. Keep the
    # local probes read-only, including when an encounter is waiting to expire.
    if pid_in == 82902:
        return _ok_base() if db.get_character_sn_if_any(udid) else {"error_code": 100}
    if pid_in == 82900:
        return dict(_ok_base(), event_type=0, event_status=0, event_remind_sec=0)
    if pid_in in (10007, 80009):
        if not db.get_character_sn_if_any(udid):
            return {"error_code": 203}
        # The local server never stores or returns a push registration ID.
        # Res_UpdateRegistrationId is empty and OptionControl only reads ResponseBase.
        if pid_in == 80009:
            return {"error_code": 0}
        language = inner_in.get("language_type")
        flags = {key: inner_in.get(key) for key in ("push_all", "push_night")}
        # Option.Clear sends the integer GameLanguage (EN through JP) and
        # saves the selected locale on the device. 80104 restores only the flags.
        if (type(language) is not int or language not in range(14)
                or not all(isinstance(value, bool) for value in flags.values())):
            return {"error_code": 9999}
        db.get_player(udid).update(push_data=flags, language_type=language)
        db._save()
        return {"error_code": 0}
    if pid_in >= 80001 and db.get_character_sn_if_any(udid):
        player = db.get_player(udid)
        if encounters.solo() and player.get("guild_sn"):
            from WorldUtilities.guilds import isolate_membership
            isolate_membership(player)
        encounters.expire(player)
    if pid_in in (80005, 80007):
        from WorldUtilities import local_devices
        return local_devices.handle(pid_in, inner_in, udid)
    if pid_in == 80001:
        out = _ok_base()
        # New account (no DB/record) or no character yet
        if (not db.db_file_exists()) or (not db.player_exists(udid)) or (db.get_character_sn_if_any(udid) == 0):
            out["character_sn"] = 0
            out["need_character_create"] = True
            # NEW: provide stable defaults so client UI has data
            out["is_today_first_login"] = True
            out["attend_count"] = 1     # your DB defaults to 1 for brand-new accounts
            return out
    
        # Existing character: mark login and return counters/flags
        stats = daily.mark_login(udid)
        from Shop_Handler.logic import deliver_subscriptions
        deliver_subscriptions(udid)
        deliver_package_milestones(udid)
        challenges.deliver_blood_rewards(udid)
        challenges.deliver_season_rewards(udid)
        # WebController.LoginUseDevice runs on a fresh Android session.
        # A status check or profile read during combat must not cancel it.
        if encounters.solo() and inner_in.get("device_type") == 2 and inner_in.get("android_uid"):
            from QuestsHandlers.quests_bosscrack_handler import cancel_unaffordable_boss
            player = db.get_player(udid)
            battle = player.get("battle", {})
            if battle.get("mode") == "boss":
                cancel_unaffordable_boss(udid)
                if player.get("battle") is battle:
                    battle["android_resume"] = True
            elif battle.get("mode") in ("campaign", "rift", "plunder"):
                battle["android_resume"] = True
            expedition = player.get("exped_state", {})
            if battle.get("mode") == "plunder" or expedition.get("npc_grade"):
                expedition["restore_search"] = True
        out["character_sn"] = db.get_character_sn_if_any(udid)
        out["is_today_first_login"] = stats.get("is_today_first_login", False)
        out["attend_count"] = stats.get("attend_count", 1)
        return out

    # ----- character create (80101)
    if pid_in == 80101:
        name        = (inner_in.get("character_name") or "Hero").strip()
        weapon_type = int(inner_in.get("weapon_item_type", 0))
        device_type = inner_in.get("device_type")
        device_type = int(device_type) if device_type is not None else None
    
        if not name or len(name) > 32:
            return {"error_code": 136}
        if not db.get_character_sn_if_any(udid):
            db.set_name_and_weapon(udid, name, weapon_type, device_type)
    
        stats = daily.mark_login(udid)
        ch = db.snapshot_character_data(udid)
    
        # Build MyAchievementData[] exactly like 80103 does
        achv_list = handle_get_achieve_list(udid)["achievement_list"]
    
        out = _ok_base()
        out.update({
            "character_data": ch,
            "weapon_item_type": weapon_type,
            "device_type": device_type or 0,
            # CHANGED: plain array, not the 80901 envelope
            "achievement_list": achv_list,
            "strore_key": "",
            "quest_index": 20000,
            "is_today_first_login": stats.get("is_today_first_login", True),
            "attend_count": stats.get("attend_count", 1),
        })
        return out


# ----- get my character data (80103) — guarded: no auto-buffs when disabled

    if pid_in == 80103:
        ch = db.snapshot_character_data_if_any(udid)  # never creates
        # WebController dereferences character_data on every successful 80104.
        # Login selects character creation via 80002.character_sn == 0.
        if not ch:
            return {"error_code": 203}
        out = _ok_base()
    
        # Build MyAchievementData[] (full catalog + state)
        achv_list = handle_get_achieve_list(udid)["achievement_list"]
    
        player = db.get_player(udid)
        cnt = player["counters"]
    
    
        out.update({
            "character_data": ch,
            "achievement_list": achv_list,      # <-- MyAchievementData[]
            "push_data": _push_data(player),
            "strore_key": "",
            "is_today_first_login": player["flags"].get("is_today_first_login", False),
            "attend_count": cnt.get("attend_count", 1),
            "lete_count":   cnt.get("lete_count", 0),
            "ad_count":     cnt.get("ad_count", 0),
        })
    
        return out
    
    
    


# ----- inventory list (80203 -> 80204)
# ----- inventory list (80203 -> 80204)
    if pid_in == 80203:
        # 1) Snapshot player & inventory
        p = db.get_player(udid)
        inv = p.get("inventory") or []
    
        # 2) Grant starters if empty OR nothing equipped (client expects at least one equipped)
        needs_grant = (len(inv) == 0) or not any(int(s.get("item_state", 0)) == 1 for s in inv)
        if needs_grant:
            try:
                # Force if truly empty to repair stale 'starter_granted' flags
                db.grant_starter_items(udid, force=(len(inv) == 0))
                # Best-effort: ensure at least one equipped after grant
                with db.lock:
                    p2 = db.get_player(udid)
                    if not any(int(s.get("item_state", 0)) == 1 for s in (p2.get("inventory") or [])):
                        # Equip a default weapon if your DB layer exposes this helper; otherwise skip.
                        try:
                            db._equip_default_weapon_nolock(p2)
                            db._save()
                        except Exception:
                            pass
            except Exception:
                pass
            p = db.get_player(udid)
            inv = p.get("inventory") or []
    
        # 3) Emergency fallback if still empty
        if len(inv) == 0:
            try:
                db.grant_starter_items(udid, force=True)
            except Exception:
                pass
            p = db.get_player(udid)
            inv = p.get("inventory") or []
    
        # 4) Build response using the normalized InventoryData schema the client expects
        inv_with_types = [build_inventorydata(slot) for slot in (p.get("inventory") or [])]
        tier = inventory_tier_for_capacity(p.get("inven_index", 0))
        out = _ok_base()
        out.update({
            "inven_index": int(tier),
            "presetslot_count": int(p.get("preset_slots", 1)),
            "itemset_list": p.get("item_sets", []),
            "inven_data": inv_with_types,
        })
        return out
    

    
    

    # ------ Res_CharacternameChange
    if pid_in == 80109:
        name = inner_in.get("character_name")
        if not isinstance(name, str):
            return {"error_code": 136}
        player = db.get_player(udid)
        if encounters.solo():
            import unicodedata
            # ChangeNicknamePopup removes spaces before sending. Match
            # Util.IsBlockCharacter(true, char) on the resulting UTF-16 text.
            if not 2 <= len(name) <= 20:
                return {"error_code": 136}
            if any(ord(ch) > 0xffff or ch == "\u3164" or
                   unicodedata.category(ch) not in ("Lu", "Ll", "Lo", "Nd", "Nl") for ch in name):
                return {"error_code": 135}
            if player["character_name"].casefold() == name.casefold():
                return {"error_code": 201}
            # Barracks.ItemUse sends only the new name. The restart reloads
            # the inventory, so consume the pass together with the rename.
            ticket = next((slot for slot in player["inventory"]
                           if slot["item_index"] == 97450 and slot["item_count"] > 0
                           and not slot.get("is_lock") and not slot.get("item_state")), None)
            if not ticket or not db.consume_inventory_slot(udid, ticket["inven_sn"], 1):
                return {"error_code": 308}
        else:
            name = name.strip()
            if not name or len(name) > 32:
                return {"error_code": 136}
            if not name.isprintable():
                return {"error_code": 135}
            if any(
                uid != udid and p.get("character_sn") and p.get("character_name", "").casefold() == name.casefold()
                for uid, p in db.data["players"].items()):
                return {"error_code": 201}
        player["character_name"] = name
        db._save()
        return _ok_base()

    # ======== Items / Quests / Posts / Friends / Achievements / Black Market / etc. ========
    # (unchanged routing below)

    if pid_in == 80201 and 'handle_item_material_buy' in globals():
        idx = int(inner_in.get("item_index", 0))
        cnt = int(inner_in.get("buy_count", 1))
        return handle_item_material_buy(udid, idx, cnt)

    if pid_in == 80205 and 'handle_item_change' in globals():
        sn   = _packet_inven_sn(inner_in)
        idx  = int(inner_in.get("item_index", 0))
        return handle_item_change(udid, sn, idx)

    if pid_in == 80211 and 'handle_item_upgrade' in globals():
        sn   = _packet_inven_sn(inner_in)
        idx  = int(inner_in.get("item_index", 0))
        lvl  = int(inner_in.get("level_point", 0))
        stones = inner_in.get("ugr_stone") or []
        return handle_item_upgrade(udid, sn, idx, lvl, stones)
    

    if pid_in == 80213 and 'handle_item_sell' in globals():
        items = inner_in.get("items") or []
        return handle_item_sell(udid, items)

    if pid_in == 80221 and 'handle_use_consumable' in globals():
        use_t   = int(inner_in.get("use_type", 0))
        trade_t = int(inner_in.get("trade_type", -1))
        result = handle_use_consumable(udid, use_t, trade_t)
        if not result["error_code"]:
            # A used attempt has already granted an in-battle benefit.
            db.get_player(udid).get("battle", {}).pop("boss_payment", None)
        return result

    if pid_in == 80223 and 'handle_item_enchant_reg' in globals():
        sn      = _packet_inven_sn(inner_in)
        idx     = int(inner_in.get("item_index", 0))
        shard_sn  = _packet_inven_sn({"inven_sn": inner_in.get("shard_inven_sn")})
        shard_idx = int(inner_in.get("shard_item_index", 0))
        shard_slot= int(inner_in.get("shard_slot_num", 0))
        return handle_item_enchant_reg(udid, sn, idx, shard_sn, shard_idx, shard_slot)

    if pid_in == 80225 and 'handle_item_enchant_del' in globals():
        sn      = _packet_inven_sn(inner_in)
        idx     = int(inner_in.get("item_index", 0))
        shard_idx = int(inner_in.get("shard_item_index", 0))
        shard_slot= int(inner_in.get("shard_slot_num", 0))
        return handle_item_enchant_del(udid, sn, idx, shard_idx, shard_slot)

    if pid_in == 80227 and 'handle_recipe_unlocked_list' in globals():
        return handle_recipe_unlocked_list(udid)
    if pid_in == 80229 and 'handle_recipe_unlock' in globals():
        return handle_recipe_unlock(udid, int(inner_in.get("index", 0)))

    if pid_in == 80231 and 'handle_set_inventory_slot' in globals():
        buy_t = int(inner_in.get("buy_type", 0))
        add   = int(inner_in.get("inven_index", 0))
        return handle_set_inventory_slot(udid, buy_t, add)

    if pid_in == 80233 and 'handle_inventory_reg_list' in globals():
        return handle_inventory_reg_list(udid)

    if pid_in == 80235 and 'handle_buy_shard_slot' in globals():
        return handle_buy_shard_slot(udid, _packet_inven_sn(inner_in))

    if pid_in == 80237 and 'handle_change_item_skill' in globals():
        return handle_change_item_skill(udid, _packet_inven_sn(inner_in))

    if pid_in == 80239 and 'handle_get_item_in_box' in globals():
        return handle_get_item_in_box(udid, _packet_inven_sn(inner_in), int(inner_in.get("item_index", 0)))

    if pid_in == 80241 and 'handle_add_preset_slot' in globals():
        return handle_add_preset_slot(udid, int(inner_in.get("presetslot_count", 0)))

    if pid_in == 80243 and 'handle_bonus_reset' in globals():
        return handle_bonus_reset(udid, inner_in.get("bonusreset_item") or {}, inner_in.get("bonusreset_material") or [])

    if pid_in == 80245 and 'handle_collection_list' in globals():
        return handle_collection_list(udid)
    if pid_in == 80247 and 'handle_collection_success' in globals():
        return handle_collection_success(udid, int(inner_in["collection_index"]), int(inner_in["collection_type"]), int(inner_in["collection_grade"]))
    if pid_in == 80249 and 'handle_item_transcendence' in globals():
        main = inner_in.get("item_main") or {}
        sn  = _packet_inven_sn(main) or _packet_inven_sn(inner_in)
        idx = int(main.get("item_index") or inner_in.get("item_index", 0) or 0)
        mats = (
            inner_in.get("item_material")
            or inner_in.get("materials")
            or inner_in.get("ugr_stone")
            or []
        )
        return handle_item_transcendence(udid, sn, idx, mats)
    if pid_in == 80251 and 'handle_item_transcendence_gem' in globals():
        main = inner_in.get("item_main") or {}
        sn  = _packet_inven_sn(main) or _packet_inven_sn(inner_in)
        idx = int(main.get("item_index") or inner_in.get("item_index", 0) or 0)
        mats = (
            inner_in.get("item_material")
            or inner_in.get("materials")
            or inner_in.get("ugr_stone")
            or []
        )
        return handle_item_transcendence_gem(udid, sn, idx, mats)
    if pid_in == 80253 and 'handle_buy_limit_shard_slot' in globals():
        return handle_buy_limit_shard_slot(udid, _packet_inven_sn(inner_in))
    if pid_in == 80255 and 'handle_item_upgrade_exp' in globals():
        sn  = _packet_inven_sn(inner_in)
        idx = int(inner_in.get("item_index", 0))
        mats = inner_in.get("use_item") or inner_in.get("materials") or []
        return handle_item_upgrade_exp(udid, sn, idx, mats)
    if pid_in == 80257 and 'handle_item_lock' in globals():
        sn   = _packet_inven_sn(inner_in)
        is_l = inner_in.get("islock", inner_in.get("is_lock"))
        l2   = inner_in.get("lock_state")
        return handle_item_lock(udid, sn, is_l, l2)
    if pid_in == 80259 and 'handle_item_set_save' in globals():
        if "itemdata" in inner_in:
            entry = dict(inner_in["itemdata"])
            sets = list(db.get_player(udid).get("item_sets", []))
            number = int(entry["set_num"])
            existing = next((x for x in sets if x["set_num"] == number), None)
            if existing is not None:
                entry["set_sn"] = existing["set_sn"]
                sets.remove(existing)
            else:
                entry["set_sn"] = 1 + max((int(x["set_sn"]) for x in sets), default=0)
            sets.append(entry)
            return dict(handle_item_set_save(udid, sets), set_sn=entry["set_sn"])
        return handle_item_set_save(udid, inner_in["itemset_list"])

    # ===================== QUESTS =====================
    if pid_in == 80407 and 'handle_create_quest' in globals():
        qidx = int(inner_in.get("quest_index") or inner_in.get("questid") or inner_in.get("index") or 0)
        qlv  = int(inner_in.get("quest_level") or inner_in.get("level") or 1)
        if 41 <= qlv <= 44:
            from expansion import gauntlet
            return gauntlet.start(udid, qidx, qlv)
        row = quests.get_exact(qidx, qlv)
        if not row or row["quest_type"].lower() not in {"normal", "storyquest", "prologue"}:
            return {"error_code": 401}
        return handle_create_quest(udid, qidx, qlv)

    if pid_in in (80403, 80405):
        active = db.get_player(udid)["quests"].get("active")
        if not active:
            return {"error_code": 9997}
        qidx, qlv, star = _resolve_quest_context(udid, inner_in)
        if (qidx, qlv) != (active["quest_index"], active["quest_level"]):
            return {"error_code": 403}
        if "gauntlet" in active:
            from expansion import gauntlet
            return gauntlet.finish(udid, active, inner_in, pid_in == 80403)
        # Never consume a delayed gauntlet completion as a campaign clear.
        if pid_in == 80403 and isinstance(inner_in.get("quest"), list) and len(inner_in["quest"]) == 46:
            return {"error_code": 9997}
        if pid_in == 80405:
            return handle_fail_quest(udid, qidx, qlv)
        return handle_success_quest(udid, qidx, star, qlv, inner_in)

    if pid_in == 80409 and 'handle_get_my_quest_list' in globals():
        return handle_get_my_quest_list(udid)

    if pid_in == 80411:
        return daily.tutorial_start(udid)

    if pid_in == 80413 and 'handle_bonus_passive_upgrade' in globals():
        up_type = int(inner_in.get("type", 0))
        main    = inner_in.get("item_main") or {}
        mats    = inner_in.get("item_material") or []
        return handle_bonus_passive_upgrade(udid, up_type, main, mats)

    if pid_in in (80551, 80553, 80555, 80559, 80561):
        return challenges.salvation(pid_in, inner_in, udid)
    if pid_in in (82101, 82105, 82107, 82109, 82111):
        return challenges.blood_memory(pid_in, inner_in, udid)
    if pid_in in (83101, 83103, 83105, 83107, 83109, 83111, 83113):
        return challenges.despair(pid_in, inner_in, udid)

    # ===================== FRIENDS (806xx) =====================
    if encounters.solo():
        # The client uses Friends for summoning. Only offer local NPCs there.
        if pid_in == 80601:
            return dict(_ok_base(), recommend_data=[], recommend_list=[], friend_recommend_list=[])
        if pid_in in (80603, 80607, 80609, 80611, 80613):
            return encounters.solo_boons(udid, pid_in, inner_in)
        if pid_in == 80107:
            sn = int(inner_in["character_sn"])
            if sn != db.get_character_sn_if_any(udid):
                card = encounters.npc_card(sn)
                return dict(_ok_base(), character_data=card) if card else {"error_code": 106}

    if pid_in == 80601 and 'friend_recommend_list' in globals():
        limit = int(inner_in.get("limit", 12))
        return friend_recommend_list(udid, limit)
    if pid_in == 80603 and 'friend_request_list' in globals():
        return friend_request_list(udid)
    if pid_in in (80605, 80615):
        return encounters.summon_list(udid, reset=pid_in == 80615)
    if pid_in == 80107:
        return other_character(int(inner_in["character_sn"]))
    if pid_in == 80607:
        target = player_by_sn(int(inner_in.get("character_sn_res", 0)), inner_in.get("character_name_res"))
        return friend_request(udid, target)
    if pid_in == 80609:
        return friend_accept(udid, player_by_sn(int(inner_in["request_sn"])), inner_in["is_accept"])
    if pid_in == 80611:
        target = player_by_sn(int(inner_in["character_sn_friend"]))
        if not target:
            return {"error_code": 704}
        if encounters.summon_until(db.get_player(udid), int(inner_in["character_sn_friend"])):
            return {"error_code": 707}
        return friend_del(udid, target)
    if pid_in == 80613:
        return friend_search(udid, inner_in.get("character_name", ""))

    # ===================== POSTS / MAILBOX (807xx) =====================
    if pid_in in (80701, 80703, 82501, 82507):
        challenges.deliver_blood_rewards(udid)
        challenges.deliver_season_rewards(udid)
    if pid_in in (80701, 80703, 82507):
        deliver_package_milestones(udid)
    if pid_in == 80701:
        return get_post_list(udid)
    if pid_in == 80703 and 'post_attach_receive' in globals():
        sn_list = inner_in.get("sn_list") or inner_in.get("post_sn_list") or inner_in.get("post_list") or None
        if inner_in.get("post_sn"):
            sn_list = [inner_in["post_sn"]]
        if isinstance(sn_list, list):
            sn_list = [int(x) for x in sn_list]
        else:
            sn_list = None
        return post_attach_receive(udid, sn_list)

    if pid_in == 80901:
        return handle_get_achieve_list(udid)
    if pid_in == 80903:
        return handle_update_achieve(udid, inner_in.get("update_datas", []))
    if pid_in == 80905:
        data = inner_in.get("achieve_data", inner_in)
        return handle_get_achieve_reward(udid, int(data["index"]), int(data["grade"]), int(data.get("count", 0)))

    # ======= Expedition / Eco / Temple =======
    if pid_in == 82810 and 'handle_dungeon_get_list' in globals():
        return handle_dungeon_get_list(udid)
    if pid_in == 82812 and 'handle_dungeon_create' in globals():
        idx = int(inner_in.get("dungeon_index") or inner_in.get("index") or 0)
        lvl = int(inner_in.get("dungeon_lev") or inner_in.get("dungeon_level") or 1)
        buy_type = int(inner_in.get("buy_type", inner_in.get("trade_type", 1)))
        return handle_dungeon_create(udid, idx, lvl, buy_type)
    if pid_in == 82814 and 'handle_dungeon_success' in globals():
        return handle_dungeon_success(udid, inner_in)
    if pid_in == 82816 and 'handle_dungeon_fail' in globals():
        return handle_dungeon_fail(udid, inner_in)
    if pid_in == 82818 and 'handle_dungeon_use_consumable' in globals():
        use_type = int(inner_in.get("use_type") or 305)
        trade_type = int(inner_in.get("trade_type", inner_in.get("buy_type", 1)))
        return handle_dungeon_use_consumable(udid, use_type, trade_type)
    if pid_in == 82205 and 'handle_expedition_end' in globals():
        exp_type = int(inner_in.get("type") or inner_in.get("expedition_type") or inner_in.get("index") or 0)
        return handle_expedition_end(udid, exp_type)
    if pid_in == 82209 and 'handle_expedition_upgrade' in globals():
        exp_type = int(inner_in.get("expedition_index") or inner_in.get("type") or inner_in.get("expedition_type") or 0)
        pay_type = int(inner_in.get("pay_type") or inner_in.get("upgrade_type") or 0)
        return handle_expedition_upgrade(udid, exp_type, pay_type)
    if pid_in == 82215 and 'handle_expedition_complete_all' in globals():
        return handle_expedition_complete_all(udid)

    if pid_in == 82217:
        return activities.handle_ecobuff_buy(udid)
    if pid_in == 82219:
        return activities.handle_templebuff_ad(udid)

    # ===== Black Market (World/Camp) =====
    if pid_in == 82301:
        refresh = bool(inner_in.get("is_refresh_market_list") or inner_in.get("refresh") or False)
        return blackmarket_list_response(udid, refresh)
    if pid_in == 82303:
        return blackmarket_refresh_response(udid)

    # ===== Disassemble / Compose =====
    if pid_in == 82321 and 'handle_disassemble_item' in globals():
        items = inner_in.get("items") or []
        return handle_disassemble_item(udid, items)
    if pid_in == 82325 and 'handle_compose_item' in globals():
        return handle_compose_item(
            udid,
            inner_in.get("compose_main") or {},
            inner_in.get("compose_sub") or [],
            inner_in.get("compose_material") or []
        )

    # ===== WORLD BOSS =====
    if pid_in == 82700 and 'handle_get_worldboss' in globals():
        return handle_get_worldboss(udid, int(inner_in.get("boss_index", 0)))
    if pid_in == 82702 and 'handle_worldboss_level_down' in globals():
        return handle_worldboss_level_down(udid, int(inner_in.get("boss_index", 0)))
    if pid_in == 82704 and 'handle_create_worldboss' in globals():
        bidx = int(inner_in.get("boss_index") or inner_in.get("index") or 0)
        return handle_create_worldboss(udid, bidx, int(inner_in.get("boss_grade", 0)))
    if pid_in == 82708 and 'handle_fail_worldboss' in globals():
        return handle_fail_worldboss(udid)
    if pid_in == 82710 and 'handle_success_worldboss' in globals():
        return handle_success_worldboss(udid, inner_in)

    # ===== CRACK =====
    if pid_in == 82001 and 'handle_crack_share_del' in globals():
        crack_ref = inner_in.get("crack_index")
        if crack_ref is None:
            crack_ref = inner_in.get("crack_uid") or inner_in.get("share_uid")
        return handle_crack_share_del(udid, crack_ref)
    if pid_in == 82003 and 'handle_crack_list' in globals():
        return handle_crack_list(udid)
    if pid_in == 82005 and 'handle_crack_open' in globals():
        idx = inner_in.get("crack_index")
        if idx is None:
            idx = inner_in.get("index", 0)
        raw_is_gem = inner_in.get("is_gem", False)
        if isinstance(raw_is_gem, str):
            is_gem = raw_is_gem.strip().lower() in ("1", "true", "yes", "on")
        else:
            is_gem = bool(raw_is_gem)
        return handle_crack_open(udid, int(idx or 0), is_gem=is_gem)
    if pid_in == 82007 and 'handle_crack_join' in globals():
        idx = inner_in.get("crack_index")
        if idx is None:
            idx = inner_in.get("index", 0)
        return handle_crack_join(udid, index=int(idx or 0))
    if pid_in == 82009 and 'handle_create_crack' in globals():
        idx = inner_in.get("crack_index")
        if idx is None:
            idx = inner_in.get("index", 0)
        return handle_create_crack(udid, int(idx or 0), extra=inner_in)
    if pid_in == 82013 and 'handle_fail_crack' in globals():
        return handle_fail_crack(udid, crack_ref=inner_in.get("crack_uid") or inner_in.get("crack_index"), extra=inner_in)
    if pid_in == 82015 and 'handle_success_crack' in globals():
        return handle_success_crack(udid, crack_ref=inner_in.get("crack_uid") or inner_in.get("crack_index"), extra=inner_in)

    # ===== MyShop / PremiumShop =====
    if pid_in == 80807:
        if 'build_myshop_info' in globals():
            return build_myshop_info(udid)
        out = _ok_base(); out["server_note"] = "shop-info-disabled"; return out
    if pid_in == 80805:
        # A legacy store callback would trigger consumption on Android.
        # Local products use the regular shop instead. Never process a receipt.
        return {"error_code": 901}
    if pid_in == 80803:
        index = int(inner_in.get("index", 0))
        return buy_shop_item_response(udid, index)

    if pid_in == 82507:
        from Shop_Handler.logic import free_draw_remaining
        player = db.get_player(udid)
        return dict(_ok_base(), is_new_post=bool(get_post_list(udid)["post_list"]),
                    is_new_friend_request=encounters.friend_alert(player),
                    freebuy_remind_sec=free_draw_remaining(player), event_type=0, event_status=0, event_remind_sec=0,
                    character_buff=world_get_character_buffs(udid),
                    tutorial_index=daily.camp_tutorial_index(player))

    # ===== WORLDZONE (82501) =====
    if pid_in == 82501:
        return world_handle_worldzone(udid)

    # Ad reward
    if pid_in == 82509:
        if db.get_player(udid).get("counters", {}).get("ad_count", 0) >= 5:
            return {"error_code": 9994}
        db.bump_counter(udid, "ad_count", 1)
        cur = db.adjust_currency(udid, gem=50)
        out = _ok_base(); out["remain_gem"] = cur["gem"]; return out

    if pid_in in (82601, 82603, 82605, 82609, 82611, 82615, 82617, 82619, 82621, 82623):
        from QuestsHandlers import plunder
        return plunder.handle(pid_in, inner_in, udid)

    if pid_in in (85101, 85103):
        if encounters.solo():
            # An empty allowance keeps the old menu readable. Never create
            # an online match session or grant rewards for a reported result.
            if pid_in == 85101:
                return dict(_ok_base(), remain_sec=0, remain_coin=0)
            return {"error_code": 9999}
        return arena.handle(pid_in, inner_in, udid)

    if 84101 <= pid_in <= 84195:
        from WorldUtilities import guilds
        return guilds.handle(pid_in, inner_in, udid)

    return {"error_code": 9999, "success": False}


_LOG_SPAWN = str(os.environ.get("IRE_LOG_SPAWNS", "0")).lower() not in ("0", "", "false", "no")
def _log_spawn(*args):
    if _LOG_SPAWN:
        try:
            print("[CreateQuest]", *args)
        except Exception:
            pass
