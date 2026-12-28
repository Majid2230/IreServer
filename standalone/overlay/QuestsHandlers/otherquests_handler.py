from typing import Dict, Any, Optional, List, Tuple
from collections import Counter
import os, csv, time

from player_db import db  # JSON DB with RLock and atomic save
from WorldUtilities.item_handler import build_inventorydata, _build_itemdata, item_type_num_for_index
from WorldUtilities.item_handler_part3 import collection_buff
from . import encounters, reward_skills, discovery, scavenging
from .objectives import quest_rank
from expansion.echo_prices import echo_price
from expansion.progression import dungeon_grade
from .quests_handler import (
    quests,
    _collect_cleared_map,
    _drop_items_for_row,
    _add_character_exp,
)

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, os.pardir, "DB_Data")))
EXP_CSV    = os.path.join(DB_DIR, "SystemData_Expedition.csv")
SKILL_CSV  = os.path.join(DB_DIR, "SystemData_PlayerSkill.csv")
DUNGEON_TXT = os.path.join(
    os.path.abspath(os.path.join(SCRIPT_DIR, os.pardir)),
    "DaungenFiles",
    "SystemData_Dungeon",
    "Assets",
    "TextAssets",
    "SystemData_Dungeon.txt",
)

# Optional guide tip provider
try:
    from guide_Handler import guides
except Exception:
    guides = None

# ===== helpers =====
def _ok() -> Dict[str, Any]:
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

def _now() -> int: return int(time.time())


# =============================================================================
# Expedition catalog
# =============================================================================

EXP_TYPES = {"Temple": 1, "Mine": 2, "Catacomb": 3, "Refinery": 4, "GateOfEco": 5}


class ExpeditionCatalog:
    """
    Row → {
      index,name,type,grade,require_level,upgrade_gold,upgrade_gem,
      play_time,reward_type,buff_seconds,reward_index,reward_amount,
      npc,npc_comment,plunder_gold,plunder_bone
    }
    """
    def __init__(self, path: str = EXP_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_type_grade: Dict[Tuple[int,int], Dict[str,Any]] = {}
        self.types: List[int] = []
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_type_grade = {}
            self.types = []
            self._mtime = 0.0
            return
        m = (os.path.getmtime(self.path), os.path.getmtime(SKILL_CSV) if os.path.isfile(SKILL_CSV) else None)
        if not force and m == self._mtime:
            return

        # ExpeditionConfirm shows PlayerSkill.KeepTime as the blessing
        # duration. Expedition.PlayTime is the facility's recharge timer.
        buffs = {}
        if m[1] is not None:
            with open(SKILL_CSV, encoding="utf-8-sig", newline="") as f:
                buffs = {r["Type"]: _as_int(r["KeepTime"]) for r in csv.DictReader(f) if r["Category"] == "Buff"}
        self.by_type_grade = {}
        seen = set()
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    t = EXP_TYPES.get(row["Type"], _as_int(row["Type"]))
                    g = _as_int(row.get("Grade"), 1)
                    meta = {
                        "index": _as_int(row.get("Index"), 0),
                        "name": (row.get("Name") or "").strip(),
                        "type": t, "grade": g,
                        "require_level": _as_int(row.get("RequireLevel"), 0),
                        "upgrade_gold": _as_int(row.get("UpgradeGold"), 0),
                        "upgrade_gem":  _as_int(row.get("UpgradeGem"), 0),
                        "play_time":    _as_int(row.get("PlayTime"), 0),
                        "reward_type":  (row.get("RewardType") or "").strip(),
                        "buff_seconds": buffs.get(row.get("BuffType"), 0),
                        "reward_index": _as_int(row.get("RewardIndex"), 0),
                        "reward_amount":_as_int(row.get("RewardAmount"), 0),
                        "npc":          (row.get("NPC") or "").strip(),
                        "npc_comment":  (row.get("NPC_Comment") or "").strip(),
                        "plunder_gold": _as_int(row.get("Plunder_Gold"), 0),
                        "plunder_bone": _as_int(row.get("Plunder_Bone"), 0),
                    }
                    self.by_type_grade[(t,g)] = meta
                    if t: seen.add(t)
                except Exception:
                    pass
        self.types = sorted(list(seen))
        self._mtime = m

    def get(self, t: int, g: int) -> Optional[Dict[str, Any]]:
        self._load(); return self.by_type_grade.get((int(t), int(g)))

    def max_grade(self, t: int) -> int:
        self._load()
        mg = 1
        for (tt, gg) in self.by_type_grade.keys():
            if tt == int(t) and gg > mg: mg = gg
        return mg

    def all_types(self) -> List[int]:
        self._load()
        return self.types

exped = ExpeditionCatalog()

# =============================================================================
# Dungeon catalog (SystemData_Dungeon.txt)
# =============================================================================

# Dungeon.SelectArea(1) displays three named cards. Their group IDs in the
# original Codex point at headings, not playable Quest rows. DungeonGuide
# dequeues the first scene and DungeonMgr dequeues the other two in order.
_DUNGEON_GROUPS = {
    215000: "Morgan_DungeonBoss_01",
    215010: "Samurai_DungeonBoss_01",
    215020: "Rector_DungeonBoss_01",
}


def _parse_int_list(text: Optional[str]) -> List[int]:
    if not text:
        return []
    raw = str(text).replace("|", ",").replace(" ", "")
    vals: List[int] = []
    for chunk in raw.split(","):
        if not chunk:
            continue
        try:
            vals.append(int(float(chunk)))
        except Exception:
            continue
    return vals


class DungeonCatalog:
    """Parse SystemData_Dungeon.txt (Unity text asset) for dungeon metadata."""

    def __init__(self, path: str = DUNGEON_TXT):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self._order: List[int] = []
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}
            self._order = []
            self._mtime = 0.0
            return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return

        catalog: Dict[int, Dict[str, Any]] = {}
        order: List[int] = []
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if idx <= 0:
                        continue
                    entry = {
                        "index": idx,
                        "name": (row.get("Name") or "").strip(),
                        "tab": _as_int(row.get("Tab"), 0),
                        "open_gem": _as_int(row.get("OpenGem"), 0),
                        "wait_time": max(0, _as_int(row.get("WaitingTimeForFreePlay"), 0)),
                        "exp": _as_int(row.get("EXP"), 0),
                        "gold": _as_int(row.get("Gold"), 0),
                        "quest_indices": _parse_int_list(row.get("QuestIndex")),
                        "title_image": (row.get("TitleImage") or "").strip(),
                    }
                    if not entry["quest_indices"]:
                        entry["quest_indices"] = [idx]
                    catalog[idx] = entry
                    order.append(idx)
                except Exception:
                    continue
        for group, image in _DUNGEON_GROUPS.items():
            scenes = [group + offset for offset in (1, 2, 3)]
            if all(catalog.get(i, {}).get("quest_indices") == [i] for i in scenes):
                # Charge once per queue, using the same key, price and
                # cooldown as the original standalone first scene.
                catalog[group] = dict(catalog[scenes[0]], index=group, tab=1,
                                      quest_indices=scenes, title_image=image)
        self.by_index = catalog
        self._order = sorted(order)
        self._mtime = m

    def get(self, index: int) -> Optional[Dict[str, Any]]:
        self._load()
        if index in _DUNGEON_GROUPS and not encounters.solo():
            return None
        return self.by_index.get(int(index))

    def all(self) -> List[Dict[str, Any]]:
        self._load()
        entries = [self.by_index[i] for i in self._order]
        if encounters.solo():
            entries.extend(self.by_index[i] for i in _DUNGEON_GROUPS if i in self.by_index)
        return entries


dungeons = DungeonCatalog()

# Dungeon helpers/constants
DUNGEON_KEY = 97400
REVIVE_TRADE_GEM = 1
REVIVE_TRADE_ITEM = 4


# =============================================================================
# Expedition player state (server-only)  — uses p['exped_state'], not p['expedition']
# =============================================================================
def _ensure_exped_state(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        st = p.get("exped_state")
        if not isinstance(st, dict):
            st = {"levels": {}, "buffs": {}, "last_collect": {}}
            p["exped_state"] = st
        # If a legacy dict was left in p['expedition'] by an older build, ignore it:
        # player_db now migrates it automatically, but this keeps us safe.
        for t in exped.all_types():
            st.setdefault("levels", {}).setdefault(str(int(t)), 1)
        if st.setdefault("buffs", {}).pop("infinite", False):
            # Earlier local builds marked synthetic 50-year timers. Only
            # retire those marked timers, leaving earned durations intact.
            for name in ("temple_end_ts", "eco_end_ts"):
                if st["buffs"].get(name, 0) > _now() + 365*86400:
                    st["buffs"].pop(name)
        st["buffs"].setdefault("eco_end_ts", 0)
        st["buffs"].setdefault("temple_end_ts", 0)
        st.setdefault("last_collect", {})
        db._save()
        return st


def _ensure_dungeon_state(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        st = p.get("dungeon_state")
        if not isinstance(st, dict):
            st = {"runs": {}, "session": {}}
            p["dungeon_state"] = st
        st.setdefault("runs", {})
        st.setdefault("session", {})
        db._save()
        return st


def _dungeon_status_and_cleanup(udid: str, meta: Dict[str, Any]) -> Tuple[int, int]:
    """Return (try_count, remain_time) and reset try count if cooldown expired."""
    now = _now()
    wait = max(0, int(meta.get("wait_time", 0)))
    try_count = 1
    remain = 0
    with db.lock:
        p = db.get_player(udid)
        st = _ensure_dungeon_state(udid)
        runs = st.setdefault("runs", {})
        rec = runs.setdefault(str(int(meta["index"])), {"try_count": 1, "last_play_ts": 0})
        last = int(rec.get("last_play_ts", 0) or 0)
        try_count = max(1, int(rec.get("try_count", 1) or 1))
        remain = max(0, (last + wait) - now) if wait > 0 else 0
        if wait > 0 and remain <= 0 and try_count != 1:
            rec["try_count"] = 1
            try_count = 1
            db._save()
    return try_count, remain


def _active_session(udid: str) -> Dict[str, Any]:
    st = _ensure_dungeon_state(udid)
    return dict(st.get("session", {}))


def _dungeon_clock(meta, level):
    """Bound all rooms together. The client runs CheckTime anew in each.

    The two intervening SendAchievements calls have no dungeon or scene
    identifier. Treating ordinary achievement traffic as checkpoints could
    extend the clock or consume a room twice on a retransmission.
    """
    rows = [quests.get_exact(i, level) for i in meta["quest_indices"]]
    limit = sum(row["limit_time"] for row in rows)
    # encounters.begin and reset_revive_clock add the first scene's grace.
    return dict(rows[0], limit_time=limit + (len(rows) - 1) * encounters.combat_grace())


def _start_dungeon_session(udid: str, meta: Dict[str, Any], dungeon_level: int, try_count: int, buy_type: int) -> None:
    with db.lock:
        p = db.get_player(udid)
        st = _ensure_dungeon_state(udid)
        st.setdefault("session", {})
        session = {
            "active_index": int(meta["index"]),
            "dungeon_level": int(dungeon_level or 1),
            "start_ts": _now(),
            "try_count": int(try_count),
            "buy_type": int(buy_type),
            "death_count": 0,
        }
        # Capture revive limit from quest row if available
        quest_indices = meta.get("quest_indices") or [meta["index"]]
        row = quests.get_exact(int(quest_indices[0]), int(dungeon_level or 1))
        revive_limit = 0
        if row and "revive_limit" in row:
            try:
                revive_limit = int(row.get("revive_limit", 0) or 0)
            except Exception:
                revive_limit = 0
        session["revive_limit"] = max(0, revive_limit)
        st["session"] = session
        st.pop("resume_offer", None)
        runs = st.setdefault("runs", {})
        rec = runs.setdefault(str(int(meta["index"])), {"try_count": 1, "last_play_ts": 0})
        rec.setdefault("try_count", int(try_count))
        db._save()


def _finish_dungeon_session(udid: str, meta: Dict[str, Any], success: bool) -> Tuple[int, int]:
    """
    Mark the current dungeon session as finished.
    Returns (used_try_count, remain_time).
    """
    now = _now()
    wait = max(0, int(meta.get("wait_time", 0)))
    with db.lock:
        p = db.get_player(udid)
        st = _ensure_dungeon_state(udid)
        session = st.get("session") or {}
        used_try = int(session.get("try_count", 1) or 1)
        runs = st.setdefault("runs", {})
        rec = runs.setdefault(str(int(meta["index"])), {"try_count": 1, "last_play_ts": 0})
        if success and meta["index"] in _DUNGEON_GROUPS:
            rec["cleared"] = True
        rec["last_play_ts"] = now
        if wait <= 0:
            rec["try_count"] = 1
            remain = 0
        else:
            rec["try_count"] = max(1, used_try + 1)
            remain = max(0, (rec.get("last_play_ts", now) + wait) - now)
        encounters.end(p)
        st["session"] = {}
        st.pop("resume_offer", None)
        db._save()
    return used_try, remain


def _dungeon_enemies(row):
    """Resolve each guide portrait to the dungeon's six-level monster band."""
    from .quests_handler import monsters
    level = row["level"]
    variants = {}
    for token in row["monsters"]:
        # The first area's guide reuses campaign portraits. Their dungeon
        # models use the 13000 and 13050 series with the same resources.
        base = {10000: 13000, 10600: 13050}.get(int(token), int(token))
        monster = monsters.get(base if level > 20 else base + level - 1)
        portrait = monsters.get(int(token))
        if not monster or not portrait or monster["resource"] != portrait["resource"]:
            return {}
        expected = (126 + 10*(level-21) if level > 20 else 6*level) + int(not monster["resource"].startswith("Normal/"))
        if monster["level"] != expected:
            return {}
        name = monster["name"]
        if name in ("LostKnightSword", "LostKnightHalberd"):
            name = "LostKnight"
        variants.setdefault(name, []).append(monster["index"])
    return variants


def _build_dungeon_info(meta: Dict[str, Any], dungeon_level: int) -> List[Dict[str, Any]]:
    from .quests_bosscrack_handler import _itemdata_entry, _limit_boss_pickups, _monster_part_itemdatas
    from .quests_handler import _items_index, spawner_index
    info = []
    for room_number, quest_idx in enumerate(meta["quest_indices"], start=1):
        row = quests.get_exact(quest_idx, dungeon_level)
        if not row or row["quest_type"] != "Dungeon":
            return []
        # Preview tables include the new tiers, shards and rare clear Amber.
        # Keep the original family/material draw and the original break items.
        base = quests.get_exact(quest_idx, 20) if dungeon_level > 20 else row
        variants = _dungeon_enemies(row)
        monsters, boxes, bosses = [], [], []
        seen = {}
        points = spawner_index.find_spawners_for_quest(quest_idx, None)
        for point in points:
            kind = point["type"]
            # Only a BossSpawner owns the equipment roll. Some ordinary
            # MonsterSpawner points have a [Boss] prefix.
            if kind == "Item":
                if encounters.solo():
                    drops = [_itemdata_entry(scavenging.dungeon_ore(row["drop_items"]))]
                else:
                    drops = _drop_items_for_row(row)[:1]
                if not drops:
                    return []
                boxes.append(dict(uid=point["guid"], spawner_type=0, drop_items=drops))
                continue
            name = point["name"].removeprefix("[Boss] ").split(" (")[0]
            if name == "EsternAdvocate":  # Spelling in the 215013 scene.
                name = "EasternAdvocate"
            choices = variants.get(name)
            if not choices or kind not in ("Boss", "Monster"):
                return []
            # LostKnight spawners omit the variant. Alternate the two
            # listed loadouts in stable scene order.
            ordinal = seen.get(name, 0)
            seen[name] = ordinal + 1
            enemy = choices[ordinal % len(choices)]
            if kind == "Boss":
                drops = _drop_items_for_row(base)
                if not drops:
                    return []
                parts = _monster_part_itemdatas(enemy, base["drop_items"], breakable=True)
                bosses.append(dict(uid=point["guid"], spawner_type=2, index=enemy, drop_items=drops,
                                   parts1_item=parts[0], parts2_item=parts[1], parts3_item=parts[2]))
            else:
                monsters.append(dict(uid=point["guid"], spawner_type=1, index=enemy, drop_items=[]))
        _limit_boss_pickups(bosses)
        if encounters.solo():
            if dungeon_level > 20:
                scavenging.high_dungeon_gear(row, bosses, base, _items_index, _itemdata_entry)
            else:
                scavenging.rank_dungeon_equipment(row, bosses, _items_index, _itemdata_entry)
            scavenging.dungeon_materials(monsters, points, row, _itemdata_entry)
            scavenging.personal_drops(monsters, points, row, _items_index, _itemdata_entry)
        info.append(dict(dungeon_sn=meta["index"] * 100 + room_number, dungeon_index=quest_idx,
                         monster_data=monsters, item_data=boxes, object_data=[], boss_data=bosses))
    return info


def get_character_buffs(udid: str) -> List[Dict[str, Any]]:
    """Return live expedition timers and the permanent earned Collection Book tier."""
    st = _ensure_exped_state(udid)
    now = _now()
    buffs = []
    eco_end = int(st.get("buffs", {}).get("eco_end_ts", 0))
    if eco_end > now:
        buffs.append({"type": 101, "remain_sec": max(0, eco_end - now)})
    temple_end = int(st.get("buffs", {}).get("temple_end_ts", 0))
    if temple_end > now:
        buffs.append({"type": int(st["buffs"].get("temple_type", 225)), "remain_sec": max(0, temple_end - now)})
    earned = collection_buff(db.get_player(udid))
    if earned:
        buffs.append(earned)
    return buffs

# =============================================================================
# Rewards helpers
# =============================================================================
def _grant_expedition_reward(udid: str, row: Optional[Dict[str, Any]]):
    if not row: return db.get_currency(udid), []
    rtype = (row.get("reward_type") or "").lower()
    amt   = int(row.get("reward_amount") or 0)
    ridx  = int(row.get("reward_index") or 0)
    items: List[Dict[str, Any]] = []

    if rtype == "gem" and amt > 0:     return db.adjust_currency(udid, gem=amt), items
    if rtype == "gold" and amt > 0:    return db.adjust_currency(udid, gold=amt), items
    if rtype == "mileage" and amt > 0: return db.adjust_currency(udid, mileage=amt), items
    if rtype == "bone" and amt > 0:    return db.adjust_currency(udid, bone=amt), items

    if rtype in ("item","package","box") and ridx > 0 and amt != 0:
        items.append(db.add_item(udid, ridx, max(1, amt), equipped=False))
        return db.get_currency(udid), items

    if rtype == "buff":
        st = _ensure_exped_state(udid)
        if row["type"] == 1:
            st["buffs"].update(temple_type=224 + row["grade"], temple_end_ts=_now() + row["buff_seconds"])
        elif row["type"] == 5:
            st["buffs"]["eco_end_ts"] = max(_now(), st["buffs"]["eco_end_ts"]) + 7200
            st["eco_purchases"] = 0
        return db.get_currency(udid), items
    raise ValueError("Unsupported expedition reward")

def _can_pay(udid: str, kind: str, amount: int) -> bool:
    if amount <= 0: return True
    c = db.get_currency(udid); return int(c.get(kind, 0)) >= int(amount)

# =============================================================================
# Dungeon handlers
# =============================================================================

def handle_dungeon_get_list(udid: str) -> Dict[str, Any]:
    state = _ensure_dungeon_state(udid)
    state.pop("resume_offer", None)
    free = set()
    if encounters.solo():
        player = db.get_player(udid)
        session = state["session"]
        grade = dungeon_grade(player["character_level"])  # Util.GetDungeonGrade
        if (session.get("start") and session.get("dungeon_level") == grade
                and session.get("buy_type") in (REVIVE_TRADE_GEM, REVIVE_TRADE_ITEM)):
            # DungeonGuide checks affordability before sending CreateDungeon.
            # After spending the last key or gems, offer this paid scene via
            # its gem button at zero cost. Keep the real attempt price intact.
            index = session["active_index"]
            free.add(index)
            offer = state["resume_offer"] = dict(index=index, deaths=session["death_count"])
            # An update can replace the player's old standalone card with
            # its three-room queue. Show both clients their paid entry.
            group = index - index % 10
            if group in _DUNGEON_GROUPS and index != group and dungeons.get(group):
                offer["group"] = group
                free.add(group)
    entries: List[Dict[str, Any]] = []
    for meta in dungeons.all():
        try_count, remain = _dungeon_status_and_cleanup(udid, meta)
        if meta["index"] in free:
            try_count, remain = 0, 0
        entries.append({
            "dungeon_index": int(meta["index"]),
            "dungeon_remain_time": int(remain),
            "dungeon_try_count": int(try_count),
        })
    out = _ok()
    out["dungeon_list"] = entries
    return out


def _dungeon_loot(info):
    # DungeonMgr carries QuestRecorder.DropItems through DUNGEONBACKUP.
    # Only the final SuccessDungeon reports the combined pickup counts.
    return encounters.loot_budget(*(room[key] for room in info
                                    for key in ("boss_data", "monster_data", "item_data")))


# Endgame patrol stacks have a guaranteed per-clear budget. Unity can change
# rooms before an out-of-range drop reaches the character. Account for every
# enemy source of these IDs together because the client merges matching IDs.
_PATROL_STACKS = frozenset((97012,97017,97022,97027,97112,97117,97122,97127,
                             97200,97201,97202))


def _recover_boss_roll(session, pickups):
    """Settle missing paid drops once, before optional Discovery and Refined Amber."""
    rooms = (session.get("start") or {}).get("dungeonData") or ()
    actors = [boss for room in rooms for boss in room.get("boss_data") or ()]
    if (session.get("active_index") in _DUNGEON_GROUPS and
            session.get("dungeon_level") in scavenging.EQUIPMENT and len(rooms)==3):
        # Use the actual paid roll, never templates or maximum possible drops.
        # Keep chests, personal gear, fragments and optional breaks separate.
        stacks = [drop for room in rooms for actor in room.get("monster_data") or ()
                  for drop in actor.get("drop_items") or () if drop["item_index"] in _PATROL_STACKS]
        actors.append({"drop_items":stacks})
    return recover_boss_drops(session, pickups, actors)


def recover_boss_drops(session, pickups, actors):
    """Reconcile saved death drops against the merged client receipt once."""
    missing = Counter()
    for boss in actors:
        for drop in boss.get("drop_items") or ():
            if drop["item_index"] > 0:
                missing[drop["item_index"]] += drop["item_count"]
    for item in pickups:
        missing[int(item["item_index"])] -= item["item_count"]
    recovered = [dict(item_index=idx, item_count=n) for idx, n in missing.items() if n > 0]
    if recovered and encounters.valid_pickups(session.get("loot", {}), pickups + recovered):
        return pickups + recovered
    return pickups


def _resume_dungeon(udid, session):
    # WebController overwrites buffs, key stack and gems even on a
    # reconnect. Reuse the paid scene and refresh the live balances.
    start = session["start"]
    # The scene was paid for and can already have pickups in QuestRecorder.
    # Its serialized spawns and matching pickup limits must change together.
    # New fights use _build_dungeon_info. Leave this receipt untouched.
    key = start["item_data"]
    if key["item_index"] == DUNGEON_KEY:
        count = next((slot["item_count"] for slot in db.get_player(udid)["inventory"]
                      if slot["inven_sn"] == key["inven_sn"] and slot["item_index"] == DUNGEON_KEY), 0)
        key = dict(key, item_count=count)
    cur = db.get_currency(udid)
    return dict(start, character_buff=get_character_buffs(udid), item_data=key,
                remain_gem=cur["gem"], remain_gold=cur["gold"], remain_bone=cur["bone"])


def _upgrade_dungeon(udid, state, meta, level, buy_type):
    """Convert a live pre-update payment once, without rerolling its loot."""
    session, offer = state["session"], state["resume_offer"]
    old = offer["index"]
    if (buy_type != REVIVE_TRADE_GEM or not session.get("start") or
            old != session.get("active_index") or old not in meta["quest_indices"] or
            level != session["dungeon_level"]):
        return {"error_code": 9997}
    saved = session["start"].get("dungeonData") or []
    if len(saved) != 1 or saved[0].get("dungeon_index") != old:
        return {"error_code": 9997}
    info = _build_dungeon_info(meta, level)
    if not info or any(not (r["monster_data"] or r["boss_data"]) for r in info):
        return {"error_code": 9995}
    info[meta["quest_indices"].index(old)] = saved[0]
    group = meta["index"]
    # Keep the remaining old timer and add only the two new rooms. The
    # active_index switch prevents a repeated Create from adding more time.
    battle = db.get_player(udid)["battle"]
    battle["quest_index"] = meta["quest_indices"][0]
    battle["expires"] += _dungeon_clock(meta, level)["limit_time"] - quests.get_exact(old, level)["limit_time"]
    tries, _ = _dungeon_status_and_cleanup(udid, meta)
    session.update(active_index=group, revive_offset=offer["deaths"], loot=_dungeon_loot(info),
                   try_count=tries, start=dict(session["start"], dungeonData=info))
    state["resume_offer"] = dict(index=group, deaths=offer["deaths"])
    db._save()
    return _resume_dungeon(udid, session)


def handle_dungeon_create(udid: str, dungeon_index: int, dungeon_level: int = 1, buy_type: int = REVIVE_TRADE_GEM) -> Dict[str, Any]:
    meta = dungeons.get(int(dungeon_index))
    if not meta or any(not quests.get_exact(i, dungeon_level) for i in meta["quest_indices"]):
        return {"error_code": 401}
    state = _ensure_dungeon_state(udid)
    session = state["session"]
    offer = state.get("resume_offer", {})
    if encounters.solo() and offer.get("group") == dungeon_index:
        return _upgrade_dungeon(udid, state, meta, dungeon_level, buy_type)
    resume = encounters.solo() and offer.get("index") == dungeon_index
    same = (session.get("active_index"), session.get("dungeon_level")) == (dungeon_index, dungeon_level)
    if resume and (not same or not session.get("start")):
        # The attempt expired or was superseded while the zero-price
        # confirmation was open. A fresh list must precede a paid start.
        return {"error_code": 9997}
    if same:
        if session.get("start") and (session.get("buy_type") == buy_type or
                                     (resume and buy_type == REVIVE_TRADE_GEM)):
            if resume:
                # DungeonGuide.OnCreateDungeon discards the recorder backup.
                # Price revives from the new scene's DeathCount, but retain
                # this paid entry's total limit. Retries use the same offset.
                session["revive_offset"] = offer["deaths"]
            return _resume_dungeon(udid, session)
        if session.get("start"):
            return {"error_code": 9999}
    player = db.get_player(udid)
    quest = quests.get_exact(meta["quest_indices"][0], dungeon_level)
    if encounters.solo():
        # DungeonGuide enables both buttons using Util.IsClearedQuest.
        cleared = _collect_cleared_map(player["quests"])
        if not any(cleared.get(f"{quest['prev_index']}:{level}") for level in range(quest["prev_level"], 7)):
            return {"error_code": 403}
        # Legacy room IDs remain available for old receipts. The new grades
        # always cost a full three-room clear, including when using Echo.
        if dungeon_level > 20 and dungeon_index not in _DUNGEON_GROUPS:
            return {"error_code": 401}
        if dungeon_index in _DUNGEON_GROUPS and dungeon_level != dungeon_grade(player["character_level"]):
            return {"error_code": 401}
        if buy_type not in (REVIVE_TRADE_GEM, REVIVE_TRADE_ITEM):
            return {"error_code": 9999}
    info = _build_dungeon_info(meta, dungeon_level)
    if not info or any(not (r["monster_data"] or r["boss_data"]) for r in info):
        return {"error_code": 9995}
    try_count, _ = _dungeon_status_and_cleanup(udid, meta)
    item_data = _build_itemdata(0, 0, 0, 0)
    cur = db.get_currency(udid)
    if buy_type == REVIVE_TRADE_GEM:
        cost = meta["open_gem"] * try_count
        if cur["gem"] < cost:
            return {"error_code": 302}
        cur = db.adjust_currency(udid, gem=-cost)
    elif buy_type == REVIVE_TRADE_ITEM:
        key = next((i for i in db.get_player(udid)["inventory"] if i["item_index"] == DUNGEON_KEY
                    and i["item_count"] > 0 and not i.get("is_lock")), None)
        if not key:
            return {"error_code": 1016}
        removed = db.consume_inventory_slot(udid, key["inven_sn"], 1)
        item_data = _build_itemdata(key["inven_sn"], DUNGEON_KEY,
                                    item_type_num_for_index(DUNGEON_KEY), removed["remaining"])
    elif buy_type != 0:
        return {"error_code": 9999}

    encounters.begin(player, "dungeon", _dungeon_clock(meta, dungeon_level))
    _start_dungeon_session(udid, meta, dungeon_level, try_count, buy_type)

    out = _ok()
    out.update({
        "dungeonData": info,
        "item_data": item_data,
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": int(cur.get("bone", 0)),
        "character_buff": get_character_buffs(udid),
    })
    session = _ensure_dungeon_state(udid)["session"]
    session.update(start=out, loot=_dungeon_loot(info))
    if dungeon_level > 20 and dungeon_index in _DUNGEON_GROUPS:
        # Keep this out of the submitted pickup budget and Discovery pool.
        session["refined_amber"] = scavenging.refined_amber(dungeon_level)
    db._save()
    return out


def handle_dungeon_success(udid: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    session = _active_session(udid)
    if session.get("active_index") in _DUNGEON_GROUPS and (
            payload.get("dungeon_index") != session["active_index"] or
            payload.get("dungeon_level") != session["dungeon_level"]):
        return {"error_code": 9997}
    dungeon_index = int(payload.get("dungeon_index") or session.get("active_index", 0))
    dungeon_level = int(payload.get("dungeon_level") or session.get("dungeon_level", 1))
    if (dungeon_index, dungeon_level) != (session.get("active_index"), session.get("dungeon_level")):
        return {"error_code": 9997}
    meta = dungeons.get(dungeon_index)
    # WebController.SuccessDungeon submits the card ID and the last room's
    # grade. The heading has no rewards. DungeonGuide previews the first
    # scene's identical XP, gold and guild fame once for the whole queue.
    row = meta and quests.get_exact(meta["quest_indices"][0], dungeon_level)
    if not row or not meta:
        return {"error_code": 401}
    pickups = payload.get("items_drop") or []
    if not encounters.valid_pickups(session.get("loot", {}), pickups):
        return {"error_code": 306}
    player = db.get_player(udid)
    reward_exp, reward_gold = encounters.level_rewards(player, row)
    reward_bone = 0
    if encounters.solo():
        # SuccessDungeon reports no corrupt kills and has a single inventory
        # delta list for all rooms, including any Discovery bonus.
        bonuses = reward_skills.bonuses(payload, reward_exp, reward_gold)
        if bonuses is None:
            return {"error_code": 9999}
        extra_exp, extra_gold, extra_bone = bonuses.exp, bonuses.gold, 0
        pickups = _recover_boss_roll(session, pickups)
        pickups = pickups + discovery.rewards(bonuses.discovery_bp, session.get("loot"))
        if session.get("refined_amber") and dungeon_index in _DUNGEON_GROUPS:
            pickups.append(dict(inven_sn=0, item_type=300, item_index=97203, item_count=1))
        from .quests_bosscrack_handler import _guild_fame
        _guild_fame(player, row)
    else:
        extra_exp = _as_int(payload.get("add_reward_exp"), 0)
        extra_gold = _as_int(payload.get("add_reward_gold"), 0)
        extra_bone = _as_int(payload.get("add_reward_bone"), 0)
        if min(extra_exp, extra_gold, extra_bone) < 0:
            return {"error_code": 9999}
    reward_exp, extra_exp, reward_gold, extra_gold = reward_skills.payout(
        row, reward_exp, extra_exp, reward_gold, extra_gold, encounters.solo())
    _finish_dungeon_session(udid, meta, success=True)
    drops = encounters.grant(udid, pickups)

    cur = db.adjust_currency(udid, gold=int(reward_gold + extra_gold), bone=int(extra_bone))
    remain_gold = int(cur.get("gold", 0))
    remain_bone = int(cur.get("bone", 0))
    remain_exp = _add_character_exp(udid, int(reward_exp + extra_exp))

    clear_rank = quest_rank(row, payload, session.get("death_count", 0))

    achievements: List[Dict[str, Any]] = []
    for rec in payload.get("achieve_update_datas") or []:
        try:
            idx = _as_int(rec.get("index"), 0)
            grd = _as_int(rec.get("grade"), 0)
            cnt = _as_int(rec.get("count"), 0)
            achievements.append({
                "index": idx,
                "grade": grd,
                "current_complete_count": cnt,
                "state": 0,
                "completed": bool(cnt > 0),
            })
        except Exception:
            continue

    out = _ok()
    out.update({
        "clear_rank": int(clear_rank),
        "get_exp": int(extra_exp),
        "reward_exp": int(reward_exp),
        "remain_exp": int(remain_exp),
        "get_gold": int(extra_gold),
        "reward_gold": int(reward_gold),
        "remain_gold": int(remain_gold),
        "get_bone": int(extra_bone),
        "reward_bone": int(reward_bone),
        "remain_bone": int(remain_bone),
        "get_items_drop": drops,
        "achieve_update_datas": achievements,
        "shop_index": 0,
    })
    return out


def handle_dungeon_fail(udid: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    dungeon_index = _active_session(udid).get("active_index")
    if not dungeon_index:
        return {"error_code": 9997}
    meta = dungeons.get(dungeon_index)
    if meta:
        _finish_dungeon_session(udid, meta, success=False)

    achievements: List[Dict[str, Any]] = []
    for rec in payload.get("achieve_update_datas") or []:
        try:
            idx = _as_int(rec.get("index"), 0)
            grd = _as_int(rec.get("grade"), 0)
            cnt = _as_int(rec.get("count"), 0)
            achievements.append({
                "index": idx,
                "grade": grd,
                "current_complete_count": cnt,
                "state": 0,
                "completed": bool(cnt > 0),
            })
        except Exception:
            continue

    out = _ok()
    out["achieve_update_datas"] = achievements
    return out


def handle_dungeon_use_consumable(udid: str, use_type: int = 0, trade_type: int = REVIVE_TRADE_GEM) -> Dict[str, Any]:
    state = _ensure_dungeon_state(udid)
    session = state.get("session")
    if not session or not session.get("active_index"):
        return {"error_code": 9997}
    if trade_type != REVIVE_TRADE_GEM or use_type != 305:
        return {"error_code": 9999}
    death = session["death_count"] + 1
    if death > session["revive_limit"]:
        return {"error_code": 502}
    from WorldUtilities.item_handler import _buy_price_one
    scene_death = death - session.get("revive_offset", 0)
    cost = _buy_price_one(95001) * scene_death * 3  # DungeonRevivePopup.SetData
    if cost <= 0:
        return {"error_code": 9995}
    if db.get_currency(udid)["gem"] < cost:
        return {"error_code": 302}
    cur = db.adjust_currency(udid, gem=-cost)
    session["death_count"] = death
    if encounters.solo():
        # GameMgr.RevivePlayer resets elapsed_time and restarts CheckTime
        # for Dungeon (QuestType 9). A paid revive near timeout gets its
        # full countdown, without stacking unused time from earlier lives.
        row = _dungeon_clock(dungeons.get(session["active_index"]), session["dungeon_level"])
        encounters.reset_revive_clock(db.get_player(udid), row)
    return dict(_ok(), remain_count=session["revive_limit"]-death, return_type=use_type,
                remain_gem=cur["gem"], remain_gold=cur["gold"], remain_bone=cur["bone"])


# =============================================================================
# Expedition handlers (server-only state in p['exped_state'])
# =============================================================================
def _eco_now():
    # Both Echo timers use the persisted Android clock, independently of wall time.
    from expansion import shop_clock
    return shop_clock.now()


def expedition_task(udid, row):
    from .plunder import defender_status
    status, name = defender_status(udid, row)
    st = _ensure_exped_state(udid)
    now = _eco_now() if row["type"] == 5 else _now()
    last = st["last_collect"].get(str(row["type"]), 0)
    return {
        "expedition_index": row["index"], "expedition_level": row["grade"],
        "total_sec": row["play_time"], "remain_sec": max(0, last + row["play_time"] - now),
        "shield_remain_sec": max(0, st.get("shields", {}).get(str(row["index"]), 0) - now),
        "expedition_status": status, "plunder_name": name,
    }


def _current_expedition(udid, index):
    levels = _ensure_exped_state(udid)["levels"]
    for t in exped.all_types():
        row = exped.get(t, levels[str(t)])
        if row and index in (row["index"], t):
            return row
    return None


def _expedition_reply(udid, row, before, items):
    cur = db.get_currency(udid)
    buffs = get_character_buffs(udid)
    buff = next((b for b in buffs if (row["type"] == 1 and 225 <= b["type"] <= 235)
                 or (row["type"] == 5 and b["type"] == 101)), {"type": 0, "remain_sec": 0})
    return dict(_ok(), task=expedition_task(udid, row), remain_gem=cur["gem"],
                get_gold=max(0, cur["gold"] - before["gold"]), remain_gold=cur["gold"],
                get_bone=max(0, cur["bone"] - before["bone"]), remain_bone=cur["bone"],
                get_buff=buff, get_item=build_inventorydata(items[0] if items else {}))


def _expedition_open(udid, row):
    if not encounters.solo():
        return True
    # ExpeditionTaskViewer closes a tile without a world task. Use the
    # same campaign gates and legacy progress exceptions as the map.
    from .world_handler import _campaign_checkpoint, _expedition_tiles
    checkpoint = _campaign_checkpoint(db.get_player(udid))
    return any(task["expedition_index"] == row["index"] for task in _expedition_tiles(udid, checkpoint))


def handle_expedition_end(udid, exp_type):
    row = _current_expedition(udid, exp_type)
    if not row:
        return {"error_code": 9995}
    if not _expedition_open(udid, row):
        return {"error_code": 403}
    task = expedition_task(udid, row)
    if task["expedition_status"]:
        return {"error_code": 1013}
    if task["remain_sec"]:
        return {"error_code": 1007}
    if row["type"] == 1 and row["buff_seconds"] <= 0:
        return {"error_code": 9995}
    if row["reward_type"] == "Item":
        # The refinery packet has one slot. Reject a split before consuming
        # the cycle, and report only the delta to InventoryMgr.AddItem.
        from WorldUtilities.item_handler import _inventory_output_error
        error = _inventory_output_error(db.get_player(udid), {row["reward_index"]: row["reward_amount"]})
        if error:
            return {"error_code": error}
    before = db.get_currency(udid)
    _, items = _grant_expedition_reward(udid, row)
    if items:
        items[0]["get_item_count"] = row["reward_amount"]
    _ensure_exped_state(udid)["last_collect"][str(row["type"])] = _eco_now() if row["type"] == 5 else _now()
    db._save()
    return _expedition_reply(udid, row, before, items)


def handle_expedition_upgrade(udid, exp_type, pay_type=0):
    row = _current_expedition(udid, exp_type)
    if not row or pay_type not in (0, 1):
        return {"error_code": 9999}
    if not _expedition_open(udid, row):
        return {"error_code": 403}
    if expedition_task(udid, row)["expedition_status"]:
        return {"error_code": 1013}
    next_row = exped.get(row["type"], row["grade"] + 1)
    if not next_row:
        return {"error_code": 1011}
    if encounters.solo() and db.get_player(udid)["character_level"] < next_row["require_level"]:
        return {"error_code": 310}
    currency = "gem" if pay_type == 1 else "gold"
    cost = row["upgrade_" + currency]
    before = db.get_currency(udid)
    if before[currency] < cost:
        return {"error_code": 302 if pay_type == 1 else 303}
    db.adjust_currency(udid, **{currency: -cost})
    st = _ensure_exped_state(udid)
    st["levels"][str(row["type"])] = next_row["grade"]
    db._save()
    return _expedition_reply(udid, next_row, before, [])


def handle_expedition_complete_all(udid):
    # 82215/16 are enum entries only in Android 251. Keep the local bulk
    # operation consistent with the exact tiles shown on the world map.
    from .world_handler import _campaign_checkpoint, _expedition_tiles
    checkpoint = _campaign_checkpoint(db.get_player(udid)) if encounters.solo() else 20063
    for task in _expedition_tiles(udid, checkpoint):
        if task["expedition_status"] or task["remain_sec"]:
            continue
        result = handle_expedition_end(udid, task["expedition_index"])
        if result["error_code"]:
            return result  # Reject the entire packet, including earlier grants.
    return _ok()


def autoplay_offer(player, now):
    """Read the native facility without changing the daily replay allowance."""
    st = player.get("exped_state", {})
    last = st.get("last_collect", {}).get("5", 0)
    wait = max(0, last + exped.get(5, 1)["play_time"] - now) if last else 0
    return wait, st.get("eco_purchases", 0) if wait else 0


def eco_purchases(udid):
    return autoplay_offer(db.get_player(udid), _eco_now())[1]


def handle_ecobuff_buy(udid):
    # GateOfEcoTaskViewer.GetReward selects 82205 when ready. Otherwise
    # BUYECOBUFF states a two-hour extension and a price reset at cooldown.
    row = _current_expedition(udid, 5)
    if not row or not _expedition_open(udid, row):
        return {"error_code": 403}
    task = expedition_task(udid, row)
    if task["expedition_status"]:
        return {"error_code": 1013}
    if not task["remain_sec"]:
        return {"error_code": 851}
    # Price and eligibility come from the same instant, even at the boundary.
    st = _ensure_exped_state(udid)
    bought = st.get("eco_purchases", 0)
    price = echo_price(bought)
    if db.get_currency(udid)["gem"] < price:
        return {"error_code": 302}
    cur = db.adjust_currency(udid, gem=-price)
    st["eco_purchases"] = bought + 1
    now = _now()
    end = st["buffs"]["eco_end_ts"] = max(now, st["buffs"]["eco_end_ts"]) + 7200
    return dict(_ok(), character_buff={"type": 101, "remain_sec": end-now},
                remain_gem=cur["gem"], eco_expedition=bought+1)


def handle_templebuff_ad(udid):
    # TempleTaskViewer.CheckTempleAd offers a refill only during the task
    # cooldown when the previous blessing is no longer active.
    row = _current_expedition(udid, 1)
    if (not row or not expedition_task(udid, row)["remain_sec"] or
            _ensure_exped_state(udid)["buffs"]["temple_end_ts"] > _now()):
        return {"error_code": 851}
    if row["buff_seconds"] <= 0:
        return {"error_code": 9995}
    # The client makes the ad decision before sending this empty callback.
    # Only refresh the blessing. Leave the next free collection unchanged.
    _grant_expedition_reward(udid, row)
    return dict(_ok(), character_buff={"type": 224 + row["grade"], "remain_sec": row["buff_seconds"]},
                task=expedition_task(udid, row))
