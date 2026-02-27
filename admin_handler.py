# admin_handler.py — Standalone or blueprint Admin UI (no f-strings in templates)
from __future__ import annotations
from typing import Dict, Any, Iterable, List, Optional, Tuple
import time

from flask import Blueprint, request, redirect, url_for, render_template_string, Flask, make_response as _mk_resp

from player_db import (
    db,  # JSON DB with RLock and atomic save
    inventory_default_slot_count,
    inventory_slot_normalize,
)
from QuestsHandlers.quests_handler import (
    quests,  # CSV-backed quest catalog
    handle_get_my_quest_list,
)

__all__ = [
    # Blueprint UI
    "adminui", "attach_admin_ui",
    # JSON helpers used by ire_server.py
    "admin_player_snapshot", "admin_set_quest_flag", "admin_set_quest_flag_bulk",
    "admin_set_active_quest",
    "admin_clear_active_quest", "admin_set_tutorial", "admin_set_currency",
    "admin_adjust_currency", "admin_add_item", "admin_add_items_bulk", "admin_remove_item",
    "admin_set_name_and_weapon", "admin_repair_quest_keys",
]

# Blueprint (can be registered on an existing Flask app)
adminui = Blueprint("adminui", __name__, url_prefix="/adminui")


def _adminui_check_auth():
    """Enforce admin token on every /adminui/* request (constant-time check)."""
    import os, secrets as _secrets
    token = os.environ.get("IRE_ADMIN_TOKEN", "")
    if not token:
        r = _mk_resp('Admin UI disabled: set IRE_ADMIN_TOKEN to enable.', 503)
        r.headers["Content-Type"] = "text/plain; charset=utf-8"
        return r
    provided = (request.headers.get("X-Admin-Token")
                or request.values.get("token")
                or "")
    if not _secrets.compare_digest(provided, token):
        r = _mk_resp("Unauthorized", 401)
        r.headers["Content-Type"] = "text/plain; charset=utf-8"
        r.headers["WWW-Authenticate"] = 'Bearer realm="IreAdmin"'
        return r
    return None


adminui.before_request(_adminui_check_auth)

# --------------------------- helpers ---------------------------
def _quest_options() -> List[Dict[str, Any]]:
    """Build a sorted dropdown list of quests from SystemData_Quest.csv."""
    opts: List[Dict[str, Any]] = []
    for (idx, lv), row in quests.by_key.items():
        opts.append({
            "index": int(idx),
            "level": int(lv),
            "name": str(row.get("name", "")),
            "type": str(row.get("quest_type", "")),
            "act": int(row.get("act", 0)),
        })
    # Human-friendly order: Act, Index, Level
    opts.sort(key=lambda e: (e["act"], e["index"], e["level"]))
    return opts

def _star_to_rank(star: int) -> int:
    """
    Keep legacy star→rank mapping for compatibility with older tools/forms:
      3★ → rank 2
      2★ → rank 3
      1★ → rank 4
      other / 0★ → rank 0
    """
    s = int(star)
    return 2 if s >= 3 else 3 if s == 2 else 4 if s == 1 else 0

def _normalize_quests(p: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure the modern quests block exists and has dicts for all maps."""
    q = p.get("quests")
    if not isinstance(q, dict):
        q = {"active": None, "cleared_map": {}, "best_rank": {}, "try_count": {}, "clear_count": {}, "fail_count": {}}
        p["quests"] = q
    if "cleared_map" not in q or not isinstance(q["cleared_map"], dict):
        q["cleared_map"] = {}
    if "best_rank" not in q or not isinstance(q["best_rank"], dict):
        q["best_rank"] = {}
    for k in ("try_count", "clear_count", "fail_count"):
        if k not in q or not isinstance(q[k], dict):
            q[k] = {}
    return q

def _snap_player(udid: str) -> Dict[str, Any]:
    p = db.get_player(udid)
    q = _normalize_quests(p)
    cur = p.get("currency", {})
    slot_cap = inventory_slot_normalize(p.get("inven_index", inventory_default_slot_count()))
    # Expand a compact view for UI
    return {
        "udid": p.get("udid", udid),
        "character_sn": p.get("character_sn", 0),
        "character_name": p.get("character_name", ""),
        "weapon_item_type": p.get("weapon_item_type", 0),
        "device_type": p.get("device_type", 0),
        "currency": cur,
        "quests": {
            "active": q.get("active"),
            "cleared_map_len": len(q.get("cleared_map", {})),
            "best_rank": q.get("best_rank", {}),
        },
        "tutorial": p.get("tutorial", {}),
        "inventory": list(p.get("inventory") or []),
        "inventory_slots": int(slot_cap),
        "next_inven_sn": int(p.get("next_inven_sn", 0) or 0),
    }

def _snap_player_detailed(udid: str) -> Dict[str, Any]:
    """Richer snapshot for JSON admin API (used by /admin/snapshot)."""
    p = db.get_player(udid)
    q = _normalize_quests(p)
    slot_cap = inventory_slot_normalize(p.get("inven_index", inventory_default_slot_count()))
    return {
        "udid": p.get("udid", udid),
        "character_sn": int(p.get("character_sn", 0)),
        "character_name": p.get("character_name", "Hero"),
        "weapon_item_type": int(p.get("weapon_item_type", 0)),
        "device_type": int(p.get("device_type", 0)),
        "currency": {
            "gem": int(p.get("currency", {}).get("gem", 0)),
            "gold": int(p.get("currency", {}).get("gold", 0)),
            "bone": int(p.get("currency", {}).get("bone", 0)),
            "mileage": int(p.get("currency", {}).get("mileage", 0)),
        },
        "quests": {
            "active": q.get("active"),
            "cleared_map": dict(q.get("cleared_map", {})),
            "best_rank": dict(q.get("best_rank", {})),
            "try_count": dict(q.get("try_count", {})),
            "clear_count": dict(q.get("clear_count", {})),
            "fail_count": dict(q.get("fail_count", {})),
        },
        "tutorial": dict(p.get("tutorial", {})),
        "inventory": list(p.get("inventory") or []),
        "inventory_slots": int(slot_cap),
        "next_inven_sn": int(p.get("next_inven_sn", 0) or 0),
    }

def _parse_int_or_none(v: Optional[str]) -> Optional[int]:
    if v in (None, ""):
        return None
    try:
        return int(v)
    except Exception:
        return None


def _coerce_rank(rank_val, star_val) -> Optional[int]:
    rank_i = _parse_int_or_none(rank_val)
    if rank_i is not None:
        return int(rank_i)
    star_i = _parse_int_or_none(star_val)
    if star_i is None:
        return None
    return _star_to_rank(int(star_i))

def _pick_fix_index_level(qobj: Dict[str, Any]) -> Tuple[Optional[int], Optional[int]]:
    """Heuristic: prefer active quest; else choose the most recent from try_count."""
    act = qobj.get("active") or {}
    if isinstance(act, dict):
        try:
            ai = int(act.get("quest_index") or 0); al = int(act.get("quest_level") or 1)
        except Exception:
            ai, al = 0, 1
        if ai > 0:
            return ai, al
    tc = qobj.get("try_count") or {}
    cand: List[Tuple[int, int]] = []
    for k in tc.keys():
        ks = str(k)
        if ":" in ks:
            a, b = ks.split(":", 1)
            try:
                cand.append((int(a), int(b)))
            except Exception:
                pass
    if cand:
        cand.sort()
        return cand[-1]
    return None, None

def _repair_zero_keys_in_place(q: Dict[str, Any]) -> bool:
    """
    Repair the common '0:level' keys by remapping to a plausible quest (active or last tried).
    Returns True if any change was made.
    """
    changed = False
    fi, fl = _pick_fix_index_level(q)
    if not fi or fi <= 0:
        return False

    for map_name in ("cleared_map", "try_count", "clear_count", "fail_count"):
        m = q.get(map_name)
        if not isinstance(m, dict):
            continue
        for k in list(m.keys()):
            ks = str(k)
            if ks.startswith("0:"):
                _, lv_s = ks.split(":", 1)
                new_k = f"{int(fi)}:{int(fl) if lv_s.strip()=='' else int(lv_s)}"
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
        for lv_s, rnk in list(lvlmap.items()):
            try:
                dst[str(int(lv_s))] = int(rnk)
            except Exception:
                pass
        changed = True

    return changed


def _parse_quest_key_token(token: str) -> Optional[Tuple[int, int]]:
    raw = (token or "").strip()
    if not raw:
        return None
    sep = ":"
    if sep not in raw:
        # Allow whitespace-separated "index level" entries
        parts = raw.split()
        if len(parts) == 2 and ":" not in parts[0]:
            raw = f"{parts[0]}:{parts[1]}"
    if sep not in raw:
        # Try fallback separators commonly used in spreadsheets
        for alt in ("/", "-", "|"):
            if alt in raw:
                raw = raw.replace(alt, sep, 1)
                break
    if sep not in raw:
        # If it's just an index, default level to 1
        if raw.isdigit():
            raw = f"{raw}:1"
        else:
            return None
    left, right = raw.split(sep, 1)
    try:
        idx = int(float(left.strip() or 0))
        lv = int(float(right.strip() or 1))
    except Exception:
        return None
    if idx <= 0:
        return None
    if lv <= 0:
        lv = 1
    return idx, lv


def _parse_quest_key_list(text: Optional[str]) -> List[Tuple[int, int]]:
    """
    Parse a free-form list of quest keys with support for ranges.
    Accepted examples:
      - "20001:1 20002:1, 20003:1"
      - "20001:1-20060:1"            (range, same level)
      - "20001-20060:1"              (range, level taken from the side that has it)
      - "20001-20060"                (range, default level 1)
      - Also accepts newlines/commas/semicolons as separators.
    """
    if not text:
        return []
    buf = str(text).replace("\r", " ")
    for ch in ("\n", ",", ";"):
        buf = buf.replace(ch, " ")
    # Normalize spaces around '-' so "a:b - c:d" becomes "a:b-c:d"
    buf = buf.replace(" - ", "-").replace(" -", "-").replace("- ", "-")

    tokens = buf.split()
    out: List[Tuple[int, int]] = []

    for token in tokens:
        tok = token.strip()
        if not tok:
            continue

        # Range form?
        if "-" in tok and not tok.startswith("-"):
            left_s, right_s = tok.split("-", 1)
            left_pair = _parse_quest_key_token(left_s)
            right_pair = _parse_quest_key_token(right_s)
            if left_pair and right_pair:
                li, ll = left_pair
                ri, rl = right_pair
                start = min(li, ri)
                end = max(li, ri)

                # Choose level:
                # - If both sides specify a level and they match, use it.
                # - If they differ, prefer the left side's level.
                # - If only one side has a level, use that.
                # - Else default to 1.
                if ll == rl:
                    level = ll
                elif ll and rl and ll != rl:
                    level = ll
                elif ll and not rl:
                    level = ll
                elif rl and not ll:
                    level = rl
                else:
                    level = 1

                for i in range(start, end + 1):
                    out.append((i, int(level)))
                continue  # handled
            # If we couldn't parse as a range, fall through to single-key parse.

        single = _parse_quest_key_token(tok)
        if single:
            out.append(single)

    return out


def _parse_item_list(text: Optional[str]) -> List[Tuple[int, int]]:
    """Parse a loose list of item indices with optional counts or ranges."""

    def _item_pairs_from_token(token: str) -> List[Tuple[int, int]]:
        tok = (token or "").strip()
        if not tok:
            return []

        # Support simple ranges like "30001-30010" (inclusive).
        if "-" in tok and not tok.startswith("-"):
            left_s, right_s = tok.split("-", 1)
            left_i = _parse_int_or_none(left_s.strip())
            right_i = _parse_int_or_none(right_s.strip())
            if left_i is not None and right_i is not None and left_i and right_i:
                step = 1 if right_i >= left_i else -1
                return [(i, 1) for i in range(int(left_i), int(right_i) + step, step)]

        # Accept separators for count (x, *, :, /, |).
        for sep in ("x", "X", "*", ":", "/", "|"):
            if sep in tok:
                left_s, right_s = tok.split(sep, 1)
                idx = _parse_int_or_none(left_s.strip())
                cnt = _parse_int_or_none(right_s.strip())
                if idx is None or int(idx) <= 0:
                    return []
                if cnt is None or int(cnt) <= 0:
                    cnt = 1
                return [(int(idx), int(cnt))]

        idx = _parse_int_or_none(tok)
        if idx is None or int(idx) <= 0:
            return []
        return [(int(idx), 1)]

    if not text:
        return []

    buf = str(text).replace("\r", " ")
    for ch in ("\n", ",", ";"):
        buf = buf.replace(ch, " ")

    out: List[Tuple[int, int]] = []
    for token in buf.split():
        out.extend(_item_pairs_from_token(token))
    return out


def _apply_quest_flag_inplace(q: Dict[str, Any], idx: int, lv: int, *,
                              clear: bool,
                              rank: Optional[int],
                              tries: Optional[int],
                              clears: Optional[int],
                              fails: Optional[int]) -> bool:
    key = f"{idx}:{lv}"
    changed = False

    if clear:
        if not q["cleared_map"].get(key):
            changed = True
        q["cleared_map"][key] = True
        if rank is not None:
            if rank > 0:
                br = q["best_rank"].setdefault(str(idx), {})
                prev = int(br.get(str(lv), 0) or 0)
                if prev == 0 or rank < prev or prev != rank:
                    br[str(lv)] = int(rank)
                    changed = True
            else:
                br = q["best_rank"].get(str(idx))
                if isinstance(br, dict) and br.pop(str(lv), None) is not None:
                    changed = True
                    if not br:
                        q["best_rank"].pop(str(idx), None)
        if clears is not None:
            prev = q["clear_count"].get(key)
            val = int(clears)
            if prev != val:
                q["clear_count"][key] = val
                changed = True
    else:
        if q["cleared_map"].pop(key, None) is not None:
            changed = True
        br = q["best_rank"].get(str(idx))
        if isinstance(br, dict) and str(lv) in br:
            del br[str(lv)]
            changed = True
            if not br:
                q["best_rank"].pop(str(idx), None)
        if q["clear_count"].pop(key, None) is not None:
            changed = True

    if tries is not None:
        val = int(tries)
        prev = q["try_count"].get(key)
        if prev != val:
            q["try_count"][key] = val
            changed = True

    if fails is not None:
        val = int(fails)
        prev = q["fail_count"].get(key)
        if prev != val:
            q["fail_count"][key] = val
            changed = True

    return changed


def _quests_payload(udid: str, snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if snapshot is None:
        quests_block = _snap_player_detailed(udid)["quests"]
    else:
        quests_block = dict(snapshot.get("quests", {}))
    try:
        quest_resp = handle_get_my_quest_list(udid)
    except Exception:
        quest_resp = {}
    return {
        "quests": quests_block,
        "quest_info": list(quest_resp.get("quest_info", [])),
        "quest_list": list(quest_resp.get("quest_list", [])),
    }

# --------------------------- page templates (no {% extends %}) ---------------------------
_TPL_DASH = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>Admin UI</title>
  <style>
    body{font-family:system-ui,Arial,sans-serif;margin:20px;line-height:1.45}
    header{margin-bottom:18px}
    .card{border:1px solid #ddd;border-radius:10px;padding:14px;min-width:360px;max-width:640px}
    h2{margin:0 0 10px 0;font-size:18px}
    label{display:block;margin:6px 0 2px 0}
    select{width:100%;padding:6px;border:1px solid #ccc;border-radius:6px}
    .btn{padding:7px 10px;border:1px solid #888;border-radius:6px;background:#fafafa;cursor:pointer}
    .btn-primary{border-color:#2266dd;background:#2a72ee;color:#fff}
    .muted{color:#666;font-size:12px}
  </style>
</head>
<body>
<header>
  <h1>Admin UI</h1>
  <div class="muted">{{ message }}</div>
</header>

<div class="card">
  <h2>Select Player</h2>
  <form method="get" action="{{ url_for('adminui.player_page') }}">
    <label for="udid">UDID</label>
    <select id="udid" name="udid">
      {% for u in udids %}
      <option value="{{ u }}" {% if u==last %}selected{% endif %}>{{ u }}</option>
      {% endfor %}
    </select>
    <div style="margin-top:10px">
      <button class="btn btn-primary" type="submit">Open Player</button>
    </div>
  </form>
</div>

</body>
</html>
"""

_TPL_PLAYER = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>Admin UI — {{ snap.udid }}</title>
  <style>
    body{font-family:system-ui,Arial,sans-serif;margin:20px;line-height:1.45}
    header{margin-bottom:18px}
    .row{display:flex;gap:20px;flex-wrap:wrap}
    .card{border:1px solid #ddd;border-radius:10px;padding:14px;min-width:360px;flex:1}
    h2{margin:0 0 10px 0;font-size:18px}
    label{display:block;margin:6px 0 2px 0}
    input[type=text],input[type=number],select,textarea{width:100%;padding:6px;border:1px solid #ccc;border-radius:6px;font-family:inherit}
    textarea{min-height:80px;resize:vertical}
    table{border-collapse:collapse;width:100%;margin-top:8px}
    th,td{border:1px solid #eee;padding:6px;text-align:left;font-size:13px}
    .btn{padding:7px 10px;border:1px solid #888;border-radius:6px;background:#fafafa;cursor:pointer}
    .btn-primary{border-color:#2266dd;background:#2a72ee;color:#fff}
    .btn-danger{border-color:#c33;background:#e44;color:#fff}
    .muted{color:#666;font-size:12px}
    .grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
    .mt{margin-top:10px}
    .note{font-size:12px;color:#555;margin-top:6px}
  </style>
</head>
<body>
<header>
  <h1>Admin UI — {{ snap.udid }}</h1>
  <div class="muted">{{ message }}</div>
</header>

<div class="row">
  <div class="card">
    <h2>Identity</h2>
    <form method="post" action="{{ url_for('adminui.set_name_weapon') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <label>Character Name</label>
      <input type="text" name="character_name" value="{{ snap.character_name }}"/>
      <div class="grid">
        <div>
          <label>Weapon Item Type</label>
          <select name="weapon_item_type">
            {% for k,v in [(0,'Gauntlet'),(1,'Blade'),(2,'Lance'),(3,'Dual')] %}
              <option value="{{k}}" {% if snap.weapon_item_type==k %}selected{% endif %}>{{v}}</option>
            {% endfor %}
          </select>
        </div>
        <div>
          <label>Device Type</label>
          <input type="number" name="device_type" value="{{ snap.device_type }}"/>
        </div>
      </div>
      <div class="mt"><button class="btn btn-primary" type="submit">Save Identity</button></div>
    </form>
    <div class="muted mt">SN: {{ snap.character_sn }}</div>
  </div>

  <div class="card">
    <h2>Currency</h2>
    <form method="post" action="{{ url_for('adminui.currency_set') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <div class="grid">
        <div><label>Gem</label><input type="number" name="gem" value="{{ snap.currency.gem or 0 }}"/></div>
        <div><label>Gold</label><input type="number" name="gold" value="{{ snap.currency.gold or 0 }}"/></div>
        <div><label>Bone</label><input type="number" name="bone" value="{{ snap.currency.bone or 0 }}"/></div>
        <div><label>Mileage</label><input type="number" name="mileage" value="{{ snap.currency.mileage or 0 }}"/></div>
      </div>
      <div class="mt"><button class="btn btn-primary" type="submit">Set Currency</button></div>
    </form>
    <form class="mt" method="post" action="{{ url_for('adminui.currency_adjust') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <div class="grid">
        <div><label>+Gem</label><input type="number" name="gem" value="0"/></div>
        <div><label>+Gold</label><input type="number" name="gold" value="0"/></div>
        <div><label>+Bone</label><input type="number" name="bone" value="0"/></div>
        <div><label>+Mileage</label><input type="number" name="mileage" value="0"/></div>
      </div>
      <div class="mt"><button class="btn" type="submit">Adjust</button></div>
    </form>
  </div>
</div>

<div class="row">
  <div class="card">
    <h2>Quests — Pick from CSV</h2>
    <form method="post" action="{{ url_for('adminui.quest_flag') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <label>Quest (Index:Level)</label>
      <select name="quest_key" id="quest_key">
        {% for q in quest_options %}
          <option value="{{ q.index }}:{{ q.level }}">{{ q.act }} — {{ q.index }}:{{ q.level }}  [{{ q.type }}]  {{ q.name }}</option>
        {% endfor %}
      </select>
      <div class="grid">
        <div>
          <label>Clear?</label>
          <select name="clear"><option value="1">Yes</option><option value="0">No</option></select>
        </div>
        <div>
          <label>Rank (client's byte)<span class="note">(0=none, 2≈3★, 3≈2★, 4≈1★)</span></label>
          <select name="rank">
            <option value="0">0</option>
            <option value="2" selected>2</option>
            <option value="3">3</option>
            <option value="4">4</option>
          </select>
        </div>
      </div>
      <div class="grid">
        <div><label>Tries</label><input type="number" name="tries" value=""/></div>
        <div><label>Clears</label><input type="number" name="clears" value=""/></div>
        <div><label>Fails</label><input type="number" name="fails" value=""/></div>
      </div>
      <div class="mt"><button class="btn btn-primary" type="submit">Apply Quest Flag</button></div>
    </form>

    <form class="mt" method="post" action="{{ url_for('adminui.quest_active') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <label>Set Active Quest</label>
      <select name="quest_key">
        {% for q in quest_options %}
          <option value="{{ q.index }}:{{ q.level }}">{{ q.act }} — {{ q.index }}:{{ q.level }}  [{{ q.type }}]  {{ q.name }}</option>
        {% endfor %}
      </select>
      <div class="mt">
        <button class="btn" type="submit">Set Active</button>
        <a class="btn" href="{{ url_for('adminui.quest_active_clear', udid=snap.udid) }}">Clear Active</a>
      </div>
    </form>

    <hr class="mt"/>

    <h2>Quests — Manual add</h2>
    <form method="post" action="{{ url_for('adminui.quest_manual') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <div class="grid">
        <div><label>Index</label><input type="number" name="index" required/></div>
        <div><label>Level</label><input type="number" name="level" value="1" required/></div>
      </div>
      <div class="grid">
        <div>
          <label>Clear?</label>
          <select name="clear"><option value="1">Yes</option><option value="0">No</option></select>
        </div>
        <div>
          <label>Rank (client's byte)<span class="note">(0=none, 2≈3★, 3≈2★, 4≈1★)</span></label>
          <select name="rank">
            <option value="0">0</option>
            <option value="2" selected>2</option>
            <option value="3">3</option>
            <option value="4">4</option>
          </select>
        </div>
      </div>
      <div class="grid">
        <div><label>Tries</label><input type="number" name="tries" value=""/></div>
        <div><label>Clears</label><input type="number" name="clears" value=""/></div>
        <div><label>Fails</label><input type="number" name="fails" value=""/></div>
      </div>
      <div class="mt"><button class="btn" type="submit">Apply Manual Flag</button></div>
    </form>

    <hr class="mt"/>

    <h2>Quests — Bulk update</h2>
    <form method="post" action="{{ url_for('adminui.quest_flag_bulk') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <label>Quest Keys<span class="note">(index:level; sep by commas/spaces/newlines; ranges like 20001:1-20060:1)</span></label>
      <textarea name="quest_keys" placeholder="20000:1 20000:2 or 20001:1-20060:1"></textarea>
      <div class="grid">
        <div>
          <label>Clear?</label>
          <select name="clear">
            <option value="1">Yes</option>
            <option value="0">No (remove)</option>
          </select>
        </div>
        <div>
          <label>Rank<span class="note">(client byte; blank keeps current)</span></label>
          <select name="rank">
            <option value="">(leave)</option>
            <option value="2">2 (≈3★)</option>
            <option value="3">3 (≈2★)</option>
            <option value="4">4 (≈1★)</option>
            <option value="0">0</option>
          </select>
        </div>
      </div>
      <div class="grid">
        <div><label>Tries</label><input type="number" name="tries" value=""/></div>
        <div><label>Clears</label><input type="number" name="clears" value=""/></div>
        <div><label>Fails</label><input type="number" name="fails" value=""/></div>
      </div>
      <div class="mt"><button class="btn" type="submit">Apply to All</button></div>
    </form>
  </div>

  <div class="card">
    <h2>Tutorial</h2>
    <form method="post" action="{{ url_for('adminui.tutorial_set') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <div class="grid">
        <div>
          <label>Skipped</label>
          <select name="skipped">
            <option value="">(leave)</option>
            <option value="1">True</option>
            <option value="0">False</option>
          </select>
        </div>
        <div>
          <label>Completed</label>
          <select name="completed">
            <option value="">(leave)</option>
            <option value="1">True</option>
            <option value="0">False</option>
          </select>
        </div>
      </div>
      <label>Index</label>
      <input type="number" name="index" value=""/>
      <div class="mt"><button class="btn btn-primary" type="submit">Save Tutorial</button></div>
    </form>
  </div>
</div>

<div class="row">
  <div class="card">
    <h2>Inventory</h2>
    <form method="post" action="{{ url_for('adminui.inventory_add') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <div class="grid">
        <div><label>Item Index</label><input type="number" name="item_index" required/></div>
        <div><label>Count</label><input type="number" name="count" value="1"/></div>
      </div>
      <label><input type="checkbox" name="equipped" value="1"/> Equip immediately</label>
      <div class="mt"><button class="btn btn-primary" type="submit">Add Item</button></div>
    </form>
    <form class="mt" method="post" action="{{ url_for('adminui.inventory_add_bulk') }}">
      <input type="hidden" name="udid" value="{{ snap.udid }}"/>
      <label>Item IDs<span class="note">(commas/spaces/newlines; optional counts like 30001x5; ranges 30001-30010)</span></label>
      <textarea name="items" placeholder="30001,30002,30003"></textarea>
      <div class="mt"><button class="btn" type="submit">Add Items</button></div>
    </form>

    <div class="muted mt">Slots: {{ snap.inventory_slots }} &nbsp;•&nbsp; Next SN: {{ snap.next_inven_sn }}</div>

    <table>
      <thead><tr><th>SN</th><th>Index</th><th>Count</th><th>State</th><th></th></tr></thead>
      <tbody>
        {% for s in snap.inventory %}
        <tr>
          <td>{{ s.inven_sn }}</td>
          <td>{{ s.item_index }}</td>
          <td>{{ s.item_count }}</td>
          <td>{{ s.item_state }}</td>
          <td>
            <form method="post" action="{{ url_for('adminui.inventory_remove') }}">
              <input type="hidden" name="udid" value="{{ snap.udid }}"/>
              <input type="hidden" name="item_index" value="{{ s.item_index }}"/>
              <input type="hidden" name="count" value="1"/>
              <button class="btn btn-danger" type="submit">-1</button>
            </form>
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>

<div class="mt">
  <a class="btn" href="{{ url_for('adminui.dashboard') }}">← Back to Dashboard</a>
</div>
</body>
</html>
"""

# --------------------------- routes ---------------------------
@adminui.get("/")
def dashboard():
    udids = db.list_players()
    last = request.args.get("udid") or (udids[0] if udids else "")
    return render_template_string(_TPL_DASH, udids=udids, last=last, message=request.args.get("m",""))

@adminui.get("/player")
def player_page():
    udid = request.args.get("udid","no-udid")
    snap = _snap_player(udid)
    qopts = _quest_options()
    return render_template_string(_TPL_PLAYER, snap=snap, quest_options=qopts, message=request.args.get("m",""))

# ---- identity
@adminui.post("/set_name_weapon")
def set_name_weapon():
    udid = request.form.get("udid") or "no-udid"
    name = request.form.get("character_name","")
    wtype = int(request.form.get("weapon_item_type") or 0)
    dtype = request.form.get("device_type")
    dtype = int(dtype) if dtype not in (None,"") else None
    admin_set_name_and_weapon(udid, name, wtype, dtype)
    return redirect(url_for("adminui.player_page", udid=udid, m="Saved identity"))

# ---- currency
@adminui.post("/currency/set")
def currency_set():
    udid = request.form.get("udid") or "no-udid"
    gem = request.form.get("gem"); gold = request.form.get("gold")
    bone = request.form.get("bone"); mileage = request.form.get("mileage")
    admin_set_currency(
        udid,
        gem=int(gem) if gem not in (None,"") else None,
        gold=int(gold) if gold not in (None,"") else None,
        bone=int(bone) if bone not in (None,"") else None,
        mileage=int(mileage) if mileage not in (None,"") else None,
    )
    return redirect(url_for("adminui.player_page", udid=udid, m="Currency set"))

@adminui.post("/currency/adjust")
def currency_adjust():
    udid = request.form.get("udid") or "no-udid"
    gem = int(request.form.get("gem") or 0)
    gold = int(request.form.get("gold") or 0)
    bone = int(request.form.get("bone") or 0)
    mileage = int(request.form.get("mileage") or 0)
    admin_adjust_currency(udid, gem=gem, gold=gold, bone=bone, mileage=mileage)
    return redirect(url_for("adminui.player_page", udid=udid, m="Currency adjusted"))

# ---- inventory
@adminui.post("/inventory/add")
def inventory_add():
    udid = request.form.get("udid") or "no-udid"
    idx = int(request.form.get("item_index") or 0)
    cnt = int(request.form.get("count") or 1)
    eq  = bool(int(request.form.get("equipped") or 0))
    resp = admin_add_item(udid, idx, cnt, equipped=eq)
    slot = resp.get("added") or {}
    if slot:
        msg = f"Added {slot.get('item_index', idx)} x{cnt}"
    else:
        msg = "Item not added"
    return redirect(url_for("adminui.player_page", udid=udid, m=msg))

@adminui.post("/inventory/add_bulk")
def inventory_add_bulk():
    udid = request.form.get("udid") or "no-udid"
    entries = _parse_item_list(request.form.get("items"))
    if not entries:
        return redirect(url_for("adminui.player_page", udid=udid, m="No items parsed"))
    resp = admin_add_items_bulk(udid, entries)
    if not resp.get("ok"):
        msg = resp.get("error", "Bulk add failed")
    else:
        updated = int(resp.get("succeeded", 0) or 0)
        requested = int(resp.get("requested", len(entries)) or len(entries))
        total = int(resp.get("total_count", sum(cnt for _, cnt in entries)) or 0)
        if updated:
            msg = f"Added {total} items ({updated}/{requested} entries)"
        else:
            msg = "No items added"
    return redirect(url_for("adminui.player_page", udid=udid, m=msg))

@adminui.post("/inventory/remove")
def inventory_remove():
    udid = request.form.get("udid") or "no-udid"
    idx = int(request.form.get("item_index") or 0)
    cnt = int(request.form.get("count") or 1)
    resp = admin_remove_item(udid, idx, cnt)
    removed = resp.get("removed") or {}
    if removed:
        remaining = int(removed.get("item_count", 0) or 0)
        msg = f"Removed {removed.get('item_index', idx)} (remaining {remaining})"
    else:
        msg = "Item not found"
    return redirect(url_for("adminui.player_page", udid=udid, m=msg))

# ---- quests (from dropdown)
@adminui.post("/quest/flag")
def quest_flag():
    udid = request.form.get("udid") or "no-udid"
    qkey = request.form.get("quest_key") or "0:1"
    idx_s, lv_s = qkey.split(":")
    idx = int(idx_s); lv = int(lv_s)
    return _apply_quest_flag(udid, idx, lv,
                             clear=request.form.get("clear"),
                             rank=request.form.get("rank"),
                             star=request.form.get("star"),   # legacy compatibility (not in template anymore)
                             tries=request.form.get("tries"),
                             clears=request.form.get("clears"),
                             fails=request.form.get("fails"))

# ---- quests (manual add)
@adminui.post("/quest/manual")
def quest_manual():
    udid = request.form.get("udid") or "no-udid"
    idx = int(request.form.get("index") or 0)
    lv  = int(request.form.get("level") or 1)
    return _apply_quest_flag(udid, idx, lv,
                             clear=request.form.get("clear"),
                             rank=request.form.get("rank"),
                             star=request.form.get("star"),   # legacy compatibility
                             tries=request.form.get("tries"),
                             clears=request.form.get("clears"),
                             fails=request.form.get("fails"))


@adminui.post("/quest/flag_bulk")
def quest_flag_bulk():
    udid = request.form.get("udid") or "no-udid"
    keys = _parse_quest_key_list(request.form.get("quest_keys"))
    if not keys:
        return redirect(url_for("adminui.player_page", udid=udid, m="No quest keys parsed"))

    clear_b = bool(int(request.form.get("clear", 1) or 1))
    rank_i = _coerce_rank(request.form.get("rank"), request.form.get("star"))
    tries_i = _parse_int_or_none(request.form.get("tries"))
    clears_i = _parse_int_or_none(request.form.get("clears"))
    fails_i = _parse_int_or_none(request.form.get("fails"))

    if rank_i is not None and rank_i > 0 and not clear_b:
        clear_b = True

    resp = admin_set_quest_flag_bulk(
        udid,
        keys,
        clear=clear_b,
        rank=None if rank_i is None else int(rank_i),
        tries=None if tries_i is None else int(tries_i),
        clears=None if clears_i is None else int(clears_i),
        fails=None if fails_i is None else int(fails_i),
    )

    if not resp.get("ok"):
        msg = resp.get("error", "Bulk quest update failed")
    else:
        updated = int(resp.get("updated", 0) or 0)
        total = int(resp.get("requested", len(keys)) or len(keys))
        if updated:
            msg = f"Bulk quest update applied to {updated}/{total}"
        else:
            msg = "No quest changes"
    return redirect(url_for("adminui.player_page", udid=udid, m=msg))

def _apply_quest_flag(udid: str, idx: int, lv: int, *, clear, rank, star, tries, clears, fails):
    """
    Persist quest progress in DB using the canonical fields the client/server use:
      - quests.cleared_map["idx:lv"] = True/False
      - quests.best_rank[str(idx)][str(lv)] = rank (byte)
    Notes:
      - If rank > 0 but 'clear' is 0/False, we still mark it cleared to maintain consistency.
      - 'star' is accepted for backward compatibility and converted via _star_to_rank().
    """
    clear_b = bool(int(clear or 1))
    rank_i = _coerce_rank(rank, star)
    tries_i = _parse_int_or_none(tries)
    clears_i = _parse_int_or_none(clears)
    fails_i = _parse_int_or_none(fails)

    if rank_i is not None and rank_i > 0 and not clear_b:
        clear_b = True

    resp = admin_set_quest_flag(
        udid,
        int(idx),
        int(lv),
        clear=bool(clear_b),
        rank=None if rank_i is None else int(rank_i),
        tries=None if tries_i is None else int(tries_i),
        clears=None if clears_i is None else int(clears_i),
        fails=None if fails_i is None else int(fails_i),
    )

    if not resp.get("ok"):
        msg = resp.get("error", "Quest update failed")
    else:
        msg = "Quest flag saved" if int(resp.get("updated", 0) or 0) else "No quest changes"
    return redirect(url_for("adminui.player_page", udid=udid, m=msg))

@adminui.post("/quest/active")
def quest_active():
    udid = request.form.get("udid") or "no-udid"
    qkey = request.form.get("quest_key") or "0:1"
    idx_s, lv_s = qkey.split(":")
    idx = int(idx_s); lv = int(lv_s)
    resp = admin_set_active_quest(udid, idx, lv)
    msg = "Active set" if resp.get("active") else "Active quest updated"
    return redirect(url_for("adminui.player_page", udid=udid, m=msg))

@adminui.get("/quest/active/clear")
def quest_active_clear():
    udid = request.args.get("udid") or "no-udid"
    admin_clear_active_quest(udid)
    return redirect(url_for("adminui.player_page", udid=udid, m="Active cleared"))

# ---- tutorial
@adminui.post("/tutorial/set")
def tutorial_set():
    udid = request.form.get("udid") or "no-udid"
    skipped = request.form.get("skipped"); completed = request.form.get("completed"); idx = request.form.get("index")
    skipped_b = None if skipped not in ("0", "1") else bool(int(skipped))
    completed_b = None if completed not in ("0", "1") else bool(int(completed))
    index_i = None if idx in (None, "") else int(idx)
    admin_set_tutorial(udid, skipped_b, completed_b, index_i)
    return redirect(url_for("adminui.player_page", udid=udid, m="Tutorial saved"))

# --------------------------- JSON admin helpers (for ire_server.py) ---------------------------
def admin_player_snapshot(udid: str) -> Dict[str, Any]:
    """Return a rich snapshot of the player (used by /admin/snapshot/<udid>)."""
    snap = _snap_player_detailed(udid)
    quests_payload = _quests_payload(udid, snapshot=snap)
    snap["quests"] = quests_payload["quests"]
    snap["quest_info"] = quests_payload["quest_info"]
    snap["quest_list"] = quests_payload["quest_list"]
    return snap

def admin_set_quest_flag(udid: str, index: int, level: int,
                         clear: bool,
                         star: int | None = None,
                         rank: int | None = None,
                         tries: Optional[int] = None,
                         clears: Optional[int] = None,
                         fails: Optional[int] = None) -> Dict[str, Any]:
    """Programmatic version of the UI 'Apply Quest Flag' using modern fields."""
    idx = int(index)
    lv = int(level)

    rank_val: Optional[int]
    if rank is not None:
        rank_val = int(rank)
    elif star is not None:
        rank_val = _star_to_rank(int(star))
    else:
        rank_val = None

    if rank_val is not None:
        if rank_val < 0:
            rank_val = 0
        elif rank_val > 255:
            rank_val = 255

    clear_b = bool(clear)
    if rank_val is not None and rank_val > 0 and not clear_b:
        clear_b = True

    tries_i = None if tries is None else int(tries)
    clears_i = None if clears is None else int(clears)
    fails_i = None if fails is None else int(fails)

    changed = 0
    with db.lock:
        p = db.get_player(udid)
        q = _normalize_quests(p)
        if _apply_quest_flag_inplace(
            q,
            idx,
            lv,
            clear=bool(clear_b),
            rank=rank_val,
            tries=tries_i,
            clears=clears_i,
            fails=fails_i,
        ):
            changed = 1
            db._save()

    payload = _quests_payload(udid)
    payload.update({
        "ok": True,
        "updated": changed,
        "index": idx,
        "level": lv,
        "clear": bool(clear_b),
    })
    return payload


def admin_set_quest_flag_bulk(udid: str, quests: Iterable[Tuple[int, int]],
                              clear: bool,
                              star: int | None = None,
                              rank: int | None = None,
                              tries: Optional[int] = None,
                              clears: Optional[int] = None,
                              fails: Optional[int] = None) -> Dict[str, Any]:
    pairs: List[Tuple[int, int]] = []
    for idx, lv in quests:
        try:
            i = int(idx)
            l = int(lv)
        except Exception:
            continue
        if i <= 0:
            continue
        if l <= 0:
            l = 1
        pairs.append((i, l))

    if not pairs:
        payload = _quests_payload(udid)
        payload.update({
            "ok": False,
            "error": "No valid quests provided",
            "updated": 0,
            "requested": 0,
        })
        return payload

    rank_val: Optional[int]
    if rank is not None:
        rank_val = int(rank)
    elif star is not None:
        rank_val = _star_to_rank(int(star))
    else:
        rank_val = None

    if rank_val is not None:
        if rank_val < 0:
            rank_val = 0
        elif rank_val > 255:
            rank_val = 255

    clear_b = bool(clear)
    if rank_val is not None and rank_val > 0 and not clear_b:
        clear_b = True

    tries_i = None if tries is None else int(tries)
    clears_i = None if clears is None else int(clears)
    fails_i = None if fails is None else int(fails)

    updated = 0
    with db.lock:
        p = db.get_player(udid)
        q = _normalize_quests(p)
        for idx, lv in pairs:
            if _apply_quest_flag_inplace(
                q,
                idx,
                lv,
                clear=bool(clear_b),
                rank=rank_val,
                tries=tries_i,
                clears=clears_i,
                fails=fails_i,
            ):
                updated += 1
        if updated:
            db._save()

    payload = _quests_payload(udid)
    payload.update({
        "ok": True,
        "requested": len(pairs),
        "updated": updated,
        "clear": bool(clear_b),
    })
    return payload

def admin_set_active_quest(udid: str, index: int, level: int) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        q = _normalize_quests(p)
        q["active"] = {"quest_index": int(index), "quest_level": int(level), "start_ts": int(time.time())}
        db._save()
    return {"ok": True, "active": q["active"]}

def admin_clear_active_quest(udid: str) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        q = _normalize_quests(p)
        q["active"] = None
        db._save()
    return {"ok": True, "active": None}

def admin_set_tutorial(udid: str, skipped: Optional[bool], completed: Optional[bool], index: Optional[int]) -> Dict[str, Any]:
    with db.lock:
        p = db.get_player(udid)
        t = p.get("tutorial")
        if not isinstance(t, dict):
            t = {"skipped": False, "completed": False, "index": 0}
            p["tutorial"] = t
        if skipped is not None: t["skipped"] = bool(skipped)
        if completed is not None: t["completed"] = bool(completed)
        if index is not None: t["index"] = int(index)
        db._save()
    return {"ok": True, "tutorial": dict(p.get("tutorial", {}))}

def admin_set_currency(udid: str, gem=None, gold=None, bone=None, mileage=None) -> Dict[str, Any]:
    cur = db.set_currency(udid, gem=gem, gold=gold, bone=bone, mileage=mileage)
    return {"ok": True, "currency": cur}

def admin_adjust_currency(udid: str, gem: int = 0, gold: int = 0, bone: int = 0, mileage: int = 0) -> Dict[str, Any]:
    cur = db.adjust_currency(udid, gem=gem, gold=gold, bone=bone, mileage=mileage)
    return {"ok": True, "currency": cur}

def admin_add_item(udid: str, index: int, count: int = 1, equipped: bool = False) -> Dict[str, Any]:
    slot = db.add_item(udid, int(index), int(count), equipped=bool(equipped))
    return {"ok": True, "added": slot}

def admin_add_items_bulk(udid: str, items: Iterable[Tuple[int, int]], equipped: bool = False) -> Dict[str, Any]:
    normalized: List[Tuple[int, int]] = []
    total_count = 0
    for idx, cnt in items:
        try:
            idx_i = int(idx)
            cnt_i = int(cnt)
        except Exception:
            continue
        if idx_i <= 0 or cnt_i <= 0:
            continue
        normalized.append((idx_i, cnt_i))
        total_count += cnt_i

    if not normalized:
        return {
            "ok": False,
            "error": "No valid items provided",
            "requested": 0,
            "succeeded": 0,
            "total_count": 0,
            "added": [],
        }

    added_slots: List[Dict[str, Any]] = []
    succeeded = 0
    for idx_i, cnt_i in normalized:
        slot = db.add_item(udid, idx_i, cnt_i, equipped=bool(equipped))
        if slot:
            succeeded += 1
        added_slots.append(slot)

    return {
        "ok": True,
        "requested": len(normalized),
        "succeeded": succeeded,
        "total_count": total_count,
        "equipped": bool(equipped),
        "added": added_slots,
    }

def admin_remove_item(udid: str, index: int, count: int = 1) -> Dict[str, Any]:
    removed = db.consume_item(udid, int(index), int(count))
    return {"ok": True, "removed": removed}

def admin_set_name_and_weapon(udid: str, name: Optional[str], weapon_item_type: Optional[int], device_type: Optional[int]) -> Dict[str, Any]:
    wtype = 0 if weapon_item_type is None else int(weapon_item_type)
    dtype = None if device_type is None else int(device_type)
    db.set_name_and_weapon(udid, name or "", wtype, dtype)
    return {"ok": True}

def admin_repair_quest_keys(udid: str) -> Dict[str, Any]:
    """
    Repair legacy/buggy entries like:
      - cleared_map {"0:1": true}
      - best_rank {"0": {"1": 4}}
      - counters under "0:level"
    """
    with db.lock:
        p = db.get_player(udid)
        q = _normalize_quests(p)
        changed = _repair_zero_keys_in_place(q)
        if changed:
            db._save()
        out = _snap_player_detailed(udid)["quests"]
        out["changed"] = bool(changed)
        return out

# --------------------------- register into an app ---------------------------
def attach_admin_ui(app: Flask):
    """Call this BEFORE app.run() / waitress.serve()."""
    app.register_blueprint(adminui)

# --------------------------- standalone server (port 7080) ---------------------------
if __name__ == "__main__":
    app = Flask(__name__)
    attach_admin_ui(app)

    @app.get("/")
    def _root():
        # convenience redirect to the UI root
        return redirect(url_for("adminui.dashboard"))

    app.run(host="127.0.0.1", port=7080, debug=False)
