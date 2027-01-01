# player_db.py
# Minimal persistent player DB (JSON on disk) for IRE server.

from __future__ import annotations

import os, json, time, threading, csv, zipfile, io, tempfile
from contextlib import contextmanager
from copy import deepcopy
from bisect import bisect_right
from expansion import progression, shop_clock
from functools import lru_cache
from typing import Dict, Any, Iterable, Optional

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH    = os.path.abspath(os.environ.get("IRE_DB_PATH", os.path.join(SCRIPT_DIR, ".runtime", "players.json")))


def _item_table_candidates():
    base = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
    return (
        os.path.join(base, "SystemData_Item.csv"),
        os.path.join(SCRIPT_DIR, "inventorydata", "SystemData_Item.csv"),
    )


_ITEM_STACK_CACHE: Dict[int, int] = {}
_ITEM_CATEGORY_CACHE: Dict[int, str] = {}
_ITEM_STACK_MTIME: float = 0.0
_ITEM_STACK_SOURCE: str = ""


def _inventory_slot_table_candidates():
    base = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
    # The loose inventorydata text file is a player XP table. The ZIP's
    # inventory slot table matches all 100 tiers in Android build 251.
    return (
        os.path.join(SCRIPT_DIR, "SystemData_Inventory.zip"),
        os.path.join(base, "SystemData_Inventory.zip"),
        os.path.join(base, "SystemData_InventorySlot.csv"),
    )


_INVENTORY_SLOT_CACHE: list[Dict[str, int]] = []
_INVENTORY_SLOT_MTIME: float = 0.0
_INVENTORY_SLOT_SOURCE: str = ""


def _ensure_stack_cache():
    global _ITEM_STACK_CACHE, _ITEM_STACK_MTIME, _ITEM_STACK_SOURCE, _ITEM_CATEGORY_CACHE
    path = None
    for cand in _item_table_candidates():
        if os.path.isfile(cand):
            path = cand
            break
    if not path:
        _ITEM_STACK_CACHE = {}
        _ITEM_CATEGORY_CACHE = {}
        _ITEM_STACK_MTIME = 0.0
        _ITEM_STACK_SOURCE = ""
        return
    try:
        mtime = os.path.getmtime(path)
    except Exception:
        _ITEM_STACK_CACHE = {}
        _ITEM_CATEGORY_CACHE = {}
        _ITEM_STACK_MTIME = 0.0
        _ITEM_STACK_SOURCE = ""
        return
    if _ITEM_STACK_CACHE and path == _ITEM_STACK_SOURCE and mtime <= _ITEM_STACK_MTIME:
        return
    cache: Dict[int, int] = {}
    categories: Dict[int, str] = {}
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = int(float(row.get("Index", "0") or 0))
                except Exception:
                    continue
                try:
                    max_count = int(float(row.get("MaxCount", "1") or 1))
                except Exception:
                    max_count = 1
                cache[idx] = max(1, max_count)
                categories[idx] = (row.get("Category") or "").strip()
    except Exception:
        cache = {}
        categories = {}
        mtime = 0.0
    _ITEM_STACK_CACHE = cache
    _ITEM_CATEGORY_CACHE = categories
    _ITEM_STACK_MTIME = mtime
    _ITEM_STACK_SOURCE = path


def _item_stack_limit(item_index: int) -> int:
    _ensure_stack_cache()
    try:
        idx = int(item_index)
    except Exception:
        return 1
    return int(_ITEM_STACK_CACHE.get(idx, 1))


def _item_category(item_index: int) -> str:
    _ensure_stack_cache()
    try:
        idx = int(item_index)
    except Exception:
        return ""
    return _ITEM_CATEGORY_CACHE.get(idx, "")


def _item_is_unique_equipment(item_index: int) -> bool:
    category = (_item_category(item_index) or "").strip().lower()
    return category in {"weapon", "armor", "accessory"}


def _parse_inventory_slot_csv(text: str) -> list[Dict[str, int]]:
    fields = ("Num", "SlotCount", "GoldPrice", "GemPrice")
    rows = csv.DictReader(io.StringIO(text))
    if not rows.fieldnames or not set(fields).issubset(rows.fieldnames):
        return []
    out = []
    try:
        for row in rows:
            tier, capacity, gold, gem = (int(row[k]) for k in fields)
            if (tier != len(out) + 1 or min(gold, gem) < 0
                    or capacity <= (out[-1]["slot_count"] if out else 0)):
                return []
            out.append(dict(num=tier, slot_count=capacity, gold_price=gold, gem_price=gem))
    except (TypeError, ValueError, csv.Error):
        return []
    return out


def _ensure_inventory_slot_cache():
    global _INVENTORY_SLOT_CACHE, _INVENTORY_SLOT_MTIME, _INVENTORY_SLOT_SOURCE
    for cand in _inventory_slot_table_candidates():
        if not os.path.exists(cand):
            continue
        try:
            mtime = os.path.getmtime(cand)
        except Exception:
            continue
        if (_INVENTORY_SLOT_CACHE and cand == _INVENTORY_SLOT_SOURCE
                and mtime <= _INVENTORY_SLOT_MTIME):
            return
        entries: list[Dict[str, int]] = []
        if cand.lower().endswith(('.zip', '.unity3d', '.unity')):
            try:
                with zipfile.ZipFile(cand, 'r') as zf:
                    names = [n for n in zf.namelist() if n.lower().endswith('systemdata_inventoryslot.txt')]
                    for name in names:
                        try:
                            with zf.open(name) as fh:
                                text = fh.read().decode('utf-8-sig', 'ignore')
                        except Exception:
                            continue
                        entries = _parse_inventory_slot_csv(text)
                        if entries:
                            break
            except Exception:
                entries = []
        else:
            try:
                with open(cand, 'r', encoding='utf-8-sig') as f:
                    text = f.read()
                entries = _parse_inventory_slot_csv(text)
            except Exception:
                entries = []
        if entries:
            _INVENTORY_SLOT_CACHE = entries
            _INVENTORY_SLOT_MTIME = mtime
            _INVENTORY_SLOT_SOURCE = cand
            return
    # Fallback if nothing loaded
    if not _INVENTORY_SLOT_CACHE:
        _INVENTORY_SLOT_CACHE = []
        _INVENTORY_SLOT_MTIME = 0.0
        _INVENTORY_SLOT_SOURCE = ""


def inventory_slot_table() -> list[Dict[str, int]]:
    _ensure_inventory_slot_cache()
    return list(_INVENTORY_SLOT_CACHE)


def inventory_default_slot_count() -> int:
    table = inventory_slot_table()
    return table[0]["slot_count"] if table else 60


def inventory_slot_normalize(count: Any) -> int:
    """The persistent field inven_index has always represented capacity in local saves."""
    try:
        capacity = int(count)
    except (TypeError, ValueError):
        capacity = 0
    for row in inventory_slot_table():
        if row["slot_count"] >= capacity:
            return row["slot_count"]
    # An oversized legacy inventory must not be reduced or silently discarded.
    return max(inventory_default_slot_count(), capacity)


def inventory_tier_for_capacity(count: Any) -> int:
    """The Android wire field inven_index is the tier number, not the slot count."""
    capacity = inventory_slot_normalize(count)
    table = inventory_slot_table()
    for row in table:
        if row["slot_count"] >= capacity:
            return row["num"]
    return table[-1]["num"] if table else 1


@lru_cache(maxsize=1)
def preset_prices() -> dict[int, int]:
    path = os.path.join(SCRIPT_DIR, "inventorydata", "SystemData_PresetSlot.txt")
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {int(row["Num"]): int(row["GoldPrice"]) for row in csv.DictReader(f)}


# --- starter gear a new character must have (client expects these)
DEFAULT_WEAPON_BY_TYPE: Dict[int, int] = {0: 30000, 1: 35000, 2: 40000, 3: 45000, 4: 50000, 5: 51000, 6: 755000}
STARTER_ARMOR_ITEMS: list[int] = [55000, 60000, 65000, 70000, 75000, 25000]  # head, upper, lower, gloves, boots, cape

# kept for old fallbacks (e.g., bmnet 80203 emergency path)
STARTER_ITEMS: list[int] = [30000, 55000, 60000, 65000, 70000, 75000]


class _AtomicFile:
    @staticmethod
    def write(path: str, text: str):
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".ire-save-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            raise


def _now() -> int:
    return shop_clock.now()

def _starter_bundle_for_player(p: Dict[str, Any]) -> list[int]:
    wtype = int(p.get("weapon_item_type", 0))
    weapon_idx = int(DEFAULT_WEAPON_BY_TYPE.get(wtype, 30000))
    return [weapon_idx] + STARTER_ARMOR_ITEMS

def _equipped_indices_from_inv(inv):
    out = []
    for s in (inv or []):
        try:
            if int(s.get("item_state", 0)) == 1:
                out.append(int(s.get("item_index", 0)))
        except Exception:
            pass
    return out


@lru_cache(maxsize=1)
def _level_starts():
    directory = os.getenv("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data"))
    with open(os.path.join(directory, "SystemData_Player.csv"), encoding="utf-8-sig") as f:
        return tuple(int(row["Start_Exp"]) for row in csv.DictReader(f))


def _default_player(udid: str) -> Dict[str, Any]:
    return {
        "udid": udid or "no-udid",
        "created_at": _now(),
        "character_sn": 0,
        "character_name": "Hero",
        "character_exp": 0,
        "character_level": 1,
        "guild_sn": 0,
        "guild_name": "",
        "guild_emblem": 0,

        "device_type": 0,
        "weapon_item_type": 0,

        "currency": {"gem": 500, "gold": 0, "bone": 500, "mileage": 0},

        "starter_bundle": [],

        "inventory": [],
        "next_inven_sn": 1,
        "inventory_schema": 2,
        "inven_index": inventory_default_slot_count(),
        "preset_slots": 1,

        # Start fresh – will be finalized in set_name_and_weapon/mark_login
        "counters": {"attend_count": 1, "lete_count": 0, "ad_count": 0},
        "flags": {"is_today_first_login": True, "starter_granted": False},
        "tutorial": {"skipped": True, "completed": True, "index": 0},

        "last_login": 0,
        "posts": [],
        "shop_purchases": {},

        # Modern quests block
        "quests": {
            "active": None,
            "cleared_map": {},  # {"index:level": True}
            "best_rank": {},    # {"<index>": {"<level>": <rank:int>}}
            "try_count": {},
            "clear_count": {},
            "fail_count": {},
        },

        "expedition": [],
        "buffs": [],
    }


_PRESET_GEAR = ("weapon", "head", "upper", "lower", "gloves", "boots",
                "cape", "necklace", "ring", "bracelet")


def _forget_removed_gear(player, previous):
    """Clear only serials that disappeared during this successful transaction."""
    presets = player.get("item_sets")
    if not presets:
        return
    removed = {s["inven_sn"] for s in previous}
    removed.difference_update(s["inven_sn"] for s in player["inventory"])
    removed.discard(0)
    if removed:
        for preset in presets:
            for field in _PRESET_GEAR:
                if preset.get(field) in removed:
                    preset[field] = 0


class PlayerDB:
    def __init__(self, path: str = DB_PATH):
        self.path = path
        self.lock = threading.RLock()  # nested lock-safe
        self._mtime = None
        self._in_packet = False
        self.data = {"players": {}}
        self._load()

    # ---------- probes that never create ----------
    def db_file_exists(self) -> bool:
        try:
            return os.path.isfile(self.path) and os.path.getsize(self.path) > 0
        except Exception:
            return False

    def player_exists(self, udid: str) -> bool:
        key = udid or "no-udid"
        with self.lock:
            self._maybe_reload()
            return key in self.data.get("players", {})

    def get_character_sn_if_any(self, udid: str) -> int:
        key = udid or "no-udid"
        with self.lock:
            self._maybe_reload()
            p = self.data.get("players", {}).get(key)
            try:
                return int(p.get("character_sn", 0)) if p else 0
            except Exception:
                return 0

    def snapshot_character_data_if_any(self, udid: str):
        key = udid or "no-udid"
        with self.lock:
            self._maybe_reload()
            p = self.data.get("players", {}).get(key)
            if not p or int(p.get("character_sn", 0)) == 0:
                return None
            self.normalize_progression(p)
            c = p["currency"]
            inv = p.get("inventory") or []  # <--- define inv
            return {
                "character_sn": int(p.get("character_sn", 0)),
                "character_name": p.get("character_name", "Hero"),
                "character_exp": int(p.get("character_exp", 0)),
                "character_level": int(p.get("character_level", 1)),
                "guild_sn": int(p.get("guild_sn", 0)),
                "guild_name": p.get("guild_name", "") or "",
                "guild_emblem": int(p.get("guild_emblem", 0)),
                "character_gem": int(c.get("gem", 0)),
                "character_gold": int(c.get("gold", 0)),
                "character_bone": int(c.get("bone", 0)),
                "character_mileage": int(c.get("mileage", 0)),
                "weapon_item_type": int(p.get("weapon_item_type", 0)),
                "device_type": int(p.get("device_type", 0)),
                "equipped_items": _equipped_indices_from_inv(inv),  # <--- uses inv
            }

    # ---------- login bookkeeping ----------
    def mark_login(self, udid: str) -> Dict[str, Any]:
        key = udid or "no-udid"
        now = _now()
        with self.lock:
            p = self._get_or_create_player_nolock(key)
            from expansion import salvage
            salvage.normalize_inventory(p["inventory"])
            # Login runs in the same atomic transaction as the inventory
            # grant. A failed write leaves both the history and claim intact.
            if int(p.get("character_sn") or 0) > 0 and os.environ.get("IRE_EDITION_SOLO") == "1":
                if not self._in_packet:
                    with self.packet():
                        return self.mark_login(key)
                from expansion.campaign_repair import login
                login(self, key, p)
            from Shop_Handler import budget
            budget.migrate(p)
            last = int(p.get("last_login", 0) or 0)

            first = last == 0 or now // 86400 > last // 86400
            p.setdefault("flags", {})["is_today_first_login"] = first
            counters = p.setdefault("counters", {})
            counters["attend_count"] = max(1, int(counters.get("attend_count", 1)))
            if last and first:
                counters["attend_count"] += 1
                counters["ad_count"] = 0

            p["last_login"] = now
            # Existing saves may have been read with template-only stats.
            # Persist compatible bonus lines and polish once for each item.
            from WorldUtilities.item_handler import initialize_endgame
            for slot in p.get("inventory", ()):
                initialize_endgame(slot, login=True)
            self._save()
            return {
                "is_today_first_login": bool(p["flags"]["is_today_first_login"]),
                "attend_count": int(p.get("counters", {}).get("attend_count", 1)),
            }

    def normalize_progression(self, player):
        """Apply the active catalog once before calculating or paying XP."""
        if progression.migrate(player, _level_starts()):
            self._save()

    # ---------- persistence ----------
    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
                mtime = os.fstat(f.fileno()).st_mtime_ns
        except FileNotFoundError:
            return
        if not isinstance(data, dict) or not isinstance(data.get("players"), dict):
            raise ValueError(f"Invalid player database at {self.path}")
        self.data, self._mtime = data, mtime

    @contextmanager
    def packet(self):
        """Apply one game request atomically, including nested inventory and quest changes."""
        with self.lock:
            self._maybe_reload()
            before = deepcopy(self.data)
            self._in_packet = True
            self._festival_debits = {}
            self._campaign_receipt = None
            try:
                yield
                self._in_packet = False
                starts = _level_starts()
                current = progression.active(starts)
                for key, player in self.data["players"].items():
                    if player.get('festival76',{}).get('bonus')==0:
                        from expansion import festival
                        # Direct purchases (sockets, recipes, rerolls) debit the
                        # balance in place. A shop purchase can also return gems
                        # in the same grant. Count the larger amount once.
                        old=before["players"].get(key,{}).get("currency",{}).get("gem",0)
                        cost=old-player.get("currency",{}).get("gem",old)
                        festival.debit(player,max(cost,self._festival_debits.get(key,0)))
                    # Dormant profiles still have XP on the previous scale.
                    if current and player.get("xp_curve") != progression.CURVE:
                        continue
                    old_slots = before["players"].get(key, {}).get("inventory", ())
                    if old_slots != player.get("inventory", ()):
                        _forget_removed_gear(player, old_slots)
                    player["character_level"] = max(1, bisect_right(starts, player["character_exp"]))
                if self.data != before:
                    self._save()
            except BaseException:
                self.data = before
                raise
            finally:
                self._in_packet = False
                receipt, self._campaign_receipt = self._campaign_receipt, None
            # Only publish after the player and inventory commit succeeded.
            # A failed secondary write can be retried from the marker on login.
            if receipt:
                try:
                    _AtomicFile.write(*receipt)
                except OSError:
                    pass

    def _new_character_sn(self):
        latest = max((int(p.get("character_sn", 0)) for p in self.data["players"].values()), default=0)
        # Some ranking classes use a signed 32-bit character number.
        candidate = max(10000, latest + 1) if latest < 2147483647 else 10000
        used = {int(p["character_sn"]) for p in self.data["players"].values() if p.get("character_sn")}
        while candidate in used:
            candidate += 1
        return candidate

    def _maybe_reload(self):
        if self._in_packet:
            return
        try:
            mtime = os.stat(self.path).st_mtime_ns
        except FileNotFoundError:
            if self._mtime is not None:
                raise  # Never silently recreate a save that disappeared in use.
            return
        if mtime != self._mtime:
            self._load()  # Preserve externally changed or damaged saves on error.

    def _save(self):
        if self._in_packet:
            return
        txt = json.dumps(self.data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        _AtomicFile.write(self.path, txt)
        self._mtime = os.stat(self.path).st_mtime_ns

    # ---------- schema normalization / migration ----------
    def _normalize_player_schema_nolock(self, p: Dict[str, Any]) -> bool:
        """
        Ensure SCHEMA essentials and migrate legacy quest fields.
        Also repairs the common '0:level' quest-key bug by remapping those entries
        to the most likely real quest (active or highest try_count key).
        """
        changed = False

        # ===== Lists =====
        if isinstance(p.get("expedition"), dict) or not isinstance(p.get("expedition"), list):
            p["expedition"] = []; changed = True
        if isinstance(p.get("buffs"), dict) or not isinstance(p.get("buffs"), list):
            p["buffs"] = []; changed = True

        # ===== Essentials =====
        if "flags" not in p or not isinstance(p["flags"], dict):
            p["flags"] = {"is_today_first_login": True, "starter_granted": False}; changed = True
        if "inventory" not in p or not isinstance(p["inventory"], list):
            p["inventory"] = []; changed = True
        if "next_inven_sn" not in p:
            p["next_inven_sn"] = 1; changed = True
        if p.get("inventory_schema") != 2:
            p.setdefault("inventory_legacy_capacity", p.get("inven_index"))
            p["inventory_schema"] = 2
            changed = True
        normalized_slots = inventory_slot_normalize(p.get("inven_index"))
        if p.get("inven_index") != normalized_slots:
            p["inven_index"] = normalized_slots
            changed = True
        if not isinstance(p.get("preset_slots"), int) or p["preset_slots"] < 1:
            p["preset_slots"] = 1
            changed = True
        if "currency" not in p or not isinstance(p["currency"], dict):
            p["currency"] = {"gem": 500, "gold": 0, "bone": 500, "mileage": 0}; changed = True
        # Tutorial block – ensure structure + defaults that skip the tutorial.
        tut = p.get("tutorial")
        if not isinstance(tut, dict):
            p["tutorial"] = {"skipped": True, "completed": True, "index": 0}
            tut = p["tutorial"]
            changed = True
        else:
            try:
                idx_val = int(tut.get("index", 0) or 0)
            except Exception:
                idx_val = 0
                changed = True
            idx_val = max(0, idx_val)
            if tut.get("skipped") is not True:
                tut["skipped"] = True
                changed = True
            if tut.get("completed") is not True:
                tut["completed"] = True
                changed = True
            try:
                current_idx = int(tut.get("index", idx_val) or 0)
            except Exception:
                current_idx = 0
            if current_idx != idx_val:
                tut["index"] = idx_val
                changed = True

        # ===== Quests block: create/migrate/repair =====
        q = p.get("quests")
        if not isinstance(q, dict):
            q = {"active": None, "cleared_map": {}, "best_rank": {}, "try_count": {}, "clear_count": {}, "fail_count": {}}
            p["quests"] = q
            changed = True

        # (1) cleared -> cleared_map
        if "cleared_map" not in q or not isinstance(q["cleared_map"], dict):
            cmap = {}
            legacy_cleared = q.get("cleared")
            if isinstance(legacy_cleared, list):
                for entry in legacy_cleared:
                    if isinstance(entry, dict):
                        for k, v in entry.items():
                            ks = str(k).strip()
                            if ks:
                                cmap[ks] = bool(v)
            q["cleared_map"] = cmap
            changed = True

        # (2) best_star -> best_rank (3★->2, 2★->3, 1★->4)
        if "best_rank" not in q or not isinstance(q["best_rank"], dict):
            def _rank_from_star(st):
                try: st = int(st)
                except Exception: st = 0
                if st >= 3: return 2
                if st == 2: return 3
                if st == 1: return 4
                return 0

            br = {}
            bs = q.get("best_star")
            if isinstance(bs, dict):
                for k, v in bs.items():
                    if isinstance(v, dict):
                        try:
                            idx_s = str(int(k))
                        except Exception:
                            continue
                        for lv_s, star_v in v.items():
                            try:
                                lv_s2 = str(int(lv_s)); rk = _rank_from_star(star_v)
                                if rk > 0: br.setdefault(idx_s, {})[lv_s2] = rk
                            except Exception:
                                pass
                    else:
                        if ":" in str(k):
                            idx_s, lv_s = str(k).split(":", 1)
                            try:
                                idx_s2 = str(int(idx_s)); lv_s2 = str(int(lv_s)); rk = _rank_from_star(v)
                                if rk > 0: br.setdefault(idx_s2, {})[lv_s2] = rk
                            except Exception:
                                pass
            q["best_rank"] = br
            changed = True

        # (3) Repair '0:*' keys caused by missing quest_index on success
        def _pick_fix_index_level(qobj: Dict[str, Any]):
            act = qobj.get("active") or {}
            if isinstance(act, dict):
                try:
                    ai = int(act.get("quest_index") or 0); al = int(act.get("quest_level") or 1)
                except Exception:
                    ai, al = 0, 1
                if ai > 0:
                    return ai, al
            tc = qobj.get("try_count") or {}
            cand = []
            for k in tc.keys():
                ks = str(k)
                if ":" in ks:
                    a, b = ks.split(":", 1)
                    try: cand.append((int(a), int(b)))
                    except Exception: pass
            if cand:
                cand.sort()
                return cand[-1]
            return None, None

        need_fix = any(str(k).startswith("0:") for k in (q.get("cleared_map") or {}).keys()) or ("0" in (q.get("best_rank") or {}))
        if need_fix:
            fi, fl = _pick_fix_index_level(q)
            if fi and fi > 0:
                for map_name in ("cleared_map", "try_count", "clear_count", "fail_count"):
                    m = q.get(map_name)
                    if not isinstance(m, dict): continue
                    for k in list(m.keys()):
                        ks = str(k)
                        if ks.startswith("0:"):
                            _, lv_s = ks.split(":", 1)
                            new_k = f"{fi}:{lv_s}"
                            try:
                                if map_name in ("try_count", "clear_count", "fail_count"):
                                    m[new_k] = int(m.get(new_k, 0)) + int(m.get(k, 0))
                                else:
                                    m[new_k] = bool(m.get(k, False))
                            except Exception:
                                m[new_k] = m.get(new_k, m.get(k))
                            del m[k]
                            changed = True
                br = q.get("best_rank")
                if isinstance(br, dict) and "0" in br and isinstance(br["0"], dict):
                    lvlmap = br.pop("0")
                    dst = br.setdefault(str(int(fi)), {})
                    for lv_s, rnk in lvlmap.items():
                        try: dst[str(int(lv_s))] = int(rnk)
                        except Exception: pass
                    changed = True

        return changed

    # ---------- internal ----------
    def _get_or_create_player_nolock(self, key: str) -> Dict[str, Any]:
        """
        INTERNAL: caller must hold self.lock.
        Creates a new default player if missing, and normalizes required fields.
        """
        self._maybe_reload()
        p = self.data["players"].get(key)
        if not p:
            p = _default_player(key)
            if progression.active(_level_starts()):
                p["xp_curve"] = progression.CURVE
            self.data["players"][key] = p
            self._save()
        # Normalize/migrate (idempotent)
        migrated = progression.migrate(p, _level_starts())
        if self._normalize_player_schema_nolock(p) or migrated:
            self._save()
        return p

    def _equip_default_weapon_nolock(self, p: Dict[str, Any]) -> bool:
        """
        Ensure at least one item with item_state==1 exists (equipped weapon).
        If none is equipped, equip (or add+equip) a default weapon derived from weapon_item_type.
        Returns True if it made a change.
        """
        inv = p.get("inventory") or []
        for s in inv:
            try:
                if int(s.get("item_state", 0)) == 1:
                    return False
            except Exception:
                continue

        try:
            wtype = int(p.get("weapon_item_type", 0))
        except Exception:
            wtype = 0
        idx = int(DEFAULT_WEAPON_BY_TYPE.get(wtype, DEFAULT_WEAPON_BY_TYPE[0]))

        for s in inv:
            try:
                if int(s.get("item_index", -1)) == idx:
                    s["item_state"] = 1
                    return True
            except Exception:
                continue

        sn = int(p.get("next_inven_sn", 1))
        p["next_inven_sn"] = sn + 1
        inv.append({
            "inven_sn": sn,
            "is_lock": False,
            "item_index": idx,
            "item_count": 1,
            "item_state": 1,  # (left as-is; do not auto-equip on brand-new characters)
        })
        return True

    def _grant_starter_items_nolock(self, p: Dict[str, Any], items: Iterable[int]) -> int:
        """
        Append starter items once and EQUIP them, so the client can build the combined mesh immediately.
        Idempotent by 'starter_granted' flag.
        """
        flags = p.setdefault("flags", {})
        if flags.get("starter_granted"):
            return 0

        inv = p.setdefault("inventory", [])
        have = set(int(s.get("item_index", -1)) for s in inv)
        added = 0

        for raw in items:
            idx = int(raw)
            if idx in have:
                continue
            sn = int(p.get("next_inven_sn", 1))
            p["next_inven_sn"] = sn + 1
            inv.append({
                "inven_sn": sn,
                "is_lock": False,
                "item_index": idx,
                "item_count": 1,
                "item_state": 1,  # EQUIPPED
            })
            from WorldUtilities.item_handler import initialize_weapon
            initialize_weapon(inv[-1])
            added += 1

        flags["starter_granted"] = True
        return added

    # ---------- API ----------
    def list_players(self):
        with self.lock:
            self._maybe_reload()
            return list(self.data.get("players", {}).keys())

    def get_player(self, udid: str) -> Dict[str, Any]:
        key = udid or "no-udid"
        with self.lock:
            return self._get_or_create_player_nolock(key)

    def ensure_character(self, udid: str) -> Dict[str, Any]:
        key = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(key)
            if int(p.get("character_sn", 0)) == 0:
                p["character_sn"] = self._new_character_sn()
                # Created after the campaign repair. Never compensate new games.
                p["campaign_repair_69"] = {"new": True}
                p["gem_gift_70"] = 0
                # Do NOT grant starter items on create.
                self._save()
            return p

    def grant_starter_items(self, udid: str, items: Iterable[int] | None = None, force: bool = False) -> int:
        """
        Seed the default kit exactly once (or again if force=True). Works at 80101 create time.
        """
        key = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(key)

            if items is None:
                items = _starter_bundle_for_player(p)

            # If they were already granted and not forcing, do nothing
            if p.setdefault("flags", {}).get("starter_granted") and not force:
                return 0

            added = self._grant_starter_items_nolock(p, items)
            if added:
                self._save()
            return added

    def set_name_and_weapon(self, udid: str, name: str, weapon_item_type: int, device_type: int | None = None):
        key = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(key)
            is_new = int(p.get("character_sn", 0)) == 0

            if is_new:
                p["character_sn"] = self._new_character_sn()
                # Created after the campaign repair. Never compensate new games.
                p["campaign_repair_69"] = {"new": True}
                p["gem_gift_70"] = 0
                # New player defaults here: skip tutorial entirely.
                p["tutorial"] = {"skipped": True, "completed": True, "index": 0}
                p.setdefault("flags", {})["is_today_first_login"] = True
                p.setdefault("counters", {})["attend_count"] = 1

            # (Existing code) apply choices
            if name:
                p["character_name"] = name
            try:
                p["weapon_item_type"] = int(weapon_item_type)
            except Exception:
                p["weapon_item_type"] = 0
            if device_type is not None:
                try:
                    p["device_type"] = int(device_type)
                except Exception:
                    p["device_type"] = 0

            # (Existing code) grant + equip starter kit once on creation
            if is_new and not p.setdefault("flags", {}).get("starter_granted"):
                bundle = _starter_bundle_for_player(p)
                p["starter_bundle"] = list(bundle)
                self._grant_starter_items_nolock(p, bundle)

            self._save()

    def add_item(self, udid: str, item_index: int, count: int = 1, equipped: bool = False, *, whole_stack: bool = False) -> Dict[str, Any]:
        key = udid or "no-udid"
        try:
            idx = int(item_index)
        except Exception:
            idx = 0
        try:
            total = int(count)
        except Exception:
            total = 0
        if total <= 0 or idx <= 0:
            return {}
        with self.lock:
            p = self._get_or_create_player_nolock(key)
            inventory = p["inventory"]
            max_stack = max(1, _item_stack_limit(idx))
            unique_equipment = _item_is_unique_equipment(idx)
            if unique_equipment:
                max_stack = 1
            if total > 10000 or total > 1000 * max_stack:
                raise ValueError("Invalid item quantity")
            stackable = (not equipped) and max_stack > 1 and not unique_equipment
            remaining = total
            updated_slot: Optional[Dict[str, Any]] = None

            if stackable:
                for slot in inventory:
                    try:
                        if int(slot.get("item_index", 0)) != idx:
                            continue
                        if int(slot.get("item_state", 0)) != 0:
                            continue
                    except Exception:
                        continue
                    current = int(slot.get("item_count", 0) or 0)
                    if current >= max_stack:
                        continue
                    if idx in (97250, 97251) and (slot.get("is_lock") or slot.get("forge_offer")):
                        continue
                    # Appraisal replies can describe exactly one output slot.
                    if whole_stack and (max_stack-current < remaining or slot.get("is_lock")):
                        continue
                    addable = min(remaining, max_stack - current)
                    if addable <= 0:
                        continue
                    slot["item_count"] = current + addable
                    remaining -= addable
                    updated_slot = slot
                    if remaining <= 0:
                        break

            while remaining > 0:
                sn = int(p.get("next_inven_sn", 1))
                p["next_inven_sn"] = sn + 1
                if stackable:
                    take = min(remaining, max_stack)
                else:
                    take = 1
                item = {
                    "inven_sn": sn,
                    "is_lock": False,
                    "item_index": idx,
                    "item_count": take,
                    "item_state": 1 if equipped else 0,
                }
                if unique_equipment:
                    from WorldUtilities.item_handler import initialize_endgame, initialize_weapon
                    initialize_weapon(item)
                    initialize_endgame(item)
                inventory.append(item)
                updated_slot = item
                remaining -= take

            self._save()
            return dict(updated_slot) if updated_slot is not None else {}

    def add_items(self, udid: str, items: list):
        out = []
        for item_index, cnt in items:
            out.append(self.add_item(udid, int(item_index), int(cnt), equipped=False))
        return out

    def get_currency(self, udid: str):
        with self.lock:
            p = self.get_player(udid)
            return dict(p["currency"])

    def adjust_currency(self, udid: str, gem=0, gold=0, bone=0, mileage=0):
        key = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(key)
            c = p["currency"]
            if int(gem)<0 and self._in_packet:
                paid=min(int(c["gem"]),-int(gem))
                self._festival_debits[key]=self._festival_debits.get(key,0)+paid
            c["gem"]     = max(0, c["gem"] + int(gem))
            c["gold"]    = max(0, c["gold"] + int(gold))
            c["bone"]    = max(0, c["bone"] + int(bone))
            c["mileage"] = max(0, c["mileage"] + int(mileage))
            self._save()
            return dict(c)

    def set_currency(self, udid: str, gem=None, gold=None, bone=None, mileage=None):
        key = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(key)
            c = p["currency"]
            if gem     is not None: c["gem"]     = max(0, int(gem))
            if gold    is not None: c["gold"]    = max(0, int(gold))
            if bone    is not None: c["bone"]    = max(0, int(bone))
            if mileage is not None: c["mileage"] = max(0, int(mileage))
            self._save()
            return dict(c)

    def consume_item(self, udid: str, item_index: int, count: int):
        key = udid or "no-udid"
        item_index = int(item_index)
        need = int(count)
        if need <= 0:
            return None
        with self.lock:
            p = self.get_player(key)
            for slot in p.get("inventory", []):
                try:
                    if int(slot.get("item_index", 0)) != item_index:
                        continue
                    current = int(slot.get("item_count", 0) or 0)
                except Exception:
                    continue
                if current < need:
                    continue
                remaining = current - need
                slot["item_count"] = remaining
                item_type = int(slot.get("item_type", 0) or 0)
                del_item = {
                    "inven_sn": slot.get("inven_sn", 0),
                    "item_index": item_index,
                    "item_type": item_type,
                    "item_count": max(0, remaining),
                }
                if remaining <= 0:
                    try:
                        p.get("inventory", []).remove(slot)
                    except Exception:
                        pass
                self._save()
                return del_item
            return None

    def consume_inventory_slot(self, udid: str, inven_sn: int, count: int):
        key = udid or "no-udid"
        need = int(count)
        if need <= 0:
            return None
        with self.lock:
            p = self.get_player(key)
            inventory = p.get("inventory", [])
            target = None
            for slot in inventory:
                try:
                    if int(slot.get("inven_sn", 0)) == int(inven_sn):
                        target = slot
                        break
                except Exception:
                    continue
            if not target:
                return None
            current = int(target.get("item_count", 0) or 0)
            if current < need:
                return None
            item_index = int(target.get("item_index", 0) or 0)
            item_type = int(target.get("item_type", 0) or 0)
            removed = {
                "inven_sn": target.get("inven_sn", 0),
                "item_index": item_index,
                "item_type": item_type,
                "item_count": need,
            }
            remaining = current - need
            if remaining <= 0:
                try:
                    inventory.remove(target)
                except Exception:
                    pass
                snapshot = None
                remaining = 0
            else:
                target["item_count"] = remaining
                snapshot = dict(target)
            self._save()
            return {"removed": removed, "remaining": remaining, "slot": snapshot}

    def record_shop_buy(self, udid: str, index: int, scope: str = "none"):
        k = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(k)
            idx = str(int(index))
            now = _now()
            entry = p["shop_purchases"].get(idx)
            if isinstance(entry, dict):
                entry["count"] = int(entry.get("count", 0)) + 1
                entry["last_buy"] = now
                entry["scope"] = scope or entry.get("scope", "none")
            else:
                base_count = int(entry or 0)
                entry = {"count": base_count + 1, "last_buy": now, "scope": scope or "none"}
            p["shop_purchases"][idx] = entry
            self._save()
            return int(entry["count"]), int(entry["last_buy"])

    def get_shop_purchases(self, udid: str):
        k = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(k)
            out = {}
            for idx, v in p["shop_purchases"].items():
                if isinstance(v, dict):
                    out[idx] = {"count": int(v.get("count", 0)),
                                "last_buy": int(v.get("last_buy", 0)),
                                "scope": v.get("scope") or "none"}
                else:
                    out[idx] = {"count": int(v or 0), "last_buy": 0, "scope": "none"}
            return out

    def clean_shop_resets(self, udid: str, reset_due_cb):
        """
        Drop expired limited-purchase counters so PremiumShop products refresh
        at the start of their next period. `reset_due_cb` should be a callable
        taking (scope:str, last_buy_ts:int) -> bool.
        Returns True if any records were modified.
        """
        key = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(key)
            purchases = p.get("shop_purchases")
            if not isinstance(purchases, dict):
                p["shop_purchases"] = {}
                self._save()
                return True

            if not callable(reset_due_cb):
                return False

            changed = False
            for idx in list(purchases.keys()):
                entry = purchases.get(idx)
                if not isinstance(entry, dict):
                    # Legacy numeric counter – nothing to reset automatically.
                    continue

                scope_raw = entry.get("scope") or "none"
                scope = str(scope_raw).strip().lower() or "none"
                if scope not in ("daily", "two_day", "weekly", "monthly", "subscription"):
                    continue

                try:
                    last_buy = int(entry.get("last_buy", 0) or 0)
                except Exception:
                    last_buy = 0

                try:
                    due = bool(reset_due_cb(scope, last_buy))
                except Exception:
                    due = False

                if not due:
                    continue

                # Reset by removing the entry entirely – callers fall back to 0.
                purchases.pop(idx, None)
                changed = True

            if changed:
                self._save()
            return changed

    def snapshot_character_data(self, udid: str) -> Dict[str, Any]:
        with self.lock:
            p = self._get_or_create_player_nolock(udid or "no-udid")
            if int(p.get("character_sn", 0)) == 0:
                p["character_sn"] = self._new_character_sn()
                # Created after the campaign repair. Never compensate new games.
                p["campaign_repair_69"] = {"new": True}
                p["gem_gift_70"] = 0
                # NOTE: leave inventory grant behavior as you prefer.
            self._save()
            self.normalize_progression(p)
            c = p["currency"]
            inv = p.get("inventory") or []  # <--- define inv
            return {
                "character_sn": int(p.get("character_sn", 0)),
                "character_name": p.get("character_name", "Hero"),
                "character_exp": int(p.get("character_exp", 0)),
                "character_level": int(p.get("character_level", 1)),
                "guild_sn": int(p.get("guild_sn", 0)),
                "guild_name": p.get("guild_name", "") or "",
                "guild_emblem": int(p.get("guild_emblem", 0)),
                "character_gem": int(c.get("gem", 0)),
                "character_gold": int(c.get("gold", 0)),
                "character_bone": int(c.get("bone", 0)),
                "character_mileage": int(c.get("mileage", 0)),
                "weapon_item_type": int(p.get("weapon_item_type", 0)),
                "device_type": int(p.get("device_type", 0)),
                "equipped_items": _equipped_indices_from_inv(inv),  # <--- uses inv
            }

    def bump_counter(self, udid: str, key: str, delta: int = 1) -> int:
        """Small helper used by ad_count etc."""
        k = udid or "no-udid"
        with self.lock:
            p = self._get_or_create_player_nolock(k)
            c = p.setdefault("counters", {})
            c[key] = int(c.get(key, 0)) + int(delta)
            self._save()
            return int(c[key])


# Global singleton
db = PlayerDB()
