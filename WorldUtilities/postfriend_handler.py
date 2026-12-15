# postfriend_handler.py - Friends + Mail (Posts) handlers for BMNet
from typing import Dict, Any, List, Optional
import time
from datetime import datetime, timezone
from WorldUtilities.item_handler import build_inventorydata, item_type_num_for_index, single_stack_reward
from player_db import db
from expansion import books

import os, csv

SCRIPT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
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
def _date(ts):
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _friend_card(p: Dict[str, Any]) -> Dict[str, Any]:
    sn = int(p.get("character_sn", 0))
    return {
        "request_sn": sn,
        "character_sn": sn,
        "character_name": p.get("character_name", "Hero"),
        "character_exp": int(p.get("character_exp", 0)),
        "isLogin": _now() - p.get("last_login", 0) < 300,
        "last_login_date": _date(p.get("last_login", 0)),
        "summon_date": _date(0),
        "guild_name": p.get("guild_name", ""),
        "guild_emblem": int(p.get("guild_emblem", 0)),
    }


def player_by_sn(sn, name=""):
    for key, player in db.data["players"].items():
        serial = int(player.get("character_sn", 0))
        if serial and (serial == int(sn) or (not sn and name and player["character_name"] == name)):
            return key
    return None


def other_character(sn):
    key = player_by_sn(sn)
    if not key:
        return {"error_code": 106}
    player = db.get_player(key)
    card = _friend_card(player)
    card["wear_item"] = [build_inventorydata(i) for i in player["inventory"] if i["item_state"]]
    card["is_login"] = card.pop("isLogin")
    card["error_code"] = 0
    return dict(_ok_base(), character_data=card)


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
        candidates = [u for u in all_ids if u not in excluded and db.get_character_sn_if_any(u)]
        # simple deterministic shuffle by udid
        candidates.sort()
        cards = []
        for u in candidates[:max(1, int(limit))]:
            cards.append(_friend_card(_get_player(u)))

    out = _ok_base()
    # Provide multiple keys (clients differ across builds)
    out["recommend_data"] = cards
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
    out["request_data"] = cards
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
    out["friends_data"] = cards
    out["friends_current_count"] = len(cards)
    out["friend_list"] = cards
    out["friends"] = cards
    return out

def friend_request(udid: str, target_udid: str) -> Dict[str, Any]:
    """
    Req_FriendRequest (80607) -> Res_FriendRequest (80608)
    """
    if not target_udid or target_udid == udid:
        return {"error_code": 704}

    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        other = _ensure_friend_struct(_get_player(target_udid))
        if target_udid not in me["friends"] and target_udid not in me["friend_req_out"]:
            me["friend_req_out"].append(target_udid)
        if udid not in other["friends"] and udid not in other["friend_req_in"]:
            other["friend_req_in"].append(udid)
        db._save()

    return friend_request_list(udid)


def friend_accept(udid: str, from_udid: str, accept=True) -> Dict[str, Any]:
    if not from_udid or from_udid == udid:
        return {"error_code": 706}
    with db.lock:
        me = _ensure_friend_struct(_get_player(udid))
        other = _ensure_friend_struct(_get_player(from_udid))

        # Remove pending in/out
        if from_udid not in me["friend_req_in"]:
            return {"error_code": 706}
        me["friend_req_in"].remove(from_udid)
        if udid in other["friend_req_out"]:
            other["friend_req_out"].remove(udid)

        # Add to friends (both sides)
        if accept and from_udid not in me["friends"]:
            me["friends"].append(from_udid)
        if accept and udid not in other["friends"]:
            other["friends"].append(udid)
        db._save()

        cards = [_friend_card(_get_player(u)) for u in me["friends"]]

    out = _ok_base()
    out["friends_data"] = cards
    out["friends_current_count"] = len(cards)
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
    out["friends_data"] = cards
    out["friends_current_count"] = len(cards)
    out["friend_list"] = cards
    out["friends"] = cards
    return out

def friend_search(udid: str, keyword: str) -> Dict[str, Any]:
    """
    Req_FriendSearch (80613) -> Res_FriendSearch (80614)
    Search playable characters by name (case-insensitive).
    """
    kw = (keyword or "").strip().lower()
    with db.lock:
        hits = []
        for u in db.list_players():
            if u == udid:
                continue
            p = _get_player(u)
            name = p.get("character_name", "") or ""
            if kw and p.get("character_sn") and kw in name.lower():
                hits.append(_friend_card(p))
        # cap to a sane number
        hits = hits[:30]
    out = _ok_base()
    if not hits:
        return {"error_code": 704}
    out["search_data"] = hits[0]
    out["search_list"] = hits
    out["friend_search_list"] = hits
    return out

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

def _post_cards(posts):
    cards = []
    for post in posts:
        expiry = post.get("expire_at", 0)
        if post.get("is_attach_received") or (expiry and expiry <= _now()):
            continue
        item = (post.get("items") or [{}])[0]
        idx = item.get("item_index", 0)
        left = max(0, expiry - _now()) if expiry else 0
        cards.append({
            "post_sn": post["post_sn"], "post_type": post.get("post_type", 204),
            "target_character_name": post.get("title", ""), "quest_index": int(post.get("quest_index", 0)),
            "attach_type": 4 if idx else (2 if post.get("gem") else 3 if post.get("bone") else 1),
            "attach_item_index": idx, "attach_item_type": item_type_num_for_index(idx) if idx else 0,
            "attach_item_count": item.get("item_count") or post.get("gem") or post.get("bone") or post.get("gold", 0),
            "remain_sec": left, "day_count": post.get("day_count", left // 86400),
        })
    return cards


def get_post_list(udid: str) -> Dict[str, Any]:
    """
    Req_PostList (80701) -> Res_PostList (80702)
    """
    _seed_posts_if_empty(udid)
    with db.lock:
        p = _get_player(udid)
        posts = list(_ensure_posts_struct(p))
    out = _ok_base()
    out["post_list"] = _post_cards(posts)
    return out

def _grant_post_rewards(udid: str, post: Dict[str, Any]) -> None:
    """Apply currency and item attachments within the caller's transaction."""
    # currencies
    g = int(post.get("gem", 0));  d = int(post.get("gold", 0))
    bone = int(post.get("bone", 0))
    if g or d or bone:
        db.adjust_currency(udid, gem=g, gold=d, bone=bone)
    # items
    for it in post.get("items", []) or []:
        idx = _as_int(it.get("item_index", 0))
        cnt = _as_int(it.get("item_count", 0))
        if idx > 0 and cnt > 0:
            db.add_item(udid, idx, cnt, equipped=False)

def post_attach_receive(udid: str, post_sn_list: Optional[List[int]]) -> Dict[str, Any]:
    """
    Req_PostAttachReceive (80703) -> Res_PostAttachReceive (80704)
    If post_sn_list is empty/None, claim ALL available attachments.
    """
    with db.lock:
        p = _get_player(udid)
        before = {slot["inven_sn"]: slot["item_count"] for slot in p["inventory"]}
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
                if not bool(m.get("is_attach_received", False)) and (exp == 0 or now < exp):
                    targets.append(m)

        for m in targets:
            if bool(m.get("is_attach_received", False)):
                continue
            exp = int(m.get("expire_at", 0) or 0)
            if exp and _now() >= exp:
                continue
            _grant_post_rewards(udid, m)
            m["is_attach_received"] = True

        # InventoryMgr.AddItems uses the amount added to each stack.
        claimed_items = [dict(slot, get_item_count=added) for slot in p["inventory"]
                         if (added := slot["item_count"] - before.get(slot["inven_sn"], 0)) > 0]
        db._save()

    cur = db.get_currency(udid)
    out = _ok_base()
    out.update({
        "remain_gem": int(cur.get("gem", 0)),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_bone": cur["bone"], "remain_mileage": cur["mileage"],
        "item_list": [build_inventorydata(item) for item in claimed_items],
        "post_list": _post_cards(db.get_player(udid)["posts"])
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
                        "subject": row["Subject"],
                        "subject_index": _parse_int(row.get("SubjectIndex")),
                        "subject_grade": _parse_int(row.get("SubjectGrade")),
                        "daily": row["Type"] == "Daily",
                        "permanent": row["Type"] == "Permanent",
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

    def count_limit(self, index: int) -> int:
        # AchievementSet.AddValue and SetValue cap at the last grade even
        # while a lower grade is waiting to be claimed.
        self._ensure()
        return self.by_index[index][-1]["subject_count"]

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


def _hidden_achievements():
    # AchievementMgr.Init constructs its sets from the IDs sent by the
    # server. Only FriendlyMatch and FriendShipMatchWin require live PvP.
    from QuestsHandlers.encounters import solo
    # AchievementMgr creates its own SubQuest sets for each attempt. An
    # older best count must never complete an objective in a new battle.
    from QuestsHandlers.objectives import subquest_ids
    return (120012, 123610, *subquest_ids()) if solo() else ()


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
    today = _now() // 86400
    previous = p.get("achievement_day")
    if previous is not None and previous < today:
        hidden = _hidden_achievements()
        for key in list(a):
            index = _parse_int(key)
            if index in hidden:
                continue  # Leave imported arena progress untouched in solo.
            row = ach_catalog.row_for(index, 1)
            if row and row["daily"]:
                del a[key]
    if previous is None or previous < today:
        p["achievement_day"] = today
    if books.CONTRACT in ach_catalog.by_index:
        books.weekly(p, today, a)
    return a


def _sync_goals(player, store):
    # Rebuild counters during login and before paying a claim. No fabricated
    # count from a client update may complete one of the solo goals.
    if books.VETERAN not in ach_catalog.by_index:
        return
    for index, count in books.progress(player, _now() // 86400, store).items():
        state = store.setdefault(str(index), {"grade": 1, "count": 0})
        if not state.get("finished"):
            state["count"] = min(count, ach_catalog.count_limit(index))


def _myach_entry(index: int, grade: int, count: int) -> Dict[str, Any]:
    """
    Build BMNet.MyAchievementData-like dict: { index, grade, current_complete_count, state, completed }
    AchievementState: None(-1), Complete(0), Incomplete(1), End(2)
    """
    row = ach_catalog.row_for(index, grade)
    need = int(row["subject_count"]) if row else 1
    cur = max(0, min(int(count), ach_catalog.count_limit(index))) if row else 0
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

def handle_get_achieve_list(udid: str) -> Dict[str, Any]:
    """
    Req_GetAchieveList (80901) -> Res_GetAchieveList (80902)
    Returns one entry per 'Index' with current grade & progress.
    Initializes unknown entries to first grade, 0 progress.
    """
    with db.lock:
        p = _get_player(udid)
        store = _ensure_ach_struct(p)
        _sync_goals(p, store)
        hidden = _hidden_achievements()
        snap = []
        for idx in ach_catalog.list_indices():
            if idx in hidden:
                continue
            k = str(idx)
            if k not in store:
                store[k] = {"grade": ach_catalog.first_grade(idx), "count": 0}
            v = store[k]
            item = _myach_entry(idx, v["grade"], v["count"])
            if v.get("finished"):
                # Achievement.GetState compares the current grade to the
                # last real one. A completed set uses the next grade.
                item.update(state=2, completed=True, grade=v["grade"] + 1)
            snap.append(item)
        db._save()
    out = _ok_base()
    out["achievement_list"] = sorted(snap, key=lambda a: (a["index"], a["grade"]))
    return out

def handle_update_achieve(udid: str, updates: List[Dict[str, Any]], *, server_updates=()) -> Dict[str, Any]:
    """
    Req_UpdateAchieve (80903) -> Res_UpdateAchieve (80904)
    Client sends a list of AchievementUpdateData: { index, grade, count }.
    Merge absolute client counts after verified local events.
    """
    from QuestsHandlers.encounters import solo
    out_entries: List[Dict[str, Any]] = []
    with db.lock:
        p = _get_player(udid)
        store = _ensure_ach_struct(p)
        hidden = _hidden_achievements()
        for position, upd in enumerate(list(server_updates) + list(updates or [])):
            idx   = _parse_int((upd or {}).get("index"), 0)
            grade = _parse_int((upd or {}).get("grade"), 1)
            cnt   = _parse_int((upd or {}).get("count"), 0)
            if idx <= 0 or idx in hidden:
                continue
            if idx in books.GOALS and position >= len(server_updates):
                continue
            k = str(idx)
            cur = store.get(k) or {"grade": ach_catalog.first_grade(idx), "count": 0}
            use_grade = int(cur.get("grade", 1))
            row = ach_catalog.row_for(idx, use_grade)
            if not row or grade != use_grade or cur.get("finished"):
                continue
            if solo() and row["subject"] == "ClearRank" and position >= len(server_updates):
                # AchievementMgr transmits the old count. Only a successful
                # eligible result can establish the rank of this attempt.
                continue
            if solo() and row["subject"] == "DailyComplete":
                # Achievement_DailyComplete counts other visible dailies,
                # including claimed tasks but excluding the tracker itself.
                cnt = sum(1 for key, value in store.items()
                          if int(key) not in hidden
                          and (task := ach_catalog.row_for(int(key), value["grade"]))
                          and task["daily"] and task["subject"] != "DailyComplete"
                          and (value.get("finished") or value["count"] >= task["subject_count"]))
            new_cnt = min(max(int(cur.get("count", 0)), cnt), ach_catalog.count_limit(idx))
            cur["grade"] = use_grade
            cur["count"] = new_cnt
            store[k] = cur
            out_entries.append(_myach_entry(idx, use_grade, new_cnt))
        db._save()
    out = _ok_base()
    out["achieves"] = out_entries
    return out

def handle_get_achieve_reward(udid: str, index: int, grade: int, count: int) -> Dict[str, Any]:
    """
    Req_GetAchieveReward (80905) -> Res_GetAchieveReward (80906)
    Award the current grade and preserve cumulative progress for the next.
    Response:
      { achieve_data:{index,grade,count}, item:InventoryData, remain_gold, remain_gem, remain_bone }
    """
    index = _parse_int(index, 0); grade = _parse_int(grade, 1); count = _parse_int(count, 0)
    if index in _hidden_achievements():
        return {"error_code": 801}
    with db.lock:
        p = _get_player(udid)
        store = _ensure_ach_struct(p)
        if index in books.GOALS:
            _sync_goals(p, store)
        k = str(index)
        st = store.get(k) or {"grade": ach_catalog.first_grade(index), "count": 0}

        # verify current grade/count and threshold
        row  = ach_catalog.row_for(index, st["grade"])
        need = int(row["subject_count"]) if row else 1
        if not row or grade != st["grade"] or int(st["count"]) < need or st.get("finished"):
            return {"error_code": 801}

        kind, amount = row["reward_type"], row["reward_amount"]
        slot = None
        if amount <= 0:
            return {"error_code": 801}
        if kind in ("gold", "gem", "bone", "mileage"):
            db.adjust_currency(udid, **{kind: amount})
        elif kind in ("item", "box", "package") and row["reward_index"] > 0:
            error, slot = single_stack_reward(p, row["reward_index"], amount)
            if error:
                return {"error_code": error}
        else:
            return {"error_code": 801}

        # advance to next grade if exists
        nxt = ach_catalog.next_grade(index, st["grade"])
        if nxt is not None:
            st["grade"] = int(nxt)
            st["count"] = min(st["count"], ach_catalog.count_limit(index))
        else:
            # at end; keep last grade but also clamp count to need
            st["count"] = need
            st["finished"] = True
        store[k] = st
        if row["permanent"]:
            from .daily import challenge_claimed
            challenge_claimed(p)
        db._save()

    # fresh currency snapshot for remain_* fields
    cur = db.get_currency(udid)

    out = _ok_base()
    out.update({
        "achieve_data": {"index": int(index), "grade": st["grade"] + int(bool(st.get("finished"))), "count": int(st["count"])},
        "item": build_inventorydata(slot),
        "remain_gold": int(cur.get("gold", 0)),
        "remain_gem":  int(cur.get("gem", 0)),
        "remain_bone": int(cur.get("bone", 0)),
    })
    return out


def apply_progress(udid, pid, request, response, previous_run):
    """Merge verified local events with the client's absolute progress once."""
    from QuestsHandlers.encounters import solo
    subjects = {80211: "Upgrade", 80403: "QuestSuccess", 80559: "SalvationSuccess",
                82009: "CrackBattleStart", 82205: "EndExpedition", 82605: "PlunderStart",
                82609: "PlunderSuccess", 85103: "FriendlyMatch"}
    if solo():
        subjects.update({82710: "QuestSuccess", 82814: "QuestSuccess"})
    updates = request.get("achieve_update_datas") if "achieve_update_datas" in response else []
    goals = books.VETERAN in ach_catalog.by_index
    goal_event = goals and (pid in (82015, 83105) or "remain_exp" in response)
    if pid not in subjects and not updates and not goal_event:
        return
    player = db.get_player(udid)
    store = _ensure_ach_struct(player)
    counters = books.progress(player, _now() // 86400, store, pid, request, response) if goals else {}
    events = {subjects.get(pid)}
    if solo() and pid in (80403, 82710, 82814):
        if response.get("quest_index") == 20000:  # Prologue only grants ClearQuest.
            events.clear()
        elif response.get("clear_rank") == 1:
            events.add("ClearRank")
    if pid == 82205 and response["task"]["expedition_index"] not in (185010, 185020, 185030):
        # WebController.82206 counts only Quarry, Catacomb and Smelter.
        events.clear()
    if pid in (82009, 82605) and previous_run is player.get("battle"):
        events.clear()
    if pid == 85103:
        if int(request["match_type"]) != 1:
            events.clear()
        elif request["is_win"]:
            events.add("FriendShipMatchWin")
    changes = {}
    hidden = _hidden_achievements()
    for idx in ach_catalog.list_indices():
        if idx in hidden:
            continue
        state = store.get(str(idx), {"grade": 1, "count": 0})
        if state.get("finished"):
            continue
        grade = int(state["grade"])
        row = ach_catalog.row_for(idx, grade)
        subject = row["subject"]
        amount = state["count"]
        if idx in counters:
            amount = counters[idx]
        elif subject == "Upgrade" and pid == 80211:
            # WebController.80212 counts stones spent, including batch upgrades.
            amount += sum(int(s["item_count"]) for s in request["ugr_stone"])
        elif subject in events:
            amount += 1
        elif subject == "ClearQuest" and pid == 80403:
            if (row["subject_index"], row["subject_grade"]) == (response["quest_index"], response["quest_level"]):
                amount = 1
        elif subject == "LevelUp":
            from bisect import bisect_right
            from player_db import _level_starts
            amount = bisect_right(_level_starts(), player["character_exp"])
        if amount > state["count"]:
            changes[idx] = dict(index=idx, grade=grade, count=amount)
    # An absolute count received from Android can already include this action.
    # Process the local count first. The merge takes max for the same index.
    if changes or updates:
        merged = handle_update_achieve(udid, updates, server_updates=changes.values())
        if "achieve_update_datas" in response:
            response["achieve_update_datas"] = list({entry["index"]: entry for entry in merged["achieves"]}.values())
