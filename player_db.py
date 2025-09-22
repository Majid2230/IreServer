# player_db.py
# Minimal persistent player DB (JSON on disk) for IRE server.

import os, json, time, threading, csv, zipfile, io
from typing import Dict, Any, Iterable, Optional

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH    = os.path.abspath(os.environ.get("IRE_DB_PATH", os.path.join(SCRIPT_DIR, "ire_players.json")))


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
    return (
        os.path.join(SCRIPT_DIR, "inventorydata", "SystemData_InventorySlot.txt"),
        os.path.join(base, "SystemData_InventorySlot.txt"),
        os.path.join(SCRIPT_DIR, "SystemData_InventorySlot.txt"),
        os.path.join(base, "SystemData_InventorySlot.csv"),
        os.path.join(SCRIPT_DIR, "SystemData_Inventory.zip"),
        os.path.join(base, "SystemData_Inventory.zip"),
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
    if not text:
        return []
    stream = io.StringIO(text)
    try:
        reader = csv.DictReader(stream)
    except Exception:
        return []
    if not reader.fieldnames:
        return []
    headers = [h.strip().lower() for h in reader.fieldnames if h]

    def pick(*names: str) -> Optional[str]:
        for name in names:
            if name and name.lower() in headers:
                return reader.fieldnames[headers.index(name.lower())]
        return None

    num_field = pick("num", "index", "tier", "level")
    slot_field = pick("slotcount", "slot_count", "slots", "count")
    gold_field = pick("goldprice", "gold_price", "gold", "costgold", "price_gold")
    gem_field = pick("gemprice", "gem_price", "gem", "costgem", "price_gem")

    if slot_field is None:
        return []

    out: list[Dict[str, int]] = []
    for row in reader:
        try:
            num = int(float(row.get(num_field, len(out)) or len(out))) if num_field else len(out)
        except Exception:
            num = len(out)
        try:
            slot_count = int(float(row.get(slot_field, 0) or 0))
        except Exception:
            continue
        try:
            gold_price = int(float(row.get(gold_field, 0) or 0)) if gold_field else 0
        except Exception:
            gold_price = 0
        try:
            gem_price = int(float(row.get(gem_field, 0) or 0)) if gem_field else 0
        except Exception:
            gem_price = 0
        if slot_count <= 0:
            continue
        out.append({
            "num": int(num),
            "slot_count": int(slot_count),
            "gold_price": max(0, int(gold_price)),
            "gem_price": max(0, int(gem_price)),
        })
    out.sort(key=lambda e: (e["slot_count"], e["num"]))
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
    if not table:
        return 60
    try:
        # Prefer the smallest slot count entry as the base tier
        entry = min(table, key=lambda e: (e["slot_count"], e["num"]))
        return int(entry.get("slot_count", 60))
    except Exception:
        return 60


def inventory_slot_normalize(count: Any) -> int:
    table = inventory_slot_table()
    try:
        cur = int(count)
    except Exception:
        cur = 0
    if cur <= 0:
        return inventory_default_slot_count()
    if not table:
        return cur
    slots = sorted({entry["slot_count"] for entry in table})
    for sc in slots:
        if cur <= sc:
            return sc
    return slots[-1]


def inventory_slot_apply(current_count: Any, add_count: Any) -> int:
    table = inventory_slot_table()
    cur = inventory_slot_normalize(current_count)
    try:
        add = int(add_count)
    except Exception:
        add = 0
    if add <= 0:
        return cur
    if not table:
        return max(cur, cur + add)
    slots = sorted({entry["slot_count"] for entry in table})
    # If the client sends the absolute slot count we should honour it directly.
    if add in slots:
        target = max(cur, add)
    else:
        target = max(cur, cur + add)
    for sc in slots:
        if sc >= target:
            return sc
    return slots[-1]


# --- starter gear a new character must have (client expects these)
DEFAULT_WEAPON_BY_TYPE: Dict[int, int] = {0: 30000, 1: 35503, 2: 40000, 3: 45000}
STARTER_ARMOR_ITEMS: list[int] = [55000, 60000, 65000, 70000, 75000, 25000]  # head, upper, lower, gloves, boots, cape

# kept for old fallbacks (e.g., bmnet 80203 emergency path)
STARTER_ITEMS: list[int] = [30000, 55000, 60000, 65000, 70000, 75000]


class _AtomicFile:
    @staticmethod
    def write(path: str, text: str):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        try:
            os.replace(tmp, path)
        except Exception:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception:
                pass
            os.rename(tmp, path)


def _now() -> int:
    return int(time.time())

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


def _default_player(udid: str) -> Dict[str, Any]:
    return {
        "udid": udid or "no-udid",
        "created_at": _now(),
        "character_sn": 0,
        "character_name": "Hero",
        "character_exp": 0,
        "character_level": 11,
        "guild_sn": 0,
        "guild_name": "",
        "guild_emblem": 0,

        "device_type": 0,
        "weapon_item_type": 0,

        "currency": {"gem": 500, "gold": 0, "bone": 500, "mileage": 0},

        "starter_bundle": [],

        "inventory": [],
        "next_inven_sn": 1,
        "inven_index": inventory_default_slot_count(),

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


class PlayerDB:
    def __init__(self, path: str = DB_PATH):
        self.path = path
        self.lock = threading.RLock()  # nested lock-safe
        self._mtime = 0.0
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
            last = int(p.get("last_login", 0) or 0)

            tut = p.setdefault("tutorial", {})
            if last == 0:
                # Brand-new account's first login
                p.setdefault("flags", {})["is_today_first_login"] = True
                c = p.setdefault("counters", {})
                # Ensure it stays at 1 on this first session
                if int(c.get("attend_count", 0)) < 1:
                    c["attend_count"] = 1
            else:
                # Existing player: never treat as "first login" again
                p.setdefault("flags", {})["is_today_first_login"] = False

            tut["skipped"] = True
            tut["completed"] = True
            tut["index"] = 0

            p["last_login"] = now
            self._save()
            return {
                "is_today_first_login": bool(p["flags"]["is_today_first_login"]),
                "attend_count": int(p.get("counters", {}).get("attend_count", 1)),
            }

    # ---------- persistence ----------
    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
            if not isinstance(self.data, dict) or "players" not in self.data:
                self.data = {"players": {}}
        except Exception:
            self.data = {"players": {}}
        try:
            self._mtime = os.path.getmtime(self.path)
        except Exception:
            self._mtime = time.time()

    def _maybe_reload(self):
        try:
            m = os.path.getmtime(self.path)
            if m > self._mtime:
                self._load()
        except Exception:
            pass

    def _save(self):
        txt = json.dumps(self.data, ensure_ascii=False, separators=(",", ":"))
        _AtomicFile.write(self.path, txt)
        try:
            self._mtime = os.path.getmtime(self.path)
        except Exception:
            self._mtime = time.time()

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
        base_slots = inventory_default_slot_count()
        try:
            raw_slots = int(p.get("inven_index", 0) or 0)
        except Exception:
            raw_slots = 0
        normalized_slots = inventory_slot_normalize(raw_slots if raw_slots > 0 else base_slots)
        if raw_slots != normalized_slots:
            p["inven_index"] = normalized_slots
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
            self.data["players"][key] = p
            self._save()
        # Normalize/migrate (idempotent)
        if self._normalize_player_schema_nolock(p):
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
                base = _now()
                p["character_sn"] = int(f"{base}001")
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
                base = _now()
                p["character_sn"] = int(f"{base}001")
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

    def add_item(self, udid: str, item_index: int, count: int = 1, equipped: bool = False) -> Dict[str, Any]:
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
                if scope not in ("daily", "weekly", "monthly"):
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
                base = _now()
                p["character_sn"] = int(f"{base}001")
                # NOTE: leave inventory grant behavior as you prefer.
            self._save()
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
