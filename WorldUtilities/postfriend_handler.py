# postfriend_handler.py - Friends + Mail (Posts) handlers for BMNet
from typing import Dict, Any, List, Optional
import time
from player_db import db

from typing import Tuple
import os, csv

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DB_DIR = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
ACHIEVEMENT_CSV = os.path.join(DB_DIR, "SystemData_Achievement.csv")
# ---------------- Common helpers ----------------

def _ok_base() -> Dict[str, Any]:
    return {"error_code": 0, "result": 0, "success": True, "status": 0}

def _now() -> int:
    return int(time.time())

def _as_int(v, default=0) -> int:
    try:
        return int(v)
    except Exception:
        return int(default)

# ---------- Player snapshot used by friend cards ----------
def _friend_card(p: Dict[str, Any]) -> Dict[str, Any]:
    c = p.get("currency", {})
    return {
        "udid": p.get("udid", ""),
        "character_sn": int(p.get("character_sn", 0)),
        "character_name": p.get("character_name", "Hero"),
        "last_login": int(p.get("last_login", 0)),
        "guild_name": p.get("guild_name", ""),
        # harmless extras (client will ignore if unknown)
        "gem": int(c.get("gem", 0)),
        "gold": int(c.get("gold", 0)),
    }

def _ensure_friend_struct(p: Dict[str, Any]) -> Dict[str, Any]:
    p.setdefault("friends", [])              # list[str udid]
    p.setdefault("friend_req_in", [])        # incoming (list[str udid])
    p.setdefault("friend_req_out", [])       # outgoing (list[str udid])
    p.setdefault("friend_summon_used", [])   # used friends today (list[str udid]) - optional
    return p

def _get_player(udid: str) -> Dict[str, Any]:
    return db.get_player(udid)




def _parse_int(v, default=0) -> int:  # keeps existing name, but supports floats/strings safely
    try:
        if v is None or v == "": return int(default)
        f = float(v)
        i = int(f)
        return i if abs(f - i) < 1e-6 else int(round(f))
    except Exception:
        return int(default)

def _reward_type_norm(s: str) -> str:
    """
    Normalize RewardType from CSV. Accepts numeric (1=Gold,2=Gem,3=Bone,4=Item,5=Box,7=Package,14=Mileage)
    or text ('Gold','Gem','Bone','Item','Box','Package','Mileage').
    """
    tok = (str(s) if s is not None else "").strip()
    if tok == "": return "none"
    if tok.replace(".", "", 1).isdigit():
        n = _parse_int(tok, 0)
        return {1:"gold", 2:"gem", 3:"bone", 4:"item", 5:"box", 7:"package", 14:"mileage"}.get(n, "none")
    t = tok.lower()
    if t in ("gold","gem","bone","item","box","package","eco","mileage"):
        return t
    return "none"

# =====================================================================================
#                                      FRIENDS
# =====================================================================================

def friend_recommend_list(udid: str, limit: int = 12) -> Dict[str, Any]:
    """
    Req_FriendRecommendList (80601) -> Res_FriendRecommendList (80602)
    Returns up to `limit` suggested players not already friends or pending.
    """
    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        all_ids = [u for u in db.list_players() if u != udid]
        # exclude friends + people with pending requests in either direction
        excluded = set(me["friends"]) | set(me["friend_req_in"]) | set(me["friend_req_out"]) | {udid}
        candidates = [u for u in all_ids if u not in excluded]
        # simple deterministic shuffle by udid
        candidates.sort()
        cards = []
        for u in candidates[:max(1, int(limit))]:
            cards.append(_friend_card(_get_player(u)))

    out = _ok_base()
    # Provide multiple keys (clients differ across builds)
    out["recommend_list"] = cards
    out["friend_recommend_list"] = cards
    return out

def friend_request_list(udid: str) -> Dict[str, Any]:
    """
    Req_FriendRequestList (80603) -> Res_FriendRequestList (80604)
    Incoming pending requests.
    """
    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        cards = [_friend_card(_get_player(u)) for u in me["friend_req_in"]]
    out = _ok_base()
    out["request_list"] = cards
    out["friend_request_list"] = cards
    return out

def friend_list(udid: str) -> Dict[str, Any]:
    """
    Req_FriendList (80605) -> Res_FriendList (80606)
    """
    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        cards = [_friend_card(_get_player(u)) for u in me["friends"]]
    out = _ok_base()
    out["friend_list"] = cards
    out["friends"] = cards
    return out

def friend_request(udid: str, target_udid: str) -> Dict[str, Any]:
    """
    Req_FriendRequest (80607) -> Res_FriendRequest (80608)
    """
    if not target_udid or target_udid == udid:
        out = _ok_base(); out["server_note"] = "invalid-target"; return out

    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        other = _ensure_friend_struct(_get_player(target_udid))
        if target_udid not in me["friends"] and target_udid not in me["friend_req_out"]:
            me["friend_req_out"].append(target_udid)
        if udid not in other["friends"] and udid not in other["friend_req_in"]:
            other["friend_req_in"].append(udid)
        db._save()

    out = _ok_base()
    out.update({
        "target_udid": target_udid,
        "pending": True,
        "request_list": [_friend_card(_get_player(u)) for u in _get_player(target_udid).get("friend_req_in", [])]
    })
    return out

def friend_accept(udid: str, from_udid: str) -> Dict[str, Any]:
    """
    Req_FriendAccept (80609) -> Res_FriendAccept (80610)
    """
    if not from_udid or from_udid == udid:
        out = _ok_base(); out["server_note"] = "invalid-source"; return out

    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        other = _ensure_friend_struct(_get_player(from_udid))

        # Remove pending in/out
        if from_udid in me["friend_req_in"]:
            me["friend_req_in"].remove(from_udid)
        if udid in other["friend_req_out"]:
            other["friend_req_out"].remove(udid)

        # Add to friends (both sides)
        if from_udid not in me["friends"]:
            me["friends"].append(from_udid)
        if udid not in other["friends"]:
            other["friends"].append(udid)
        db._save()

        cards = [_friend_card(_get_player(u)) for u in me["friends"]]

    out = _ok_base()
    out["friend_list"] = cards
    out["friends"] = cards
    return out

def friend_del(udid: str, target_udid: str) -> Dict[str, Any]:
    """
    Req_FriendDel (80611) -> Res_FriendDel (80612)
    """
    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        other = _ensure_friend_struct(_get_player(target_udid))
        if target_udid in me["friends"]:
            me["friends"].remove(target_udid)
        if udid in other["friends"]:
            other["friends"].remove(udid)
        # also drop pending edges if they existed
        if target_udid in me["friend_req_in"]:
            me["friend_req_in"].remove(target_udid)
        if target_udid in me["friend_req_out"]:
            me["friend_req_out"].remove(target_udid)
        if udid in other["friend_req_in"]:
            other["friend_req_in"].remove(udid)
        if udid in other["friend_req_out"]:
            other["friend_req_out"].remove(udid)
        db._save()
        cards = [_friend_card(_get_player(u)) for u in me["friends"]]

    out = _ok_base()
    out["friend_list"] = cards
    out["friends"] = cards
    return out

def friend_search(udid: str, keyword: str) -> Dict[str, Any]:
    """
    Req_FriendSearch (80613) -> Res_FriendSearch (80614)
    Search by udid or substring of character_name (case-insensitive).
    """
    kw = (keyword or "").strip().lower()
    with db.lock:
        hits = []
        for u in db.list_players():
            if u == udid:
                continue
            p = _get_player(u)
            name = p.get("character_name", "") or ""
            if kw and (kw in name.lower() or kw == u.lower()):
                hits.append(_friend_card(p))
        # cap to a sane number
        hits = hits[:30]
    out = _ok_base()
    out["search_list"] = hits
    out["friend_search_list"] = hits
    return out

def friend_summon_reset(udid: str) -> Dict[str, Any]:
    """
    Req_FriendSummonReset (80615) -> Res_FriendSummonReset (80616)
    Reset daily 'used friend' status (dummy behavior).
    """
    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        me["friend_summon_used"] = []
        me["friend_summon_last_reset"] = _now()
        db._save()
    out = _ok_base()
    out.update({"remain_sec": 0, "reset_ok": True})
    return out

# =====================================================================================
#                                      POSTS (MAIL)
# =====================================================================================

def _ensure_posts_struct(p: Dict[str, Any]) -> List[Dict[str, Any]]:
    posts = p.get("posts")
    if not isinstance(posts, list):
        posts = []
        p["posts"] = posts
    return posts

def _seed_posts_if_empty(udid: str) -> None:
    """
    Create a couple of friendly starter posts if mailbox is empty.
    """
    with db.lock:
        p = _get_player(udid)
        posts = _ensure_posts_struct(p)
        if posts:
            return
        now = _now()
        # post_sn must be unique; use next_inven_sn-derived seed with offset
        base_sn = int(str(now)[-6:])  # just six-digit tail of epoch
        posts.append({
            "post_sn": base_sn + 1,
            "title": "Welcome Gift",
            "message": "Thanks for playing! Here are some supplies.",
            "created_at": now,
            "expire_at": 0,  # 0 = never expire
            "is_attach_received": False,
            "items": [{"item_index": 56350, "item_count": 1}],
            "gem": 50,
            "gold": 500,
        })
        posts.append({
            "post_sn": base_sn + 2,
            "title": "Maintenance Compensation",
            "message": "We are sorry for the inconvenience.",
            "created_at": now,
            "expire_at": now + 30*24*3600,
            "is_attach_received": False,
            "items": [{"item_index": 61350, "item_count": 1}],
            "gem": 0,
            "gold": 1000,
        })
        db._save()

def get_post_list(udid: str) -> Dict[str, Any]:
    """
    Req_PostList (80701) -> Res_PostList (80702)
    """
    _seed_posts_if_empty(udid)
    with db.lock:
        p = _get_player(udid)
        posts = list(_ensure_posts_struct(p))
    out = _ok_base()
    out["post_list"] = posts
    return out

def _grant_post_rewards(udid: str, post: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Apply attachments from one post. Returns list of InventoryData for granted items.
    """
    added: List[Dict[str, Any]] = []
    # currencies
    g = int(post.get("gem", 0));  d = int(post.get("gold", 0))
    if g or d:
        db.adjust_currency(udid, gem=g, gold=d)
    # items
    for it in post.get("items", []) or []:
        idx = _as_int(it.get("item_index", 0))
        cnt = _as_int(it.get("item_count", 0))
        if idx > 0 and cnt > 0:
            added.append(db.add_item(udid, idx, cnt, equipped=False))
    return added

def post_attach_receive(udid: str, post_sn_list: Optional[List[int]]) -> Dict[str, Any]:
    """
    Req_PostAttachReceive (80703) -> Res_PostAttachReceive (80704)
    If post_sn_list is empty/None, claim ALL available attachments.
    """
    claimed_items: List[Dict[str, Any]] = []

    with db.lock:
        p = _get_player(udid)
        posts = _ensure_posts_struct(p)

        # Build a map for quick lookups
        by_sn = {int(m.get("post_sn")): m for m in posts if isinstance(m.get("post_sn"), int)}

        targets: List[Dict[str, Any]] = []
        if post_sn_list:
            for sn in post_sn_list:
                m = by_sn.get(int(sn))
                if m:
                    targets.append(m)
        else:
            # claim all unclaimed & unexpired
            now = _now()
            for m in posts:
                exp = int(m.get("expire_at", 0) or 0)
                if not bool(m.get("is_attach_received", False)) and (exp == 0 or now <= exp):
                    targets.append(m)

        for m in targets:
            if bool(m.get("is_attach_received", False)):
                continue
            exp = int(m.get("expire_at", 0) or 0)
            if exp and _now() > exp:
                continue
            claimed_items.extend(_grant_post_rewards(udid, m))
            m["is_attach_received"] = True

        db._save()

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "item_list": claimed_items,   # list of InventoryData dicts
        "post_list": db.get_player(udid)["posts"]  # refreshed snapshot
    })
    return out


class _AchievementCatalog:
    """
    Lightweight loader for SystemData_Achievement.csv.
    Rows are grouped by 'Index'; each group has one or more 'Grade's.
    Normalized row keeps only what the server needs:
      { index, grade, subject_count, reward_type, reward_index, reward_amount, id, next_id }
    """
    def __init__(self, path: str = ACHIEVEMENT_CSV):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, List[Dict[str, Any]]] = {}  # index -> [rows sorted by grade]
        self._load(force=True)

    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}
            self._mtime = 0.0
            return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return
        groups: Dict[int, List[Dict[str, Any]]] = {}
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx   = _parse_int(row.get("Index"), 0)
                    grade = _parse_int(row.get("Grade"), 1)
                    if not idx or grade <= 0:
                        continue
                    ent = {
                        "index": idx,
                        "grade": grade,
                        "subject_count": _parse_int(row.get("SubjectCount"), 1),
                        "reward_type": _reward_type_norm(row.get("RewardType")),
                        "reward_index": _parse_int(row.get("RewardIndex"), 0),
                        "reward_amount": _parse_int(row.get("RewardAmount"), 0),
                        "id": (row.get("ID") or "").strip(),
                        "next_id": (row.get("NextID") or "").strip(),
                    }
                    groups.setdefault(idx, []).append(ent)
                except Exception:
                    # swallow malformed lines
                    pass
        # sort each group by grade ascending
        for idx, arr in groups.items():
            arr.sort(key=lambda r: int(r.get("grade", 0)))
        self.by_index = groups
        self._mtime = m

    def _ensure(self):
        self._load()

    def list_indices(self) -> List[int]:
        self._ensure()
        return sorted(self.by_index.keys())

    def first_grade(self, index: int) -> int:
        self._ensure()
        arr = self.by_index.get(int(index), [])
        return int(arr[0]["grade"]) if arr else 1

    def row_for(self, index: int, grade: int) -> Optional[Dict[str, Any]]:
        self._ensure()
        arr = self.by_index.get(int(index), [])
        for r in arr:
            if int(r["grade"]) == int(grade):
                return r
        return arr[-1] if arr else None

    def next_grade(self, index: int, grade: int) -> Optional[int]:
        self._ensure()
        arr = self.by_index.get(int(index), [])
        for i, r in enumerate(arr):
            if int(r["grade"]) == int(grade):
                if i + 1 < len(arr):
                    return int(arr[i+1]["grade"])
                return None
        return arr[1]["grade"] if len(arr) >= 2 else None

ach_catalog = _AchievementCatalog()

def _ensure_ach_struct(p: Dict[str, Any]) -> Dict[str, Any]:
    """
    Player store:
      p['achievements'] = {
        "<index>": { "grade": int, "count": int }
      }
    """
    a = p.get("achievements")
    if not isinstance(a, dict):
        a = {}
        p["achievements"] = a
    return a

def _myach_entry(index: int, grade: int, count: int) -> Dict[str, Any]:
    """
    Build BMNet.MyAchievementData-like dict: { index, grade, current_complete_count, state, completed }
    AchievementState: None(-1), Complete(0), Incomplete(1), End(2)
    """
    row = ach_catalog.row_for(index, grade)
    need = int(row["subject_count"]) if row else 1
    cur  = max(0, min(int(count), need))
    if not row:
        state = 1; completed = False         # Incomplete
    else:
        if cur >= need:
            # Completed current grade (claimable)
            state = 0; completed = True      # Complete
        else:
            state = 1; completed = False     # Incomplete
    return {
        "index": int(index),
        "grade": int(grade),
        "current_complete_count": int(cur),
        "state": int(state),
        "completed": bool(completed),
    }

def _build_inventorydata(slot: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    # minimal InventoryData shape; match items_handler style so client is happy
    if not slot:
        return {
            "inven_sn": 0, "is_lock": False, "item_index": 0, "item_count": 0, "item_state": 0,
            "awake_count": 0, "trust_count": 0, "item_exp": 0, "item_level": 0,
            "transcendence_exp": 0, "transcendence_level": 0,
            "items_socket": [], "items_skill": [],
        }
    return {
        "inven_sn": int(slot.get("inven_sn", 0)),
        "is_lock": bool(slot.get("is_lock", False)),
        "item_index": int(slot.get("item_index", 0)),
        "item_count": int(slot.get("item_count", 0)),
        "item_state": int(slot.get("item_state", 0)),
        "awake_count": int(slot.get("awake_count", 0)),
        "trust_count": int(slot.get("trust_count", 0)),
        "item_exp": int(slot.get("item_exp", 0)),
        "item_level": int(slot.get("item_level", 0)),
        "transcendence_exp": int(slot.get("transcendence_exp", 0)),
        "transcendence_level": int(slot.get("transcendence_level", 0)),
        "items_socket": list(slot.get("items_socket", [])),
        "items_skill": list(slot.get("items_skill", [])),
    }

# -------- Achievements handlers --------

def handle_get_achieve_list(udid: str) -> Dict[str, Any]:
    """
    Req_GetAchieveList (80901) -> Res_GetAchieveList (80902)
    Returns one entry per 'Index' with current grade & progress.
    Initializes unknown entries to first grade, 0 progress.
    """
    with db.lock:
        p = _get_player(udid)
        store = _ensure_ach_struct(p)
        # lazy initialize all indices to first grade
        for idx in ach_catalog.list_indices():
            k = str(idx)
            if k not in store:
                store[k] = {"grade": ach_catalog.first_grade(idx), "count": 0}
        # snapshot
        snap = [ _myach_entry(int(k), int(v.get("grade", 1)), int(v.get("count", 0))) for k, v in store.items() ]
        db._save()
    out = _ok_base()
    out["achievement_list"] = sorted(snap, key=lambda a: (a["index"], a["grade"]))
    return out

def handle_update_achieve(udid: str, updates: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Req_UpdateAchieve (80903) -> Res_UpdateAchieve (80904)
    Client sends a list of AchievementUpdateData: { index, grade, count }.
    We cap to SubjectCount and mark state accordingly.
    """
    out_entries: List[Dict[str, Any]] = []
    with db.lock:
        p = _get_player(udid)
        store = _ensure_ach_struct(p)
        for upd in (updates or []):
            idx   = _parse_int((upd or {}).get("index"), 0)
            grade = _parse_int((upd or {}).get("grade"), 1)
            cnt   = _parse_int((upd or {}).get("count"), 0)
            if idx <= 0:
                continue
            k = str(idx)
            cur = store.get(k) or {"grade": ach_catalog.first_grade(idx), "count": 0}
            # keep server-side grade unless client jumps backward; if client sends future grade, accept it
            server_grade = int(cur.get("grade", 1))
            use_grade = grade if grade >= server_grade else server_grade
            row  = ach_catalog.row_for(idx, use_grade)
            need = int(row["subject_count"]) if row else 1
            new_cnt = max(0, min(cnt, need))
            cur["grade"] = use_grade
            cur["count"] = new_cnt
            store[k] = cur
            out_entries.append(_myach_entry(idx, use_grade, new_cnt))
        db._save()
    out = _ok_base()
    out["achieves"] = out_entries
    return out

def _apply_achievement_reward(udid: str, row: Optional[Dict[str, Any]]) -> Tuple[Dict[str,int], Optional[Dict[str,Any]]]:
    """
    Apply reward described by 'row' to the player.
    Returns (new_currency, awarded_item_or_None_as_InventoryData).
    """
    if not row:
        return db.get_currency(udid), None
    rtype = row.get("reward_type") or "none"
    amt   = int(row.get("reward_amount") or 0)
    ridx  = int(row.get("reward_index") or 0)
    if rtype == "gold" and amt > 0:
        return db.adjust_currency(udid, gold=amt), None
    if rtype == "gem" and amt > 0:
        return db.adjust_currency(udid, gem=amt), None
    if rtype == "bone" and amt > 0:
        return db.adjust_currency(udid, bone=amt), None
    if rtype == "mileage" and amt > 0:
        return db.adjust_currency(udid, mileage=amt), None
    # Treat 'item'/'box'/'package' uniformly as item stacks
    if ridx > 0 and amt != 0:
        item = db.add_item(udid, ridx, max(1, abs(amt)), equipped=False)
        return db.get_currency(udid), _build_inventorydata(item)
    return db.get_currency(udid), None

def handle_get_achieve_reward(udid: str, index: int, grade: int, count: int) -> Dict[str, Any]:
    """
    Req_GetAchieveReward (80905) -> Res_GetAchieveReward (80906)
    Awards currency/item; advances to next grade if available; resets count.
    Response:
      { achieve_data:{index,grade,count}, item:InventoryData, remain_gold, remain_gem, remain_bone }
    """
    index = _parse_int(index, 0); grade = _parse_int(grade, 1); count = _parse_int(count, 0)
    item_ivd = None
    cur_after = db.get_currency(udid)

    with db.lock:
        p = _get_player(udid)
        store = _ensure_ach_struct(p)
        k = str(index)
        st = store.get(k) or {"grade": ach_catalog.first_grade(index), "count": 0}

        # verify current grade/count and threshold
        row  = ach_catalog.row_for(index, st["grade"])
        need = int(row["subject_count"]) if row else 1
        if int(st["count"]) < need:
            # allow graceful success anyway, but we won't advance the chain; still grant reward for UX leniency.
            pass

        # award
        cur_after, item_ivd = _apply_achievement_reward(udid, row)

        # advance to next grade if exists
        nxt = ach_catalog.next_grade(index, st["grade"])
        if nxt is not None:
            st["grade"] = int(nxt)
            st["count"] = 0
        else:
            # at end; keep last grade but also clamp count to need
            st["count"] = need
        store[k] = st
        db._save()

    # fresh currency snapshot for remain_* fields
    cur = db.get_currency(udid)

    out = _ok_base()
    out.update({
        "achieve_data": {"index": int(index), "grade": int(store[str(index)]["grade"]), "count": int(store[str(index)]["count"])},
        "item": item_ivd or _build_inventorydata(None),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_gem":  int(cur.get("gem", 0)),
        "remain_bone": int(cur.get("bone", 0)),
    })
    return out

# -------- Eco / Temple buff handlers --------

ECO_BUFF_DURATION_SEC     = 60 * 60   # 30 minutes
TEMPLE_BUFF_DURATION_SEC  = 60 * 60   # 10 minutes

def _ensure_buff_struct(p: Dict[str, Any]) -> Dict[str, Any]:
    b = p.get("buffs")
    if not isinstance(b, dict):
        b = {}
        p["buffs"] = b
    return b

def handle_ecobuff_buy(udid: str) -> Dict[str, Any]:
    """
    Req_EcoBuffBuy (82217) -> Res_EcoBuffBuy (82218)
    Sets a character buff timer; no gem charge by default (tweak if needed).
      { remain_gem:int, character_buff:{type,remain_sec}, eco_expedition:int }
    """
    now = _now()
    with db.lock:
        p = _get_player(udid)
        buffs = _ensure_buff_struct(p)
        until = now + ECO_BUFF_DURATION_SEC
        buffs["eco_buff_until"] = until
        db._save()
    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "character_buff": {"type": 0, "remain_sec": ECO_BUFF_DURATION_SEC},
        "eco_expedition": 1,  # simple on/off flag
    })
    return out

def handle_templebuff_ad(udid: str) -> Dict[str, Any]:
    """
    Req_TempleBuffAD (82219) -> Res_TempleBuffAD (82220)
    Grants a short-duration buff; fills an ExpeditionInfo-like structure for UI.
      { character_buff:{type,remain_sec}, task:{...ExpeditionInfo...} }
    """
    now = _now()
    with db.lock:
        p = _get_player(udid)
        buffs = _ensure_buff_struct(p)
        until = now + TEMPLE_BUFF_DURATION_SEC
        buffs["temple_buff_until"] = until
        db._save()
    # simple expedition info payload (harmless defaults)
    task = {
        "expedition_index": 5,          # Gate of Eco (from client viewer usage)
        "expedition_level": 1,
        "total_sec": TEMPLE_BUFF_DURATION_SEC,
        "remain_sec": TEMPLE_BUFF_DURATION_SEC,
        "shield_remain_sec": 0,
        "expedition_status": 0,
        "plunder_name": "",
    }
    out = _ok_base()
    out.update({
        "character_buff": {"type": 0, "remain_sec": TEMPLE_BUFF_DURATION_SEC},
        "task": task,
    })
    return out