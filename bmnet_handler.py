# bmnet_handler.py
from typing import Dict, Any
from player_db import db, inventory_slot_normalize
import inspect
from Shop_Handler import build_myshop_info, buy_shop_item_response, blackmarket_list_response, blackmarket_refresh_response  # export exists via __init__.py
from QuestsHandlers import *
from WorldUtilities import *
from WorldUtilities.item_handler import _entry_inven_sn
# Explicit aliases to AVOID shadowing by wildcard imports above:
from QuestsHandlers.otherquests_handler import (
    get_character_buffs as world_get_character_buffs,
    force_infinite_buffs as world_force_infinite_buffs,
    handle_worldzone as world_handle_worldzone,
)

def _ok_base(): return {"error_code": 0, "result": 0, "success": True, "status": 0}


def _packet_inven_sn(payload: Dict[str, Any], default: int = 0) -> int:
    """Extract an inventory serial number from varied client field names."""
    return _entry_inven_sn(payload, default)

AUTO_BUFFS_ENABLED = False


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


def handle_tutorial_start(udid: str) -> Dict[str, Any]:
    """
    Req_TutorialStart (80411) -> Res_TutorialStart (80412)

    Client expectations (Res_TutorialStart):
      - error_code (from ResponseBase) == 0 for success
      - item_list: List<InventoryData> to append to local inventory

    We keep this conservative: return an empty item_list by default (no dupes).
    If you want to gift items at tutorial start, put their (index, count) in
    'gift_items' below and we will both persist and return them.
    """
    # One-time gift list (index, count) — leave empty to avoid duplicates
    gift_items: List[tuple[int, int]] = []  # e.g., [(91000, 5)]  # <- optional, see note above

    out_items: List[Dict[str, Any]] = []
    with db.lock:
        p = db.get_player(udid)
        tut = p.setdefault("tutorial", {})
        if not isinstance(tut, dict):
            tut = {"skipped": False, "completed": False, "index": 20000}
            p["tutorial"] = tut

        # Guard so we don't re-grant if you later configure gifts
        if gift_items and not tut.get("start_gift", False):
            inv = p.setdefault("inventory", [])
            next_sn = int(p.get("next_inven_sn", 1))
            for idx, cnt in gift_items:
                slot = {
                    "inven_sn": next_sn,
                    "is_lock": False,
                    "item_index": int(idx),
                    "item_count": int(cnt),
                    "item_state": 0,  # not auto-equipped
                }
                inv.append(slot)
                out_items.append(dict(slot))  # mirror to response
                next_sn += 1
            p["next_inven_sn"] = next_sn
            tut["start_gift"] = True
            db._save()

    # Standard ok envelope used throughout your handler
    out = _ok_base()
    out["item_list"] = out_items
    return out

def handle(pid_in: int, inner_in: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    # Prefer UDID supplied by HTTP layer (cookie-aware) but fall back to packet too
    udid = (meta.get("udid")
            or inner_in.get("android_uid")
            or inner_in.get("device_uid")
            or inner_in.get("udid")
            or "no-udid")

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
        stats = db.mark_login(udid)
        out["character_sn"] = db.get_character_sn_if_any(udid)
        out["is_today_first_login"] = stats.get("is_today_first_login", False)
        out["attend_count"] = stats.get("attend_count", 1)
        return out

    # ----- character create (80101)
    if pid_in == 80101:
        name        = (inner_in.get("character_name") or "Hero").strip()[:64] or "Hero"
        weapon_type = int(inner_in.get("weapon_item_type", 0))
        device_type = inner_in.get("device_type")
        device_type = int(device_type) if device_type is not None else None
    
        db.set_name_and_weapon(udid, name, weapon_type, device_type)
    
        stats = db.mark_login(udid)
        ch = db.snapshot_character_data(udid)
    
        # Build MyAchievementData[] exactly like 80103 does
        try:
            achv_list = build_myachievement_list_for_login(udid)
        except Exception:
            achv_list = []
    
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
        out = _ok_base()
    
        # Build MyAchievementData[] (full catalog + state)
        try:
            achv_list = build_myachievement_list_for_login(udid)
        except Exception:
            achv_list = []
    
        if not ch:
            out.update({
                "character_data": None,
                "achievement_list": achv_list,   # <-- MyAchievementData[]
                "push_data": {"push_all": True, "push_night": True},
                "strore_key": "",
                "is_today_first_login": True,
                "attend_count": 0,
                "lete_count": 0,
                "ad_count": 0,
                "need_character_create": True
            })
            return out
    
        cnt = db.get_player(udid)["counters"]
    
        if AUTO_BUFFS_ENABLED:
            try:
                world_force_infinite_buffs(udid, eco=True, temple=True)
            except Exception:
                pass
    
        out.update({
            "character_data": ch,
            "achievement_list": achv_list,      # <-- MyAchievementData[]
            "push_data": {"push_all": True, "push_night": True},
            "strore_key": "",
            "is_today_first_login": False,
            "attend_count": cnt.get("attend_count", 1),
            "lete_count":   cnt.get("lete_count", 0),
            "ad_count":     cnt.get("ad_count", 0),
        })
    
        if AUTO_BUFFS_ENABLED:
            try:
                out["character_buff"] = world_get_character_buffs(udid)
            except Exception:
                pass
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
        slot_cap = inventory_slot_normalize(p.get("inven_index", 0))
        out = _ok_base()
        out.update({
            "inven_index": int(slot_cap),
            "presetslot_count": int(p.get("preset_slots", 0)),
            "itemset_list": p.get("item_sets", []),
            "inven_data": inv_with_types,
        })
        return out
    

    
    

    # ------ Res_CharacternameChange
    if pid_in == 80109:
        name = (inner_in.get("character_name") or "").strip()[:64]
        if name:
            db.set_name_and_weapon(udid, name, 0)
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
        return handle_use_consumable(udid, use_t, trade_t)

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
        return handle_collection_success(udid, int(inner_in.get("index", 0)))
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
        mats = inner_in.get("materials") or []
        return handle_item_upgrade_exp(udid, sn, idx, mats)
    if pid_in == 80257 and 'handle_item_lock' in globals():
        sn   = _packet_inven_sn(inner_in)
        is_l = inner_in.get("is_lock")
        l2   = inner_in.get("lock_state")
        return handle_item_lock(udid, sn, is_l, l2)
    if pid_in == 80259 and 'handle_item_set_save' in globals():
        itemset_list = inner_in.get("itemset_list") or []
        return handle_item_set_save(udid, itemset_list)

    # ===================== QUESTS =====================
    if pid_in == 80407 and 'handle_create_quest' in globals():
        qidx = int(inner_in.get("quest_index") or inner_in.get("questid") or inner_in.get("index") or 0)
        qlv  = int(inner_in.get("quest_level") or inner_in.get("level") or 1)
        return handle_create_quest(udid, qidx, qlv)

# bmnet_handler.py  — inside handle(pid_in, inner_in, meta) 80403 case
    if pid_in == 80403 and 'handle_success_quest' in globals():
        qidx = int(inner_in.get("quest_index") or inner_in.get("questid") or inner_in.get("index") or 0)
        star = int(inner_in.get("clear_star") or inner_in.get("star") or 0)
        qlv  = int(inner_in.get("quest_level") or inner_in.get("level") or 1)

        extra = {
            "items_drop": inner_in.get("items_drop") or [],
            "add_reward_exp":  int(inner_in.get("add_reward_exp",  0) or 0),
            "add_reward_gold": int(inner_in.get("add_reward_gold", 0) or 0),
            "add_reward_bone": int(inner_in.get("add_reward_bone", 0) or 0),
            "achieve_update_datas": inner_in.get("achieve_update_datas") or [],
            "quest": inner_in.get("quest") or [],
        }

        try:
            import inspect
            has_extra = ("extra" in inspect.signature(handle_success_quest).parameters)
        except Exception:
            has_extra = False

        if has_extra:
            return handle_success_quest(udid, qidx, star, qlv, extra)
        else:
            return handle_success_quest(udid, qidx, star, qlv)

    

    if pid_in == 80405 and 'handle_fail_quest' in globals():
        # On fail, also prefer the active quest if not provided by the client
        qidx, qlv, _ = _resolve_quest_context(udid, inner_in)
        return handle_fail_quest(udid, qidx, qlv)

    if pid_in == 80409 and 'handle_get_my_quest_list' in globals():
        return handle_get_my_quest_list(udid)

    if pid_in == 80411 and 'handle_tutorial_start' in globals():
        return handle_tutorial_start(udid)

    if pid_in == 80413 and 'handle_bonus_passive_upgrade' in globals():
        up_type = int(inner_in.get("type", 0))
        main    = inner_in.get("item_main") or {}
        mats    = inner_in.get("item_material") or []
        return handle_bonus_passive_upgrade(udid, up_type, main, mats)

    # ===================== Salvation (8055x) =====================
    if pid_in == 80551:
        p = db.get_player(udid)
        my_rank = {
            "rank": 1,
            "character_sn": int(p.get("character_sn", 0)),
            "character_name": p.get("character_name", "Hero"),
            "loop_count": 0,
            "total_point": int(p.get("salvation_point", 0)),
            "guild_emblem": int(p.get("guild_emblem", 0)),
            "guild_name": p.get("guild_name", "") or "",
        }
        head_idx = int((p["inventory"][0]["item_index"]) if p.get("inventory") else 0)
        s_list = []
        for i in range(3):
            s_list.append({
                "character_sn": int(p.get("character_sn", 0)) + 1000 + i,
                "character_name": f"Target{i+1}",
                "head_item_index": head_idx,
                "win_point": 0,
                "lose_point": 0,
                "guild_emblem": int(p.get("guild_emblem", 0)),
                "guild_name": p.get("guild_name", "") or "",
            })
        out = _ok_base()
        out.update({
            "league_type": int(inner_in.get("league_type", 0)) if "league_type" in inner_in else 0,
            "remain_season_end_sec": 0,
            "my_rank": my_rank,
            "salvation_data": s_list,
        })
        return out

    if pid_in == 80553:
        p = db.get_player(udid)
        ranks = []
        base_sn = int(p.get("character_sn", 0)) or 100000
        for i in range(1, 10 + 1):
            ranks.append({
                "rank": i,
                "character_sn": base_sn + i,
                "character_name": f"User{i}",
                "loop_count": 0,
                "total_point": max(0, 100 - i*3),
                "guild_emblem": 0,
                "guild_name": "",
            })
        out = _ok_base()
        out.update({"rank_list": ranks})
        return out

    if pid_in == 80555:
        price = int(inner_in.get("use_bone", 0))
        cur = db.adjust_currency(udid, bone=-price) if price > 0 else db.get_currency(udid)
        p = db.get_player(udid)
        tgt = int(inner_in.get("target_character_sn", 0)) or int(p.get("character_sn", 0))
        corrupt = {
            "uid": str(tgt),
            "spawner_type": 3,  # SpawnerType.Corrupt
            "comrade_data": {
                "error_code": 0,
                "character_sn": tgt,
                "character_name": p.get("character_name", "Hero"),
                "is_login": False,
                "guild_name": p.get("guild_name", "") or "",
                "guild_emblem": int(p.get("guild_emblem", 0)),
                "wear_item": [],
            }
        }
        out = _ok_base()
        out.update({
            "remain_bone": int(cur.get("bone", 0)),
            "corrupt_data": corrupt,
            "character_buff": [{"type": 0, "remain_sec": 600}],
        })
        return out

    if pid_in == 80559:
        add_exp = int(inner_in.get("add_reward_exp", 0))
        with db.lock:
            p = db.get_player(udid)
            p["character_exp"] = int(p.get("character_exp", 0)) + max(0, add_exp)
            db._save()
            name = p.get("character_name", "Hero")
            head_idx = int((p["inventory"][0]["item_index"]) if p.get("inventory") else 0)
            remain_exp = int(p.get("character_exp", 0))
        out = _ok_base()
        out.update({
            "item_index": head_idx,
            "character_name": name,
            "reward_exp": int(add_exp),
            "get_exp": int(add_exp),
            "remain_exp": int(remain_exp),
            "isbloodyDay": False,
            "issalvationsseasonend": False,
            "remain_season_end_sec": 0,
            "my_rank": 1,
        })
        return out

    if pid_in == 80561:
        p = db.get_player(udid)
        head_idx = int((p["inventory"][0]["item_index"]) if p.get("inventory") else 0)
        s_list = []
        for i in range(3):
            s_list.append({
                "character_sn": int(p.get("character_sn", 0)) + 2000 + i,
                "character_name": f"Target{i+1}",
                "head_item_index": head_idx,
                "win_point": 0,
                "lose_point": 0,
                "guild_emblem": int(p.get("guild_emblem", 0)),
                "guild_name": p.get("guild_name", "") or "",
            })
        out = _ok_base()
        out.update({
            "item_index": head_idx,
            "character_name": p.get("character_name", "Hero"),
            "get_fame": 0,
            "isbloodyDay": False,
            "issalvationsseasonend": False,
            "remain_season_end_sec": 0,
            "my_rank": 1,
            "salvation_data": s_list,
        })
        return out

    # ===================== FRIENDS (806xx) =====================
    if pid_in == 80601 and 'friend_recommend_list' in globals():
        limit = int(inner_in.get("limit", 12))
        return friend_recommend_list(udid, limit)
    if pid_in == 80603 and 'friend_request_list' in globals():
        return friend_request_list(udid)
    if pid_in == 80605 and 'friend_list' in globals():
        return friend_list(udid)
    if pid_in == 80607 and 'friend_request' in globals():
        target = inner_in.get("target_udid") or inner_in.get("friend_udid") or inner_in.get("udid") or ""
        return friend_request(udid, str(target))
    if pid_in == 80609 and 'friend_accept' in globals():
        from_udid = inner_in.get("from_udid") or inner_in.get("friend_udid") or inner_in.get("udid") or ""
        return friend_accept(udid, str(from_udid))
    if pid_in == 80611 and 'friend_del' in globals():
        target = inner_in.get("target_udid") or inner_in.get("friend_udid") or inner_in.get("udid") or ""
        return friend_del(udid, str(target))
    if pid_in == 80613 and 'friend_search' in globals():
        keyword = inner_in.get("keyword") or inner_in.get("name") or inner_in.get("search") or ""
        return friend_search(udid, str(keyword))
    if pid_in == 80615 and 'friend_summon_reset' in globals():
        return friend_summon_reset(udid)

    # ===================== POSTS / MAILBOX (807xx) =====================
    if pid_in == 80701 and 'get_post_list' in globals():
        return get_post_list(udid)
    if pid_in == 80703 and 'post_attach_receive' in globals():
        sn_list = inner_in.get("sn_list") or inner_in.get("post_sn_list") or inner_in.get("post_list") or None
        if isinstance(sn_list, list):
            sn_list = [int(x) for x in sn_list]
        else:
            sn_list = None
        return post_attach_receive(udid, sn_list)

    # ======= Achievements =======
    # Achievements: list/detail
    if pid_in == 80901:
        return handle_achievement_list(udid)
    
    # Achievements: update/recompute (stateless “poke”)
    if pid_in == 80903:
        return handle_achievement_update(udid)
    
    # Achievements: claim reward
    if pid_in == 80905:
        idx  = int(inner_in.get("index", 0))
        step = int(inner_in.get("step", 1))
        return handle_achievement_claim(udid, idx, step)
    # ======= Expedition / Eco / Temple =======
    if pid_in == 82810 and 'handle_dungeon_get_list' in globals():
        return handle_dungeon_get_list(udid)
    if pid_in == 82812 and 'handle_dungeon_create' in globals():
        idx = int(inner_in.get("dungeon_index") or inner_in.get("index") or 0)
        lvl = int(inner_in.get("dungeon_lev") or inner_in.get("dungeon_level") or 1)
        buy_type = int(inner_in.get("buy_type") or inner_in.get("trade_type") or 1)
        return handle_dungeon_create(udid, idx, lvl, buy_type)
    if pid_in == 82814 and 'handle_dungeon_success' in globals():
        return handle_dungeon_success(udid, inner_in)
    if pid_in == 82816 and 'handle_dungeon_fail' in globals():
        return handle_dungeon_fail(udid, inner_in)
    if pid_in == 82818 and 'handle_dungeon_use_consumable' in globals():
        use_type = int(inner_in.get("use_type") or 305)
        trade_type = int(inner_in.get("trade_type") or inner_in.get("buy_type") or 1)
        return handle_dungeon_use_consumable(udid, use_type, trade_type)
    if pid_in == 82205 and 'handle_expedition_end' in globals():
        exp_type = int(inner_in.get("type") or inner_in.get("expedition_type") or inner_in.get("index") or 0)
        return handle_expedition_end(udid, exp_type)
    if pid_in == 82209 and 'handle_expedition_upgrade' in globals():
        exp_type = int(inner_in.get("type") or inner_in.get("expedition_type") or 0)
        pay_type = int(inner_in.get("pay_type") or inner_in.get("upgrade_type") or 0)
        return handle_expedition_upgrade(udid, exp_type, pay_type)
    if pid_in == 82215 and 'handle_expedition_complete_all' in globals():
        return handle_expedition_complete_all(udid)

    if pid_in == 82217 and 'handle_ecobuff_buy' in globals():
        return handle_ecobuff_buy(udid)
    if pid_in == 82219 and 'handle_templebuff_ad' in globals():
        return handle_templebuff_ad(udid)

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
        return handle_get_worldboss(udid)
    if pid_in == 82702 and 'handle_worldboss_level_down' in globals():
        return handle_worldboss_level_down(udid)
    if pid_in == 82704 and 'handle_create_worldboss' in globals():
        bidx = int(inner_in.get("boss_index") or inner_in.get("index") or 0)
        return handle_create_worldboss(udid, bidx)
    if pid_in == 82708 and 'handle_fail_worldboss' in globals():
        return handle_fail_worldboss(udid)
    if pid_in == 82710 and 'handle_success_worldboss' in globals():
        rg = int(inner_in.get("reward_gem", 0))
        return handle_success_worldboss(udid, reward_gem=rg)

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
    if pid_in == 80803:
        index = int(inner_in.get("index", 0))
        return buy_shop_item_response(udid, index)

    # ===== world/camp heartbeat (82507) — guarded: no auto-buffs when disabled
    if pid_in == 82507:
        out = _ok_base()
        out.update({
            "is_new_post": False,
            "is_new_friend_request": False,
            "freebuy_remind_sec": 0,
            "event_type": 1, "event_status": 1, "event_remind_sec": 11111,
            "tutorial_index": 0,
        })
        # was: out["character_buff"] = world_get_character_buffs(udid)
        if AUTO_BUFFS_ENABLED:
            try:
                out["character_buff"] = world_get_character_buffs(udid)
            except Exception:
                pass
        return out
    

    # ===== WORLDZONE (82501) =====
    if pid_in == 82501:
        return world_handle_worldzone(udid)

    # Ad reward
    if pid_in == 82509:
        db.bump_counter(udid, "ad_count", 1)
        cur = db.adjust_currency(udid, gem=50)
        out = _ok_base(); out["remain_gem"] = cur["gem"]; return out

    # ===== GUILD RAID (84181..84196) =====
    if pid_in == 84181 and 'guild_raid_info' in globals():
        return guild_raid_info(udid)
    if pid_in == 84183 and 'guild_raid_boss_spawn' in globals():
        level   = int(inner_in.get("level") or 1)
        seconds = int(inner_in.get("seconds") or 3600)
        return guild_raid_boss_spawn(udid, level, seconds)
    if pid_in == 84185 and 'guild_raid_boss_end' in globals():
        return guild_raid_boss_end(udid)
    if pid_in == 84187 and 'guild_raid_member_list' in globals():
        return guild_raid_member_list(udid)
    if pid_in == 84189 and 'guild_raid_member_contribution' in globals():
        return guild_raid_member_contribution(udid)
    if pid_in == 84191 and 'guild_raid_boss_create' in globals():
        level   = int(inner_in.get("level") or 1)
        seconds = int(inner_in.get("seconds") or 3600)
        return guild_raid_boss_create(udid, level, seconds)
    if pid_in == 84193 and 'guild_raid_boss_finish' in globals():
        return guild_raid_boss_finish(udid)
    if pid_in == 84195 and 'guild_raid_reward' in globals():
        return guild_raid_reward(udid)

    # default generic-ok
    out = _ok_base()
    out["server_note"] = f"generic-ok for pid {pid_in}"
    return out

_LOG_SPAWN = str(os.environ.get("IRE_LOG_SPAWNS", "0")).lower() not in ("0", "", "false", "no")
def _log_spawn(*args):
    if _LOG_SPAWN:
        try:
            print("[CreateQuest]", *args)
        except Exception:
            pass
