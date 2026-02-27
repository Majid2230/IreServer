# ire_server.py
# IRE bootstrap + encrypted patch handshake + bundle serving
from admin_handler import *

import os, json, time, zlib, secrets
from datetime import datetime
from flask import Flask, request, make_response, abort

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
os.environ.setdefault("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data"))

from crypto_utils import _aes_encode_urlsafe, _aes_decode_urlsafe
from bmnet_handler import handle as bmnet_handle
from player_db import DB_PATH as PLAYER_DB_PATH, db as playerdb

HTTP_BIND_IP = os.environ.get("IRE_HTTP_BIND", "0.0.0.0")
HTTP_PORT    = int(os.environ.get("IRE_HTTP_PORT", "80"))

BUNDLES_DIR = os.path.abspath(os.environ.get("IRE_BUNDLES_DIR", os.path.join(SCRIPT_DIR, "Bundles")))
BUNDLE_VERSION   = os.environ.get("IRE_BUNDLE_VER", "2.5.1")
BUNDLE_BUILD_NUM = os.environ.get("IRE_BUILD_NUM", "251")
LOGFILE          = os.path.abspath(os.environ.get("IRE_HTTP_LOG", os.path.join(SCRIPT_DIR, "http_capture.log")))
LOG_MAX_BYTES    = int(os.environ.get("IRE_LOG_MAX_BYTES", str(10 * 1024 * 1024)))  # default 10 MB

app = Flask(__name__)
app.url_map.strict_slashes = False

def _log_line(s: str):
    try:
        if LOG_MAX_BYTES > 0:
            try:
                if os.path.getsize(LOGFILE) >= LOG_MAX_BYTES:
                    rotated = LOGFILE + ".1"
                    try:
                        if os.path.exists(rotated):
                            os.remove(rotated)
                    except Exception:
                        pass
                    os.rename(LOGFILE, rotated)
            except OSError:
                pass
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write(s + "\n")
    except Exception:
        pass


def _check_admin_auth() -> bool:
    """Return True if the request carries a valid admin token (constant-time check)."""
    token = os.environ.get("IRE_ADMIN_TOKEN", "")
    if not token:
        return False
    provided = request.headers.get("X-Admin-Token") or request.values.get("token") or ""
    return secrets.compare_digest(provided, token)

@app.before_request
def _prelog():
    try:
        body = request.get_data(as_text=True)
    except Exception:
        body = ""
    _log_line(json.dumps({
        "time": datetime.utcnow().isoformat()+"Z",
        "method": request.method,
        "host": request.host,
        "path": request.path,
        "query": request.query_string.decode("utf-8","ignore"),
        "headers": {k:v for k,v in request.headers.items()},
        "body": body
    }, ensure_ascii=False))

def _bytes_resp(b: bytes, code=200, mime="text/plain; charset=utf-8", gzip=False):
    headers = {"Content-Type": mime, "Cache-Control": "no-store"}
    if gzip:
        c = zlib.compressobj(level=9, wbits=31)
        b = c.compress(b) + c.flush()
        headers["Content-Encoding"] = "gzip"
        headers["Vary"] = "Accept-Encoding"
    r = make_response(b, code)
    for k,v in headers.items(): r.headers[k]=v
    r.headers["Content-Length"] = str(len(b))
    return r

def _text_resp(s: str, code=200, mime="text/plain; charset=utf-8", gzip=False):
    return _bytes_resp(s.encode("utf-8"), code, mime, gzip)

def _safe_join(base_dir: str, rel_path: str) -> str:
    target = os.path.abspath(os.path.join(base_dir, rel_path.replace("/", os.sep)))
    base   = os.path.abspath(base_dir)
    if not (target == base or target.startswith(base + os.sep)):
        abort(403)
    return target

def _unix_time() -> int: return int(time.time())

def _send_envelope(pid, inner_obj, set_udid: str | None = None):
    packet_str = json.dumps(inner_obj, separators=(",",":"))
    outer = {"pid": int(pid) + 1, "packet": packet_str}
    enc = _aes_encode_urlsafe(json.dumps(outer, separators=(",",":")).encode("utf-8"))
    resp = make_response(enc, 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    if set_udid:
        resp.set_cookie("IREUD", set_udid, path="/", samesite="Lax")
    return resp

# ====== Service + bundles ======

@app.get("/service/serviceCheck")
def service_check():
    r = make_response("0", 200)
    r.headers["Content-Type"] = "text/plain; charset=utf-8"
    r.headers["Cache-Control"] = "no-store"
    r.headers["Content-Length"] = "1"
    return r

@app.get("/svr_info/Android/svr_<ver>.txt")
def svr_txt(ver):
    return _text_resp("http://ire10.com/patch/", gzip=True)

@app.route("/patch/<path:relpath>", methods=["GET","HEAD"])
def serve_patch_files(relpath):
    def try_send(candidate_rel):
        fs_path = _safe_join(BUNDLES_DIR, candidate_rel)
        if os.path.isfile(fs_path):
            size = os.path.getsize(fs_path)
            rng = request.headers.get("Range")

            def headers_common(h):
                h["Cache-Control"] = "no-store"; h["Accept-Ranges"] = "bytes"; h["Content-Type"] = "application/octet-stream"

            if not rng:
                with open(fs_path, "rb") as f: data = f.read()
                resp = make_response(data, 200); headers_common(resp.headers); resp.headers["Content-Length"] = str(size); return resp

            try:
                unit, spec = rng.split("=")
                if unit.strip().lower() != "bytes": raise ValueError()
                start_s, end_s = (spec.split("-")+[""])[:2]
                if start_s == "":
                    length = int(end_s); start = max(0, size - length); end = size - 1
                else:
                    start = int(start_s); end = int(end_s) if end_s else size - 1
                if start > end or start >= size: raise ValueError()
            except Exception:
                resp = make_response(b"", 416); headers_common(resp.headers); resp.headers["Content-Range"] = f"bytes */{size}"; return resp

            length = end - start + 1
            with open(fs_path, "rb") as f:
                f.seek(start); data = f.read(length)
            resp = make_response(data, 206)
            headers_common(resp.headers)
            resp.headers["Content-Range"] = f"bytes {start}-{end}/{size}"
            resp.headers["Content-Length"] = str(len(data))
            return resp
        return None

    resp = try_send(relpath)
    if resp: return resp

    parts = relpath.split("/")
    if len(parts) >= 3 and parts[0].lower() == "android":
        v1 = parts[1]
        if len(parts) >= 4 and parts[2] == "":
            fixed_path = "/".join([parts[0], v1, v1] + parts[3:])
            resp = try_send(fixed_path)
            if resp:
                return resp

        if len(parts) >= 4:
            v2 = parts[2]
            if v1 == v2:
                collapsed = "/".join([parts[0], v1] + parts[3:])
                resp = try_send(collapsed)
                if resp:
                    return resp
            if v2 == "0":
                fixed_path = "/".join([parts[0], v1, v1] + parts[3:])
                resp = try_send(fixed_path)
                if resp:
                    return resp
            if v1 != v2 and v2 != "0":
                inserted = "/".join([parts[0], v1, v1] + parts[2:])
                resp = try_send(inserted)
                if resp:
                    return resp

    _log_line(f"# 404 bundle path (tried variants) for: {relpath}")
    abort(404)

# ====== Game handshake/router ======

@app.post("/patch/")
@app.post("/patch")
def patch_handshake():
    # Accept AES payload or raw JSON (dev)
    payload = request.values.get("payload", "")
    raw = request.get_data(as_text=True) or ""
    if not payload and raw.startswith("payload="):
        payload = raw[len("payload="):]

    outer_in = None
    if payload:
        try:
            plain = _aes_decode_urlsafe(payload).decode("utf-8","ignore")
            _log_line("# DECODED PATCH PAYLOAD: " + plain)
            outer_in = json.loads(plain)
        except Exception as e:
            _log_line(f"# DECODE ERROR: {e}")

    if outer_in is None and raw.strip().startswith("{"):
        try:
            outer_in = json.loads(raw)
            _log_line("# RAW JSON PATCH (no AES), accepted for dev")
        except Exception as e:
            _log_line(f"# RAW JSON PARSE ERROR: {e}")

    if outer_in is None:
        inner = {
            "error_code": 0, "need_patch": 0, "files": [], "file_count": 0, "total_size": 0,
            "file_url": "http://ire10.com/patch/", "bundle_version": "", "version": "", "version_string": "",
            "isag": False, "udid": "ok", "character_sn": 0, "sns_type": 0, "device_login": True,
            "tutorial_complete": False, "first_time": True, "has_played_before": False,
            "server_time": _unix_time(), "server_time_str": datetime.utcnow().isoformat()+"Z",
            "ret":0,"result":0,"code":0,"status":0,"ok":True,"success":True,"error":0
        }
        return _send_envelope(0, inner)

    pid_in = int(outer_in.get("pid", 0))
    pkt = outer_in.get("packet","{}")
    try:
        inner_in = json.loads(pkt) if isinstance(pkt, str) else (pkt or {})
    except Exception:
        inner_in = {}

    # UDID resolution with cookie fallback
    udid = (inner_in.get("android_uid")
            or inner_in.get("device_uid")
            or inner_in.get("udid")
            or request.headers.get("X-Device-UID")
            or request.cookies.get("IREUD")
            or "no-udid")
    _log_line(f"# UDID_USED: {udid}")

    if pid_in < 80000:
        # First handshake: decide first_time based on DB & UDID without creating anything
        try:
            db_exists = playerdb.db_file_exists()
            has_player = playerdb.player_exists(udid) if db_exists else False
            ch_sn      = playerdb.get_character_sn_if_any(udid) if has_player else 0
            has_char   = (int(ch_sn) > 0)
            first_time = not (db_exists and has_player and has_char)
        except Exception:
            ch_sn = 0
            first_time = True

        inner = {
            "error_code": 0, "message": "",
            "need_patch": 0, "files": [], "file_count": 0, "total_size": 0,
            "file_url": "http://ire10.com/patch/",
            "bundle_version": "", "version": "", "version_string": "",
            "isag": False, "udid": udid, "character_sn": int(ch_sn), "sns_type": 0,
            "device_login": (not first_time),
            "tutorial_complete": (not first_time),
            "tutorial_skipped": False, "skip_tutorial": False,
            "first_time": first_time, "has_played_before": (not first_time),
            "server_time": _unix_time(), "server_time_str": datetime.utcnow().isoformat()+"Z",
            "ret":0,"result":0,"code":0,"status":0,"ok":True,"success":True,"error":0
        }
        return _send_envelope(pid_in, inner, set_udid=udid if udid else None)

    # Route to BMNet handler
    try:
        inner_out = bmnet_handle(pid_in, inner_in, {"udid": udid})
    except Exception as e:
        _log_line(f"# BMNET HANDLER ERROR pid={pid_in}: {e}")
        ch_sn = playerdb.get_character_sn_if_any(udid)
        inner_out = {"error_code": 0, "result": 0, "success": True, "status": 0,
                     "character_sn": int(ch_sn),
                     "server_note": f"handler-exception-pid-{pid_in}"}

    return _send_envelope(pid_in, inner_out, set_udid=udid if udid else None)

# ====== Admin/debug endpoints (existing) ======
def _admin_auth_response():
    """Return a 401/503 response if admin auth fails, or None if auth passed."""
    if not os.environ.get("IRE_ADMIN_TOKEN", ""):
        r = make_response('{"error":"admin disabled"}', 503)
        r.headers["Content-Type"] = "application/json; charset=utf-8"
        return r
    if not _check_admin_auth():
        r = make_response('{"error":"unauthorized"}', 401)
        r.headers["Content-Type"] = "application/json; charset=utf-8"
        r.headers["WWW-Authenticate"] = 'Bearer realm="IreAdmin"'
        return r
    return None

@app.get("/admin/players")
def admin_players():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = {"db_path": PLAYER_DB_PATH, "players": playerdb.list_players()}
    return _text_resp(json.dumps(data, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.get("/admin/player/<udid>")
def admin_player(udid):
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    p = playerdb.get_player(udid)
    return _text_resp(json.dumps(p, ensure_ascii=False, indent=2), mime="application/json; charset=utf-8")

# ====== NEW Admin endpoints ======
@app.get("/admin/snapshot/<udid>")
def admin_snapshot(udid):
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    return _text_resp(json.dumps(admin_player_snapshot(udid), ensure_ascii=False), mime="application/json; charset=utf-8")


def _admin_bool(value, default=False):
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return bool(default)
    if isinstance(value, (int, float)):
        return value != 0
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on", "y"):
        return True
    if text in ("0", "false", "no", "off", "n"):
        return False
    return bool(default)

@app.post("/admin/quest/flag")
def admin_quest_flag():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    idx  = int(data.get("index", request.values.get("index", 0)))
    lvl  = int(data.get("level", request.values.get("level", 1)))
    clear_raw = data.get("clear")
    if clear_raw is None:
        clear_raw = request.values.get("clear", 1)
    clear = _admin_bool(clear_raw, default=True)
    star = data.get("star")
    rank = data.get("rank") or request.values.get("rank")
    tries= data.get("tries")
    clears = data.get("clears")
    fails = data.get("fails")
    resp = admin_set_quest_flag(
        udid,
        idx,
        lvl,
        clear,
        star=star,
        rank=rank,
        tries=tries,
        clears=clears,
        fails=fails,
    )
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")


@app.post("/admin/quest/flag/bulk")
def admin_quest_flag_bulk():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"

    quests_param = data.get("quests")
    if quests_param is None:
        quests_param = data.get("quest_list")
    if quests_param is None:
        keys_raw = data.get("quest_keys") or request.values.get("quest_keys")
        quests_param = keys_raw

    pairs = []

    def _parse_token(token):
        raw = str(token).strip()
        if not raw:
            return None
        if ":" in raw:
            left, right = raw.split(":", 1)
        elif " " in raw:
            left, right = raw.split(None, 1)
        elif raw.isdigit():
            left, right = raw, "1"
        else:
            return None
        try:
            return int(float(left)), int(float(right))
        except Exception:
            return None

    if isinstance(quests_param, (list, tuple)):
        for entry in quests_param:
            if isinstance(entry, dict):
                idx = entry.get("index") or entry.get("quest_index")
                lvl = entry.get("level") or entry.get("quest_level") or 1
                try:
                    pairs.append((int(idx), int(lvl)))
                except Exception:
                    continue
            elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
                try:
                    pairs.append((int(entry[0]), int(entry[1])))
                except Exception:
                    continue
            else:
                parsed = _parse_token(entry)
                if parsed:
                    pairs.append(parsed)
    elif isinstance(quests_param, str):
        text = quests_param.replace("\r", " ").replace("\n", " ").replace(",", " ").replace(";", " ")
        for chunk in text.split():
            parsed = _parse_token(chunk)
            if parsed:
                pairs.append(parsed)

    clear_raw = data.get("clear")
    if clear_raw is None:
        clear_raw = request.values.get("clear", 1)
    clear_b = _admin_bool(clear_raw, default=True)
    rank = data.get("rank") or request.values.get("rank")
    star = data.get("star") or request.values.get("star")
    tries = data.get("tries") or request.values.get("tries")
    clears = data.get("clears") or request.values.get("clears")
    fails = data.get("fails") or request.values.get("fails")

    resp = admin_set_quest_flag_bulk(
        udid,
        pairs,
        clear_b,
        star=star,
        rank=rank,
        tries=tries,
        clears=clears,
        fails=fails,
    )
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/quest/active")
def admin_quest_active():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    idx  = int(data.get("index", 0))
    lvl  = int(data.get("level", 1))
    resp = admin_set_active_quest(udid, idx, lvl)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/quest/active/clear")
def admin_quest_active_clear():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    resp = admin_clear_active_quest(udid)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/tutorial")
def admin_tutorial():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    skipped = data.get("skipped")
    completed = data.get("completed")
    index = data.get("index")
    resp = admin_set_tutorial(udid, skipped, completed, index)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/currency/set")
def admin_currency_set():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    resp = admin_set_currency(
        udid,
        gem=data.get("gem"),
        gold=data.get("gold"),
        bone=data.get("bone"),
        mileage=data.get("mileage"),
    )
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/currency/adjust")
def admin_currency_adjust():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    resp = admin_adjust_currency(
        udid,
        gem=int(data.get("gem", 0)),
        gold=int(data.get("gold", 0)),
        bone=int(data.get("bone", 0)),
        mileage=int(data.get("mileage", 0)),
    )
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/inventory/add")
def admin_inventory_add():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    idx  = int(data.get("item_index", 0))
    cnt  = int(data.get("count", 1))
    eq   = bool(data.get("equipped", False))
    resp = admin_add_item(udid, idx, cnt, eq)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/inventory/remove")
def admin_inventory_remove():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    idx  = int(data.get("item_index", 0))
    cnt  = int(data.get("count", 1))
    resp = admin_remove_item(udid, idx, cnt)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/player/set_name_weapon")
def admin_set_name_weapon():
    auth_err = _admin_auth_response()
    if auth_err:
        return auth_err
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    name = data.get("character_name")
    wtype= data.get("weapon_item_type")
    dtype= data.get("device_type")
    resp = admin_set_name_and_weapon(udid, name, wtype, dtype)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")


attach_admin_ui(app)
if __name__ == "__main__":
    print(f"[HTTP     ] http://{HTTP_BIND_IP}:{HTTP_PORT}")
    print(f"[BUNDLES  ] {BUNDLES_DIR}")
    print(f"[VERSIONS ] string={BUNDLE_VERSION} build={BUNDLE_BUILD_NUM}")
    print(f"[PLAYERDB ] {PLAYER_DB_PATH}")
    try:
        import waitress
        waitress.serve(app, listen=f"{HTTP_BIND_IP}:{HTTP_PORT}")
    except Exception:
        
        app.run(host=HTTP_BIND_IP, port=HTTP_PORT)