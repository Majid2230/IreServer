# quests_bosscrack_handler.py
# WorldBoss + Crack logic extracted from quests_handler, exported with the same names.
from typing import Dict, Any, List, Optional, Tuple
import os, csv, time, random, re
from . import encounters, reward_skills, discovery
from expansion.shop100 import double_wounds
from expansion import composition, rifts, world_rules, rift_forge, bosses as boss_catalog
from .objectives import quest_rank, subquest_exp

from player_db import db  # persistent DB with thread lock
from WorldUtilities.item_handler import build_inventorydata, item_type_num_for_index

# ---------- Paths ----------
SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))  # Go up one level from QuestsHandlers
DB_DIR = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
WORLD_BOSS_CSV = os.path.join(DB_DIR, "SystemData_WorldBoss.csv")
CRACK_CSV      = os.path.join(DB_DIR, "SystemData_Crack.csv")
QUEST_CSV      = os.path.join(DB_DIR, "SystemData_Quest.csv")

# ---------- tiny helpers (duplicated locally to avoid circular imports) ----------
def _ok_base() -> Dict[str, Any]:
    return {"error_code": 0, "result": 0, "success": True, "status": 0}

def _as_int(v, default=0) -> int:
    try:
        if v is None: return int(default)
        if isinstance(v, bool): return int(v)
        if isinstance(v, (int,)): return int(v)
        if isinstance(v, float): return int(round(v))
        s = str(v).strip()
        if s == "": return int(default)
        f = float(s); i = int(f)
        return i if abs(f - i) < 1e-6 else int(round(f))
    except Exception:
        return int(default)

def _parse_list_ints(s: Optional[str]) -> List[int]:
    if not s: return []
    s = s.replace(" ", "")
    out: List[int] = []
    for chunk in s.replace("|", ",").split(","):
        if not chunk or chunk == "0": continue
        try:
            n = int(float(chunk))
        except Exception:
            continue
        if n != 0: out.append(n)
    return out


def _parse_list_uids(s: Optional[str]) -> List[str]:
    """Parse Quest CSV 'Monsters' tokens while preserving legacy formatting."""

    if not s:
        return []
    out: List[str] = []
    for chunk in str(s).replace("|", ",").split(","):
        token = (chunk or "").strip()
        if not token or token == "0":
            continue
        out.append(token)
    return out

# ====================================================================================
# WorldBoss CSV loader and handlers (names kept identical to original)
# ====================================================================================
class WorldBossCatalog:
    def __init__(self, path: str = WORLD_BOSS_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_grade = {}
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return

        grades = {}
        by: Dict[int, Dict[str, Any]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx: continue
                    data = {
                        "index": idx,
                        "boss_grade": _as_int(row.get("BossGrade"), 0),
                        "name": (row.get("Name") or "").strip(),
                        "retry_wait": _as_int(row.get("RetryWaitingTime"), 0),
                        "levelup_clear_count": _as_int(row.get("LevelUpClearCount"), 0),
                        "start_price": _as_int(row.get("StartPrice"), 0),
                        "event_start_price": _as_int(row.get("EventStartPrice"), 0),
                        "leveldown_price": _as_int(row.get("LevelDownPrice"), 0),
                        "levelup_reward_gem": _as_int(row.get("LevelupRewardGem"), 0),
                        "boss_level": _as_int(row.get("BossLevel"), 1),
                        "bonus_drop_items": _parse_list_ints(row.get("BonusDropItems")),
                        "bonus_days": _parse_list_uids(row.get("BonusDays")),
                    }
                    grades[idx, data["boss_grade"]] = data
                    if idx not in by or data["boss_grade"] < by[idx]["boss_grade"]:
                        by[idx] = data
                except (ValueError, TypeError):
                    continue
        self.by_grade = grades
        self.by_index = by
        self._mtime = m

    def get(self, index: int) -> Optional[Dict[str, Any]]:
        self._load(); return self.by_index.get(int(index))

    def first_index(self) -> int:
        self._load(); return min(self.by_index.keys()) if self.by_index else 1

worldboss = WorldBossCatalog()

def _ensure_worldboss_state(udid, index=0):
    p = db.get_player(udid)
    index = int(index or p.get("current_boss") or worldboss.first_index())
    return p.setdefault("world_bosses", {}).setdefault(str(index), {
        "index": index, "grade": 1, "top": 1, "clear_count": 0,
        "last_open": 0, "active": False, "tries": 0,
    })


def bonus_left(row, now):
    # WorldBossTaskViewer's timer marks the daily bonus pool, not an
    # entry cooldown. The original RetryWaitingTime is zero for all 140 rows.
    weekday = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[time.gmtime(now).tm_wday]
    return 86400 - now % 86400 if weekday in row["bonus_days"] else 0


def _free_down(st):
    return max(0, st.get("free_down_at", 0) - int(time.time()))


def _boss_mail(udid, row):
    # WORLDBOSSLEVELUP and PostWorldbossLevelup specify inbox delivery.
    from WorldUtilities.postfriend_handler import _seed_posts_if_empty
    _seed_posts_if_empty(udid)
    posts = db.get_player(udid)["posts"]
    reached = worldboss.by_grade[row["index"], row["boss_grade"]+1]["boss_level"]
    posts.append(dict(post_sn=max(m["post_sn"] for m in posts)+1, post_type=150,
                      title=str(reached), day_count=reached, quest_index=row["index"],
                      created_at=int(time.time()), expire_at=0, is_attach_received=False,
                      gem=row["levelup_reward_gem"]))


def _guild_fame(player, quest):
    guild = db.data.get("guilds", {}).get(str(player.get("guild_sn")))
    if guild and str(player["character_sn"]) in guild["members"]:
        from WorldUtilities import guilds
        visible = guilds.visible_guilds(player)
        if str(player["guild_sn"]) not in visible:
            return
        guilds.season(visible, int(time.time()))
        guild["members"][str(player["character_sn"])]["contribution"] += quest["earn_guild_fame"]


def handle_get_worldboss(udid, boss_index=0):
    st = _ensure_worldboss_state(udid, boss_index)
    if not worldboss.get(st["index"]):
        return {"error_code": 401}
    return dict(_ok_base(), boss_index=st["index"], clear_count=st["clear_count"],
                boss_grade=st["grade"], boss_top_grade=st["top"], remain_free_level_down_sec=_free_down(st))


def handle_worldboss_level_down(udid, boss_index=0):
    st = _ensure_worldboss_state(udid, boss_index)
    if not worldboss.get(st["index"]) or st["active"] or st["grade"] <= 1:
        return {"error_code": 403}
    if _free_down(st):
        row = worldboss.by_grade[st["index"], st["grade"]]
        gap = db.get_player(udid)["character_level"] - row["boss_level"]
        price = row["leveldown_price"] + max(0, gap)*5
        if db.get_currency(udid)["gem"] < price:
            return {"error_code": 302}
        db.adjust_currency(udid, gem=-price)
    else:
        # One free reduction per boss every 24 hours is a local rule.
        st["free_down_at"] = int(time.time()) + 86400
    st.update(grade=st["grade"] - 1, clear_count=0, tries=0)
    db._save()
    return dict(_ok_base(), remain_gem=db.get_currency(udid)["gem"], clear_count=0,
                boss_grade=st["grade"], remain_free_grade_down_sec=_free_down(st))


def cancel_unaffordable_boss(udid):
    """An interrupted boss cannot be reopened below WorldBossSection's price.

    Only a fresh Android login may cancel an unexpired, unused solo entry.
    The receipt belongs to the battle, so a result, expiry or another scene
    invalidates it. Older saves without a verified debit are left untouched.
    """
    player = db.get_player(udid)
    battle = player.get("battle", {})
    receipt = battle.get("boss_payment")
    if not receipt or battle.get("mode") != "boss" or battle["expires"] <= time.time():
        return
    index = player.get("current_boss")
    st = player.get("world_bosses", {}).get(str(index))
    if (not st or not st.get("active") or not st.get("start") or not st.get("tries")
            or st.get("revives_used") or st.get("summon_used")
            or (index, st["grade"]) != (battle["quest_index"], battle["quest_level"])):
        return
    row = worldboss.by_grade.get((index, st["grade"]))
    from expansion import festival
    paid_price = row and row["event_start_price" if festival.run(player).get("bonus")==1 else "start_price"]
    if (not row or receipt["bone"] != paid_price
            or player["currency"]["bone"] >= row["start_price"]):
        return
    encounters.end(player)
    st.update(tries=st["tries"] - 1, last_open=receipt["previous_open"])
    db.adjust_currency(udid, bone=receipt["bone"])


def handle_create_worldboss(udid, boss_index=0, grade=0, *, replay=False):
    from .otherquests_handler import get_character_buffs

    st = _ensure_worldboss_state(udid, boss_index)
    index, level = st["index"], st["grade"]
    if index in world_rules.GATES:
        from .world_handler import expansion_unlocked
        if not expansion_unlocked(udid, index):
            return {"error_code": 403}
    if grade and grade != level:
        return {"error_code": 403}
    row = worldboss.by_grade.get((index, level))
    quest = _quests_module().quests.get_exact(index, level)
    if not row or not quest:
        return {"error_code": 401}
    if st["active"] and st.get("start"):
        if encounters.solo():
            # The fresh Android scene creates a new QuestRecorder. Match its
            # revive menu exactly once, retaining the original loot and expiry.
            battle = db.get_player(udid).get("battle", {})
            if battle.get("mode") == "boss" and battle.pop("android_resume", False):
                # Pricing restarts per scene. S+ eligibility lasts for the
                # whole attempt, including any number of later reconnects.
                if st.pop("revives_used", 0):
                    battle["revived_before_resume"] = True
                st.pop("revive_potions", None)
            # 82705 replaces both cached client values, including any changes
            # from mail, login rewards and blessings since the paid start.
            return dict(st["start"], remain_bone=db.get_currency(udid)["bone"],
                        character_buff=get_character_buffs(udid))
        return st["start"]
    if replay and level not in st.get("cleared", ()):
        return {"error_code": 403}
    if (index, level + 1) not in worldboss.by_grade and st["clear_count"] >= 3:
        return {"error_code": 403}
    from expansion.honing import TIMED
    timed = bonus_left(row, int(time.time()))
    hone = TIMED.get(index) if timed else None
    if timed:
        # Keep ordinary pickups, carves and Discovery on their original
        # pool. The additional timed material is saved at paid entry.
        quest = dict(quest, drop_items=[v for v in row["bonus_drop_items"] if not 98205 <= v <= 98208])
    bosses = _build_boss_spawn_data(quest, index, level)
    if not bosses:
        return {"error_code": 9995}
    player = db.get_player(udid)
    from expansion import festival
    price = festival.fee(player,row)
    if price is None:
        return {"error_code": 9995}
    if player["currency"]["bone"] < price:
        return {"error_code": 317}
    cur = db.adjust_currency(udid, bone=-price)
    encounters.begin(player, "boss", quest)
    if encounters.solo():
        player["battle"]["boss_payment"] = dict(bone=price, previous_open=st.get("last_open", 0))
    player["current_boss"] = index
    points = _quests_module().spawner_index.find_spawners_for_quest(index, ("Companion",))
    result = dict(_ok_base(), remain_bone=cur["bone"], boss_index=index, boss_grade=level,
                  boss_data=bosses, comrade_data=encounters.allies(udid, points),
                  is_first_try=st["tries"] == 0, character_buff=get_character_buffs(udid))
    st["timed_hone"] = random.choice(hone) if hone else 0
    st.update(last_open=int(time.time()), active=True, tries=st["tries"] + 1, start=result,
              quest_index=index, quest_level=level,
              loot=encounters.loot_budget(bosses))
    db._save()
    return result


def handle_fail_worldboss(udid):
    st = _ensure_worldboss_state(udid)
    if not st["active"]:
        return {"error_code": 9997}
    encounters.end(db.get_player(udid))
    db._save()
    return dict(_ok_base(), achieve_update_datas=[])


def _clear_bonuses(packet, reward_exp, reward_gold, *, world_boss=False):
    if encounters.solo():
        return reward_skills.bonuses(packet, reward_exp, reward_gold, world_boss=world_boss)
    return reward_skills.Bonuses(max(0, int(packet.get("add_reward_exp", 0))),
                                 max(0, int(packet.get("add_reward_gold", 0))))


def handle_success_worldboss(udid, packet, *, replay=False):
    st = _ensure_worldboss_state(udid)
    if not st["active"]:
        return {"error_code": 9997}
    index, grade = st["index"], st["grade"]
    row = worldboss.by_grade[index, grade]
    quest = _quests_module().quests.get_exact(index, grade)
    if not encounters.valid_summons(st, packet):
        return {"error_code": 1010}
    if not encounters.valid_pickups(st.get("loot", {}), packet.get("items_drop") or []):
        return {"error_code": 306}
    player = db.get_player(udid)
    reward_exp, reward_gold = encounters.level_rewards(player, quest)
    bonuses = _clear_bonuses(packet, reward_exp, reward_gold, world_boss=True)
    if bonuses is None:
        return {"error_code": 9999}
    from expansion import festival
    seasonal=festival.victory(player,festival.run(player),row)
    # encounters.end clears this boss's offered loot.
    bonus_items = discovery.rewards(bonuses.discovery_bp, st.get("loot"))
    double_wounds(bonus_items)
    from expansion.honing import TIMED
    timed = st.pop("timed_hone", 0)
    if timed in TIMED.get(index, ()):
        bonus_items.append(_itemdata_entry(timed))
    if rifts.index(4,5) in cracks.by_index:
        shard = rifts.rematch_shard(player,index,grade)
        if shard:
            bonus_items.append(_itemdata_entry(shard))
    revived = st.get("revives_used") or player.get("battle", {}).get("revived_before_resume")
    rank = quest_rank(quest, packet, revived)
    encounters.end(player)
    # Echo cannot promote a boss. At the final grade the counter instead
    # tracks the three-entry limit, shared by manual and replay victories.
    if not replay or (index,grade+1) not in worldboss.by_grade:
        st["clear_count"] += 1
    first = grade not in st.setdefault("cleared", [])
    if replay and first:
        return {"error_code": 403}
    if first:
        st["cleared"].append(grade)
    level_up = gem = 0
    if not replay and st["clear_count"] >= row["levelup_clear_count"] and (index, grade+1) in worldboss.by_grade:
        st.update(grade=grade+1, clear_count=0, tries=0)
        level_up = 1
        if st["grade"] > st["top"]:
            st["top"] = st["grade"]
            gem = row["levelup_reward_gem"]
            level_up = 2 if gem else 1
            if gem:
                _boss_mail(udid, row)
            from expansion.vanilla_world import promotion
            promotion(udid, st, row, worldboss)
    # Grade is the paid encounter. st may already point at the next grade.
    # Award once at victory, separate from pickups, break parts and discovery.
    if index == 176080 and encounters.solo():
        from expansion import balance87
        bonus_items.extend(_itemdata_entry(i,n) for i,n in balance87.victory(player,st,grade,replay))
    bonus_items += _boss_bonuses(player, index, packet)
    bonus_items += [_itemdata_entry(item,qty) for item,qty in seasonal]
    drops = [_itemdata_entry(item["item_index"], item["item_count"]) for item in packet.get("items_drop") or []]
    slots = encounters.grant(udid, drops + bonus_items)
    _guild_fame(player, quest)
    extra_exp = bonuses.exp + subquest_exp(quest, packet, reward_exp)
    reward_exp, extra_exp, reward_gold, extra_gold = reward_skills.payout(
        quest, reward_exp, extra_exp, reward_gold, bonuses.gold, encounters.solo())
    cur = db.adjust_currency(udid, gold=reward_gold + extra_gold)
    exp = _add_character_exp(udid, reward_exp + extra_exp)
    db._save()
    return dict(_ok_base(), boss_index=index, boss_level=grade, level_up_type=level_up,
                ClearCount=st["clear_count"], clear_rank=rank,
                get_exp=extra_exp, reward_exp=reward_exp, remain_exp=exp, get_gold=extra_gold,
                reward_gold=reward_gold, remain_gold=cur["gold"], get_items_drop=drops,
                get_quest_Items=bonus_items, total_remain_items=slots, achieve_update_datas=[],
                is_new_clear=first, shop_index=0)


class CrackCatalog:
    def __init__(self, path: str = CRACK_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}; self._mtime = 0.0; return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime: return

        by: Dict[int, Dict[str, Any]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx: continue
                    by[idx] = {
                        "index": idx,
                        "name": (row.get("Name") or "").strip(),
                        "offering_index": _as_int(row.get("OfferingIndex"), 0),
                        "offering_amount": _as_int(row.get("OfferingAmount"), 0),
                        "limit_player": _as_int(row.get("LimitPlayer"), 0),
                        "open_time": _as_int(row.get("OpenTime"), 0),
                        "join_bone": _as_int(row.get("JoinBone"), 0),
                        "reward_type": (row.get("SummonerRewardType") or "").strip(),
                        "reward_index": _as_int(row.get("SummonerRewardIndex"), 0),
                        "reward_amount": _as_int(row.get("SummonerRewardAmount"), 0),
                        "difficulty": _as_int(row.get("Difficulty"), 0),
                        "quest_index": _as_int(row.get("QuestIndex"), 0),
                        "quest_level": _as_int(row.get("QuestLevel"), 0),
                        "summon_gem": _as_int(row.get("SummonGem"), 0),
                        "quest_scene": (row.get("QuestScene") or "").strip(),
                    }
                except Exception:
                    pass
        self.by_index = by
        self._mtime = m

    def get(self, index: int) -> Optional[Dict[str, Any]]:
        self._load(); return self.by_index.get(int(index))

    def first_index(self) -> int:
        self._load(); return min(self.by_index.keys()) if self.by_index else 1

cracks = CrackCatalog()


class TimeSpaceQuestCatalog:
    def __init__(self, path: str = QUEST_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[int, Dict[str, Any]]] = {}
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}
            self._mtime = 0.0
            return

        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return

        by: Dict[int, Dict[int, Dict[str, Any]]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    idx = _as_int(row.get("Index"), 0)
                    lvl = _as_int(row.get("QuestLevel"), 0)
                    if not idx or lvl <= 0:
                        continue
                    qtype = (row.get("QuestType") or "").strip().lower()
                    if "crack" not in qtype:
                        continue

                    monsters_raw = (row.get("Monsters") or "")
                    meta = {
                        "index": idx,
                        "level": lvl,
                        "name": (row.get("Name") or "").strip(),
                        "quest_type": (row.get("QuestType") or "").strip(),
                        "play_level": _as_int(row.get("PlayLevel"), 0),
                        "prev_index": _as_int(row.get("PrevIndex"), 0),
                        "prev_level": _as_int(row.get("PrevLevel"), 0),
                        "limit_time": _as_int(row.get("LimitTime"), 0),
                        "exp": _as_int(row.get("EXP"), 0),
                        "gold": _as_int(row.get("Gold"), 0),
                        "event_exp": _as_int(row.get("EventExp"), 0),
                        "event_gold": _as_int(row.get("EventGold"), 0),
                        "reward_item_index": _as_int(row.get("RewardItemTable"), 0),
                        "reward_item_count": _as_int(row.get("RewardItemCount"), 0),
                        "event_reward_item_index": _as_int(row.get("EventRewardItemTable"), 0),
                        "event_reward_item_count": _as_int(row.get("EventRewardItemCount"), 0),
                        "recovery_potion": _as_int(row.get("RecoveryPotion"), 0),
                        "revive_potion": _as_int(row.get("RevivePotion"), 0),
                        "revive_limit": _as_int(row.get("ReviveLimit"), 0),
                        "scene": (row.get("Scene") or "").strip(),
                        "act": _as_int(row.get("Act"), 0),
                        "add_friend": _as_int(row.get("AddFriend"), 0),
                        "expedition": _as_int(row.get("Expedition"), 0),
                        "event_flow": (row.get("EventFlow") or "").strip(),
                        "monsters": _parse_list_uids(monsters_raw),
                        "monsters_raw": monsters_raw,
                        "recommend_level": _as_int(row.get("RecommendLevel"), 0),
                        "recommend_attack": _as_int(row.get("RecommendAttack"), 0),
                        "recommend_defense": _as_int(row.get("RecommendDefense"), 0),
                        "subquests": [
                            _as_int(row.get("SubQuest1"), 0),
                            _as_int(row.get("SubQuest2"), 0),
                            _as_int(row.get("SubQuest3"), 0),
                        ],
                        "drop_items": _parse_list_ints(row.get("DropItems")),
                        "corrupt_buff": (row.get("CorruptBuff") or "").strip(),
                        "companion_buff": (row.get("CompanionBuff") or "").strip(),
                        "first_clear_reward": _as_int(row.get("FirstClearReward"), 0),
                        "enable_auto_fight": _as_int(row.get("EnableAutoFight"), 0),
                        "earn_guild_fame": _as_int(row.get("Earn_GuildFame"), 0),
                    }
                    by.setdefault(idx, {})[lvl] = meta
                except Exception:
                    pass

        self.by_index = by
        self._mtime = m

    def levels(self, index: int) -> Dict[int, Dict[str, Any]]:
        self._load()
        return self.by_index.get(int(index), {})

    def get(self, index: int, level: int) -> Optional[Dict[str, Any]]:
        return self.levels(index).get(int(level))


timespace_quests = TimeSpaceQuestCatalog()


def _empty_itemdata() -> Dict[str, Any]:
    return {"inven_sn": 0, "item_index": 0, "item_type": 0, "item_count": 0}


# Client enum from BMNet.CrackStatusType
CRACK_STATUS_STANDBY = 0
CRACK_STATUS_SHARE = 1
CRACK_STATUS_IN_RIFT = 2


def _quests_module():
    import sys
    import importlib

    mod = sys.modules.get("QuestsHandlers.quests_handler")
    if mod is None:
        mod = importlib.import_module("QuestsHandlers.quests_handler")
    return mod


def _itemdata_entry(item_index: int, count: int = 1) -> Dict[str, Any]:
    idx = int(item_index)
    cnt = int(count)
    if idx <= 0 or cnt <= 0:
        return _empty_itemdata()
    return {
        "inven_sn": 0,
        "item_index": idx,
        "item_type": int(item_type_num_for_index(idx)),
        "item_count": cnt,
    }



def _monster_part_itemdatas(
    monster_index: int,
    drop_indices: Optional[List[int]] = None,
    *, breakable: bool = False,
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    parts: List[Dict[str, Any]] = []
    if drop_indices:
        for raw_idx in drop_indices:
            item_idx = _as_int(raw_idx, 0)
            if item_idx <= 0:
                continue
            if int(item_type_num_for_index(item_idx)) == 300:
                parts.append(_itemdata_entry(item_idx, 1))
            if len(parts) == 3:
                break
    if parts:
        # The original boss and rift rows have one roll on each breakable
        # part. DropItem.PickUp reads Grade even on a single part drop, so
        # index zero would cause a null lookup on a chest or tail pickup.
        if breakable:
            return tuple(dict(parts[n % len(parts)]) for n in range(3))
        while len(parts) < 3:
            parts.append(_empty_itemdata())
        return parts[0], parts[1], parts[2]

    if drop_indices:
        for raw_idx in reversed(drop_indices):
            item_idx = _as_int(raw_idx, 0)
            if item_idx > 0:
                return _itemdata_entry(item_idx, 1), _empty_itemdata(), _empty_itemdata()

    return _empty_itemdata(), _empty_itemdata(), _empty_itemdata()


def _rift_pickups(qh, depth, profile, offers, *, allowed=None):
    """Roll once at entry. Never let the generic shuffle re-add a failed weapon."""
    gear=rifts.gear
    candidates=gear.common_slots(depth,profile,*(random.randrange(100) for _ in range(3)))
    if allowed is not None:
        candidates = ([i for i in pool if i in allowed] for pool in candidates)
    fixed=[random.choice(pool) for pool in candidates if pool]
    equipment=set(gear.main_gear(depth,profile))
    supplies=[j for j in offers if j not in equipment]
    # Kerr's only ordinary award is a stackable seal. Additional slots
    # award another unit, never an extra roll on her accessory table.
    if not fixed and supplies == [gear.SEAL]:
        supplies *= 3
    selected=[qh._drop_items_for_row({"drop_items":[j]})[0] for j in fixed]
    return selected+qh._drop_items_for_row({"drop_items":supplies})[:3-len(selected)]


def _boss_pickup_count(*, world_or_rift=False):
    """One count per Rift boss or non-Rift room, including three-item wins."""
    # Rifts and World Bosses: 40/45/15 percent for exactly 1/2/3 pickups.
    second, third = (60, 15) if world_or_rift else (40, 10)
    roll = random.randrange(100)
    return 1 + (roll < second) + (roll < third)


def _rank_rift_pickups(catalog, actors, offers):
    """Weight ranks within a won family, keeping the original rarity and slot.

    Build 251 supplies the gallery but no grade odds. Use local weights from
    low to high. A native actor draws without replacement, so a second copy
    of that family must use one of its remaining ranks.
    """
    weights = {2: (7, 3), 3: (6, 3, 1)}
    by_id = {}
    for line in catalog.equipment_ranks(offers):
        odds = weights.get(len(line), range(len(line), 0, -1))
        tickets = tuple(i for i, n in zip(line, odds) for _ in range(n))
        for i in line:
            by_id[i] = tickets
    for actor in actors:
        used = set()
        for drop in actor["drop_items"]:
            tickets = by_id.get(drop["item_index"])
            if tickets:
                awarded = random.choice([i for i in tickets if i not in used])
                drop["item_index"] = awarded
                used.add(awarded)


def _limit_boss_pickups(actors, *, world_or_rift=False):
    """Retain a single roll across shared World Boss and dungeon rooms."""
    owners = [actor["drop_items"] for actor in actors if actor["drop_items"]]
    if not owners:
        return
    count = _boss_pickup_count(world_or_rift=world_or_rift)
    if len(owners) == 1:
        del owners[0][count:]
        return
    candidates = [(drops, item) for drops in owners for item in drops]
    random.shuffle(candidates)
    for drops in owners:
        drops.clear()
    for drops, item in candidates[:count]:
        drops.append(item)


def _support_pickups(qh, tiers, supplies, *, sword=False):
    """Use V's normal weapon and rarity odds for the native Pale and Sunken sets."""
    gear = rifts.gear
    def choose(pool):
        return pool[int(random.randrange(100) < gear.UPPER_PERCENT)]
    fixed = []
    if sword and random.randrange(100) < gear.WEAPON_PERCENT[5]:
        fixed.append(choose(tiers)[0])
    fixed.append(random.choice(choose(tiers)[int(sword):]))
    return ([_itemdata_entry(i) for i in fixed] +
            qh._drop_items_for_row({"drop_items": supplies})[:3-len(fixed)])


def _actor_pickups(qh, card, actor, offers):
    """Make an actor's ordinary roll from its own part of the preview."""
    returns = rifts.returns
    gear = rifts.gear
    if card == rifts.LYRIUS:
        # Keep neutral accessories on both tables. Only the king carries
        # his sword fragment. Never identify an actor by its spawn order.
        eligible = [i for i in offers if 98950 <= i <= 98971 or
                    ((i in rifts.PALE_II) == (actor == rifts.PALE))]
        return qh._drop_items_for_row({"drop_items": eligible})
    if card not in rifts.ALL_CARDS:
        return qh._drop_items_for_row({"drop_items": offers})
    d, lead = rifts.ALL_CARDS[card]
    if card in (returns.KING, returns.MORGAN):
        extra = rifts.EXTRA_LOOT[card]
        offers = [i for i in offers if i not in extra]
        if actor == returns.SON or actor in {guard for _,guard,_ in returns.GUARDS}:
            supplies = [i for i in offers if 98950 <= i <= 98973 or i in gear.mats(d)]
            if actor == returns.SON:
                return _support_pickups(qh, rifts.PALE_V, supplies, sword=True)
            return _support_pickups(qh, rifts.SUNKEN_V, supplies + [rifts.SUNKEN_PART])
    profile = lead
    if (d,lead) in returns.PARTIES:
        members = returns.members(d,lead)
        profile = next(k for k in members if returns.actor(d,k) == actor)
        other = set()
        for k in members:
            if k != profile:
                other.update(gear.main_gear(d,k))
                other.add(rift_forge.BREAKS[card] if k == lead else rift_forge.WING_PARTS[d,k])
        offers = [i for i in offers if i not in other]
    # The two wardens and Mot's two bodies share their respective sets.
    # Assign separate pieces without creating additional rare clear rolls.
    if card in (boss_catalog.THRONE, returns.MOT):
        if card == boss_catalog.THRONE:
            types = {"Head","Upper","Lower"} if actor == boss_catalog.CROWN else {"Gloves","Boots"}
        elif actor == returns.RIDER:
            types = {"Gauntlet","Lance","Gloves","Boots"}
        else:
            types = {"Blade","Dual","Head","Upper","Lower"}
        own = {j for j in gear.main_gear(d,profile) if qh._items_index.info(j)["type"] in types}
        return _rift_pickups(qh,d,profile,offers,allowed=own)
    return _rift_pickups(qh,d,profile,offers)


def _bind_throne(actors):
    """Upgrade a solo Crown packet once, retaining its original pickup rolls."""
    if len(actors) != 1 or actors[0]["index"] != boss_catalog.CROWN:
        return
    (uid, actor, _), = rifts.returns.SPAWNS[boss_catalog.THRONE]
    # Only pre-pair saves use this path. Never generate an extra roll on resume.
    offerings = actors[0]["drop_items"]
    drops = [offerings.pop()] if len(offerings) > 1 else []
    parts = _monster_part_itemdatas(actor, [rift_forge.BREAKS[boss_catalog.THRONE]], breakable=True)
    actors.append(dict(uid=uid, spawner_type=2, index=actor, drop_items=drops,
                       parts1_item=parts[0], parts2_item=parts[1], parts3_item=parts[2]))


def _build_boss_spawn_data(quest_row: Optional[Dict[str, Any]], quest_index: int, quest_level: int) -> List[Dict[str, Any]]:
    if not quest_row:
        return []

    qh = _quests_module()
    entries = qh.spawner_index.find_spawners_for_quest(quest_index, ("Boss",))
    raw_slots = qh._monster_slots_for_row(quest_row)
    slots = [i for i in raw_slots if i and qh.monsters.get(i)]
    if not entries or not slots:
        return []
    result = []
    for sp in entries:
        shadow = False
        # Blood Memory numbers its spawners explicitly. Dungeon boss scenes
        # contain both MonsterSpawner and BossSpawner with unrelated UIDs.
        if quest_row["quest_type"] == "BloodMemory" and sp.get("name", "").startswith("Boss_"):
            number = int(sp["name"].split("_")[1])
            if not 1 <= number <= len(raw_slots) or not raw_slots[number - 1]:
                continue
            idx = raw_slots[number - 1]
            if not qh.monsters.get(idx):
                return []
        elif quest_row["quest_type"] == "Dungeon":
            idx = slots[-1]
        elif quest_row["quest_type"] == "TimeSpaceCrack" and rifts.scene_id(quest_index) != quest_index:
            # New quests bind the chosen actor directly. Reusing a rig at a
            # different level must not change the original card's selection.
            idx = slots[0]
            extra = rifts.returns.NATIVE_EXTRA.get(quest_index)
            if extra and sp.get("name")==extra[0]:
                idx = extra[1]
                shadow = True
        elif quest_row["quest_type"] == "TimeSpaceCrack":
            # The upper tiers reuse the low-tier species ID in Monsters.
            # Resolve the original model at this rift's recommended level.
            resource = qh.monsters.get(slots[0])["resource"]
            shadow = sp.get("parent") == "LyriusShadow" and sp.get("name") == "Shadow"
            if shadow:
                resource = "EliteBoss/LyriusShadow_EliteBoss_001"
            matches = [m["index"] for m in qh.monsters.by_index.values()
                       if m["resource"] == resource and m["level"] == quest_row["recommend_level"]
                       and not (181000 <= m["index"] < 183000)]
            if len(matches) != 1:
                return []
            idx = matches[0]
        else:
            idx = slots[0]
        # Native parts are fixed by body location. Supply the ingredient
        # independently of the shuffled pickups (which can include shards).
        ingredient = rift_forge.BREAKS.get(quest_index) or rift_forge.native_part(quest_index)
        if ingredient and item_type_num_for_index(ingredient) == 300:
            materials = [ingredient]
        else:
            materials = [96200] if quest_index in (175050,175150,175250) else quest_row.get("drop_items") or []
        p1, p2, p3 = _monster_part_itemdatas(
            idx, [] if shadow else materials,
            breakable=quest_row["quest_type"] in ("WorldBoss", "TimeSpaceCrack"))
        # World Boss equipment uses a family carving alongside the Wound.
        # Leave the first two Wound slots and the timed pickup roll intact.
        if quest_index in composition.WORLD_PARTS and not shadow:
            p3 = _itemdata_entry(composition.WORLD_PARTS[quest_index])
        offers = quest_row
        if quest_index in (176050,176060,176070):
            # The statue's first displayed shard occupies the guaranteed
            # pickup, including on timed clears.
            first = next((v for v in materials if 3100000 <= v < 3100300), None)
            if first is not None:
                offers = dict(quest_row, featured_ids={first})
        # Generate Rift loot after all spawners have their final actor ID.
        result.append(dict(uid=sp["guid"], spawner_type=2, index=idx,
                           drop_items=[] if quest_row["quest_type"] == "TimeSpaceCrack"
                           else qh._drop_items_for_row(offers),
                           parts1_item=p1, parts2_item=p2, parts3_item=p3))
    if quest_index == boss_catalog.THRONE and (
            slots != [boss_catalog.CROWN, boss_catalog.VEIL] or len(result) != 1):
        return []
    for uid, actor, _ in rifts.returns.SPAWNS.get(quest_index, ()):
        parts = [_empty_itemdata() for _ in range(3)]
        if quest_index != rifts.returns.MORGAN:
            if quest_index == boss_catalog.THRONE:
                material = rift_forge.BREAKS[quest_index]
            else:
                d, lead = rifts.RETURNS[quest_index]
                member = next(p for p in rifts.returns.members(d,lead) if rifts.returns.actor(d,p)==actor)
                material = rift_forge.WING_PARTS[d,member]
            parts = _monster_part_itemdatas(actor,[material],breakable=True)
        result.append(dict(uid=uid, spawner_type=2, index=actor, drop_items=[],
                           parts1_item=parts[0],parts2_item=parts[1],parts3_item=parts[2]))
    if quest_row["quest_type"] == "WorldBoss":
        _limit_boss_pickups(result, world_or_rift=True)
        # Roll slots, types and body parts exactly as before. Set stacks before
        # persisting the encounter budget so normal play and Echo agree.
        for actor in result:
            double_wounds(actor["drop_items"])
            double_wounds(actor[k] for k in ("parts1_item", "parts2_item", "parts3_item"))
    elif quest_row["quest_type"] == "TimeSpaceCrack":
        offers = [i for i in quest_row["drop_items"] if i != rifts.SHARD]
        for spawn in result:
            rolls = _actor_pickups(qh, quest_index, spawn["index"], offers)
            spawn["drop_items"] = rolls[:_boss_pickup_count(world_or_rift=True)]
        _rank_rift_pickups(qh._items_index, result, offers)
    return result


# Each paid rift lives on the summoner. Participants reference the same
# record by serial, so a clear never removes another participant's attempt.
# The HTTP dispatcher holds db.packet() across each request.
def _ensure_crack_state(udid):
    player = db.get_player(udid)
    state = player.setdefault("cracks", {})
    state.setdefault("open", [])
    return state


def _can_enter(player, row):
    # CrackSection uses Util.IsClearedQuest, which checks the highest
    # completed difficulty for this stage (including restored old saves).
    from expansion.campaign_repair import retained
    if retained(player, row["quest_index"], row["quest_level"]):
        return True
    cleared = _quests_module()._collect_cleared_map(player.get("quests", {}))
    return any(cleared.get(f"{row['quest_index']}:{level}") for level in range(row["quest_level"], 7))


def _boss_bonuses(player, index, request):
    """Award once inside the accepted victory transaction, outside pickup and Discovery pools."""
    from expansion import journey
    rewards = journey.mastery(player, index, request)
    if journey.local():
        def unlocked(card):
            row = cracks.get(card)
            return row is not None and _can_enter(player, row)
        offering = rifts.klaus_bonus(unlocked)
        if offering is not None:
            rewards.append(offering)
    return [_itemdata_entry(item) for item in rewards]


def _available(udid):
    """One visible row per index, as required by CrackTabControl.SetList."""
    now = int(time.time())
    p = db.get_player(udid)
    sn = p["character_sn"]
    visible = {}
    for owner in ([p] if encounters.solo() else db.data["players"].values()):
        if not owner.get("cracks"):
            continue
        state = owner["cracks"]
        live = state["open"] = [r for r in state.get("open", []) if r.get("end_ts", 0) > now]
        for rift in live:
            index = rift.get("crack_index")
            if not cracks.get(index or 0) or not rift.get("crack_sn"):
                continue
            # Older local saves only kept joined_count and the owner.
            participants = rift.setdefault("participants", [owner["character_sn"]])
            if sn in rift.get("completed", []) or sn in rift.get("hidden", []):
                continue
            if sn in participants:
                visible[index] = rift
            elif sn in rift.get("invited", []) and udid in owner.get("friends", []):
                visible.setdefault(index, rift)
    return visible


def _cards(udid):
    sn = db.get_player(udid)["character_sn"]
    now = int(time.time())
    return [dict(crack_sn=r["crack_sn"], crack_index=idx, play_end_sec=max(0, r["end_ts"] - now),
                 master_character_name=r["master_character_name"],
                 add_member_count=max(0, cracks.get(idx)["limit_player"] - len(r["participants"])),
                 status_type=CRACK_STATUS_IN_RIFT if sn in r["participants"] else CRACK_STATUS_SHARE)
            for idx, r in _available(udid).items()]


def handle_crack_list(udid):
    return dict(_ok_base(), cracks_data=_cards(udid))


def handle_crack_share_del(udid, crack_ref):
    rift = _available(udid).get(_as_int(crack_ref))
    if not rift:
        return {"error_code": 953}
    sn = db.get_player(udid)["character_sn"]
    if sn in rift["participants"]:
        return {"error_code": 512}
    rift.setdefault("hidden", []).append(sn)
    return handle_crack_list(udid)


def handle_crack_open(udid, index, *, is_gem=False):
    row = cracks.get(index)
    if not row or not timespace_quests.get(index, 1):
        return {"error_code": 953}
    player = db.get_player(udid)
    if not player.get("character_sn") or not _can_enter(player, row):
        return {"error_code": 403}
    # Reject stale catalogs instead of accepting the old free/one-shard rates.
    if index in rifts.PRELUDE_PRICES and (
            row["offering_index"] != 96200 or
            (row["offering_amount"], row["summon_gem"]) != rifts.PRELUDE_PRICES[index]):
        return {"error_code": 953}
    if index in _available(udid):
        return {"error_code": 952}
    item = _empty_itemdata()
    if is_gem:
        if player["currency"]["gem"] < row["summon_gem"]:
            return {"error_code": 302}
        db.adjust_currency(udid, gem=-row["summon_gem"])
    else:
        idx, amount = row["offering_index"], row["offering_amount"]
        slot = next((s for s in player["inventory"] if s["item_index"] == idx and
                     s["item_count"] >= amount and not s.get("is_lock")), None)
        if not slot:
            return {"error_code": 954}
        result = db.consume_inventory_slot(udid, slot["inven_sn"], amount)
        item = dict(inven_sn=slot["inven_sn"], item_index=idx,
                    item_type=item_type_num_for_index(idx), item_count=result["remaining"])

    # Serial allocation is inside the save transaction, including same-second opens.
    serial = db.data.get("next_crack_sn", 1)
    db.data["next_crack_sn"] = serial + 1
    invited = [] if encounters.solo() else [db.data["players"][key]["character_sn"] for key in player.get("friends", [])
               if key in db.data["players"] and db.data["players"][key].get("character_sn")]
    _ensure_crack_state(udid)["open"].append(dict(
        crack_sn=serial, crack_index=index, master_character_name=player["character_name"],
        end_ts=int(time.time()) + row["open_time"], owner_sn=player["character_sn"],
        participants=[player["character_sn"]], invited=invited, completed=[]))
    return dict(_ok_base(), remain_gem=player["currency"]["gem"], item_data=item, cracks_data=_cards(udid))


def handle_crack_join(udid, index=0):
    row = cracks.get(index)
    rift = _available(udid).get(index)
    if not row or not rift:
        return {"error_code": 953}
    player = db.get_player(udid)
    if player["character_sn"] in rift["participants"]:
        return {"error_code": 951}
    if not _can_enter(player, row):
        return {"error_code": 403}
    if len(rift["participants"]) >= row["limit_player"]:
        return {"error_code": 955}
    if player["currency"]["bone"] < row["join_bone"]:
        return {"error_code": 317}
    cur = db.adjust_currency(udid, bone=-row["join_bone"])
    rift["participants"].append(player["character_sn"])
    return dict(_ok_base(), remain_bone=cur["bone"], cracks_data=_cards(udid))


def _bad_attempt(request):
    if "ire_attempt" not in request:
        return False
    token = request["ire_attempt"]
    return type(token) is not str or re.fullmatch(r"[0-9a-f]{32}", token) is None


def _bind_attempt(state, token):
    # The native result has neither a room ID nor a purchase serial. Keep
    # accepted IDs across losses, supersession and opening the same card again.
    if token is None:
        state["active"].pop("ire_attempt", None)
    else:
        state["active"]["ire_attempt"] = token
        # Limit the save cost to 128 IDs per character. This filters recent
        # create replays only. Every result still needs the exact active ID.
        recent = state.setdefault("attempt_ids", [])
        recent.append(token)
        del recent[:-128]


def handle_create_crack(udid, index, *, extra=None):
    from .otherquests_handler import get_character_buffs
    request = extra or {}
    rift = _available(udid).get(index)
    player = db.get_player(udid)
    if not rift or player["character_sn"] not in rift["participants"]:
        return {"error_code": 957}
    level = int(request.get("crack_level", 1))
    quest = timespace_quests.get(index, level)
    if not quest:
        return {"error_code": 401}
    # Retransmitting a start must preserve the randomly generated boss drops.
    state = _ensure_crack_state(udid)
    prior = state.get("active", {})
    same = (prior.get("sn") == rift["crack_sn"] and prior.get("index") == index
            and prior.get("level") == level and bool(prior.get("start")))
    battle = player.get("battle", {})
    token = None
    if encounters.solo():
        if _bad_attempt(request):
            return {"error_code": 9999}
        token = request.get("ire_attempt")
        previous = prior.get("ire_attempt")
        resume = battle.get("mode") == "rift" and battle.get("android_resume")
        if token is not None and token == previous:
            # After login the next scene must present a fresh ID. A delayed
            # duplicate from the previous scene must not reset its revives.
            if not same or resume:
                return {"error_code": 9997}
        elif token is not None and token in state.get("attempt_ids", ()):
            return {"error_code": 9997}
        elif not resume and ((same and token != previous) or (previous and token is None)):
            return {"error_code": 9997}
    friends = request.get("friends")
    if friends is None:
        friends = []
    points = _quests_module().spawner_index.find_spawners_for_quest(index, ("Companion",))
    if same:
        if not isinstance(friends, list) or any(type(sn) is not int for sn in friends):
            return {"error_code": 704}
        # CrackSection rebuilds the list on login, auto-selecting only ready
        # helpers. Keep the original party, drops, timer and spent summons.
        if friends != prior.get("friends", []):
            if not encounters.solo() or not (battle.get("android_resume") or battle.get("rift_reentered")):
                return {"error_code": 9999}
            if encounters.allies(udid, points, friends) is None:
                return {"error_code": 704}
        if index == boss_catalog.THRONE and len(prior["start"]["boss_data"]) == 1:
            # A paid attempt from the old client has no Veil spawner yet.
            # Keep the existing timer, party, payment and exact item rolls.
            _bind_throne(prior["start"]["boss_data"])
            prior["loot"] = encounters.loot_budget(prior["start"]["boss_data"])
        if encounters.solo():
            # A fresh Android session loads the room with a new QuestRecorder.
            # Consume the login marker only after validating this start. A
            # retransmission may reselect helpers but must not reset revives.
            if battle.get("mode") == "rift" and battle.pop("android_resume", False):
                battle["rift_reentered"] = True
                prior.pop("revives_used", None)
                prior.pop("revive_potions", None)
                _bind_attempt(state, token)
            return dict(prior["start"], character_buff=get_character_buffs(udid))
        return prior["start"]
    helpers = encounters.allies(udid, points, friends)
    if helpers is None:
        return {"error_code": 704}
    bosses = _build_boss_spawn_data(quest, index, level)
    if not bosses:
        return {"error_code": 9995}
    # Neither SuccessCrack nor FailCrack carries an index. Persist the exact
    # active encounter and the server's generated loot for that attempt.
    allowed = encounters.loot_budget(bosses)
    result = dict(_ok_base(), crack_index=index, crack_level=level, boss_data=bosses,
                  comrade_data=helpers,
                  character_buff=get_character_buffs(udid))
    encounters.begin(player, "rift", quest, until=rift["end_ts"])
    encounters.record_summons(player, friends)
    state["active"] = dict(index=index, level=level, sn=rift["crack_sn"], loot=allowed, start=result,
                           friends=friends, quest_index=index, quest_level=level)
    if token is not None:
        _bind_attempt(state, token)
    return result


def _active_crack(udid, ref, request):
    active = _ensure_crack_state(udid).get("active")
    if active and (ref is None or _as_int(ref) in (active["sn"], active["index"])):
        if encounters.solo():
            token = active.get("ire_attempt")
            if (_bad_attempt(request) or request.get("ire_attempt") != token
                    or (token and db.get_player(udid).get("battle", {}).get("android_resume"))):
                return None, None
        rift = _available(udid).get(active["index"])
        if rift and rift["crack_sn"] == active["sn"]:
            return active, rift
    return None, None


def handle_fail_crack(udid, crack_ref=None, extra=None):
    active, _ = _active_crack(udid, crack_ref, extra or {})
    if not active:
        return {"error_code": 9997}
    encounters.end(db.get_player(udid))
    return dict(_ok_base(), achieve_update_datas=[])


def _summoner_mail(rift, player):
    # PostSendType.CrackSummonerReward (13) names the friend who cleared
    # the rift. The summoner does not earn a referral for their own clear.
    from WorldUtilities.postfriend_handler import _seed_posts_if_empty, player_by_sn
    if player["character_sn"] == rift["owner_sn"]:
        return
    owner = player_by_sn(rift["owner_sn"])
    row = cracks.get(rift["crack_index"])
    if not owner or row["reward_type"] != "Item" or not row["reward_amount"]:
        return
    _seed_posts_if_empty(owner)
    posts = db.get_player(owner)["posts"]
    now = int(time.time())
    posts.append(dict(post_sn=max((m["post_sn"] for m in posts), default=0) + 1,
                      post_type=13, title=player["character_name"], quest_index=rift["crack_index"],
                      created_at=now, expire_at=now + 7 * 86400, is_attach_received=False,
                      items=[dict(item_index=row["reward_index"], item_count=row["reward_amount"])]))


def handle_success_crack(udid, crack_ref=None, extra=None):
    active, rift = _active_crack(udid, crack_ref, extra or {})
    if not active:
        return {"error_code": 9997}
    quest = timespace_quests.get(active["index"], active["level"])
    if not quest:
        return {"error_code": 401}
    player = db.get_player(udid)
    request = extra or {}
    pickups = request.get("items_drop") or []
    if not encounters.valid_pickups(active["loot"], pickups):
        return {"error_code": 306}
    reward_exp, reward_gold = encounters.level_rewards(player, quest)
    bonuses = _clear_bonuses(request, reward_exp, reward_gold)
    if bonuses is None:
        return {"error_code": 9999}
    # Victory may precede a second boss's pickup animation. Cover only the
    # saved ordinary rolls. Unbroken parts stay out of the success report.
    actors = active["start"]["boss_data"]
    if len(actors) > 1:
        from .otherquests_handler import recover_boss_drops
        pickups = recover_boss_drops(active, pickups, actors)
    # A pre-update attempt can still contain a loose shard. Count it toward
    # the single guaranteed payout and keep every other saved item intact.
    drops = [_itemdata_entry(item["item_index"], item["item_count"]) for item in pickups
             if int(item["item_index"]) != rifts.SHARD]
    pool = {k: v for k, v in active["loot"].items() if int(k) != rifts.SHARD}
    bonus_items = discovery.rewards(bonuses.discovery_bp, pool)
    bonus_items += _boss_bonuses(player, active["index"], request)
    from expansion import festival
    bonus_items += [_itemdata_entry(item,qty) for item,qty in festival.victory(player,festival.run(player))]
    bonus_items += [_itemdata_entry(item) for item in rifts.clear(player, active["index"])]
    depth = cracks.get(active["index"])["difficulty"]
    bonus_items.append(_itemdata_entry(rifts.SHARD, rifts.SHARDS_PER_WIN[depth]))
    slots = encounters.grant(udid, drops + bonus_items)

    encounters.end(db.get_player(udid))
    if encounters.solo() and active["index"] in rifts.PRELUDE_PRICES:
        # One visible summon per card. Consume it and any shadow copies
        # from legacy saves together, only after an accepted clear.
        state = player["cracks"]
        state["open"] = [r for r in state["open"] if r.get("crack_index") != active["index"]]
    else:
        rift.setdefault("completed", []).append(player["character_sn"])
    _summoner_mail(rift, player)
    _guild_fame(player, quest)

    extra_exp = bonuses.exp + subquest_exp(quest, request, reward_exp)
    reward_exp, extra_exp, reward_gold, extra_gold = reward_skills.payout(
        quest, reward_exp, extra_exp, reward_gold, bonuses.gold, encounters.solo(), depth=depth)
    balance = db.adjust_currency(udid, gold=reward_gold + extra_gold)
    experience = _add_character_exp(udid, reward_exp + extra_exp)
    rank = max(2, 5 - sum(bool(v) for v in request.get("quest") or []))
    return dict(_ok_base(), crack_index=active["index"], crack_level=active["level"], clear_rank=rank,
                get_exp=extra_exp, reward_exp=reward_exp, remain_exp=experience, get_gold=extra_gold,
                reward_gold=reward_gold, remain_gold=balance["gold"], get_items_drop=drops,
                get_quest_Items=bonus_items, total_remain_items=slots, achieve_update_datas=[], shop_index=0)


def _add_character_exp(udid: str, exp_gain: int) -> int:
    with db.lock:
        p = db.get_player(udid)
        p["character_exp"] = int(p.get("character_exp", 0)) + max(0, int(exp_gain))
        db._save()
        return int(p["character_exp"])

__all__ = [
    # WorldBoss
    "WorldBossCatalog", "worldboss", "_ensure_worldboss_state",
    "handle_get_worldboss", "handle_worldboss_level_down",
    "handle_create_worldboss", "handle_fail_worldboss", "handle_success_worldboss",
    # Crack
    "CrackCatalog", "cracks", "_ensure_crack_state",
    "handle_crack_share_del", "handle_crack_list", "handle_crack_open",
    "handle_crack_join", "handle_create_crack", "handle_fail_crack", "handle_success_crack",
]
