# ire_server.py
# IRE bootstrap + encrypted patch handshake + bundle serving
import hashlib
import hmac
import json
import os
import time
import zlib
from client_check import CORE, LOCAL_REVISIONS, MODES, unity_header
from urllib.parse import parse_qs
from pathlib import Path
from flask import Flask, request, make_response, abort

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.environ.setdefault("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data"))

from admin_handler import *
from crypto_utils import _aes_encode_urlsafe, _aes_decode_urlsafe
from bmnet_handler import handle as bmnet_handle
from player_db import DB_PATH as PLAYER_DB_PATH, db as playerdb

HTTP_BIND_IP = os.environ.get("IRE_HTTP_BIND", "127.0.0.1")
HTTP_PORT    = int(os.environ.get("IRE_HTTP_PORT", "8080"))

BUNDLES_DIR = os.path.abspath(os.environ.get("IRE_BUNDLES_DIR", os.path.join(SCRIPT_DIR, "Bundles")))
EXTRA_BUNDLES = os.path.abspath(os.environ.get("IRE_EXTRA_BUNDLES", os.path.join(SCRIPT_DIR, "patch")))
DUNGEON_FALLBACK = os.environ.get("IRE_DUNGEON_FALLBACK", "1") == "1"
BOOT_FILES = ("defaultdata.10birds", "premiumshop.10birds", "localize.en")
BUNDLE_VERSION   = os.environ.get("IRE_BUNDLE_VER", "2.5.1")
BUNDLE_BUILD_NUM = os.environ.get("IRE_BUILD_NUM", "251")
PUBLIC_URL = os.environ.get("IRE_PUBLIC_URL", f"http://127.0.0.1:{HTTP_PORT}").rstrip("/")
PATCH_URL = PUBLIC_URL + "/patch/"
ADMIN_TOKEN = os.environ.get("IRE_ADMIN_TOKEN", "")
TRACE = os.environ.get("IRE_TRACE") == "1"

from Shop_Handler.local import local as local_shop
from WorldUtilities.local_devices import AmbiguousSoloSave, owner
from QuestsHandlers.encounters import solo
from expansion.progression import limit_reward

app = Flask(__name__)
app.register_blueprint(local_shop)
app.url_map.strict_slashes = False
app.url_map.merge_slashes = False
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024


@app.before_request
def protect_admin():
    if request.path == "/" or request.path.startswith("/admin"):
        if not ADMIN_TOKEN:
            abort(404)
        auth = request.authorization
        token = request.headers.get("X-Admin-Token") or (auth.password if auth and auth.type == "basic" else "")
        if not token or not hmac.compare_digest(token.encode(), ADMIN_TOKEN.encode()):
            return "", 401, {"WWW-Authenticate": 'Basic realm="Ire local admin"'}


@app.get("/healthz")
def health():
    builds = {}
    for build in ("250", "251"):
        marker = bundle_path(f"Android/{build}/bundle_version.txt")
        revision = b""
        if marker:
            try:
                with open(marker, "rb") as file:
                    revision = file.read(32)
            except OSError:
                # A patch may be replaced while the health probe is running.
                # Report missing data instead of crashing the health endpoint.
                pass
        missing = []
        if not revision.isdigit() or int(build.encode() + revision) > 2**31 - 1:
            missing.append("bundle_version.txt")
            revision = b"0"
        paths = {}
        for name in CORE + MODES:
            path = paths[name] = bundle_path(f"Android/{build}/{revision.decode()}/{name}")
            if path:
                try:
                    with open(path, "rb") as file:
                        if unity_header(file.read(128), os.fstat(file.fileno()).st_size):
                            continue
                except OSError:
                    pass
            missing.append(name)
        builds[build] = {
            "missing": missing, "revision": revision.decode(),
            "local_catalog": build == "251" and revision.decode() in LOCAL_REVISIONS and "premiumshop.10birds" not in missing,
            "english_boot": not set(missing).intersection(("bundle_version.txt", *BOOT_FILES)),
            "english_campaign": not set(missing).intersection(("bundle_version.txt", *CORE)),
            "dungeon_fallback": build == "251" and bool(paths["dungeon.10birds"]) and
                                "/Android/250/" in paths["dungeon.10birds"],
        }
    available = [key for key, value in builds.items() if value["english_campaign"]]
    ready = BUNDLE_BUILD_NUM in available and Path(DATA_DIR, "SystemData_Quest.csv").is_file()
    return {"status": "ready" if ready else "missing-data", "android_builds": available,
            "solo": solo(), "assets": builds}, 200 if ready else 503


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
    target = os.path.realpath(os.path.join(base_dir, rel_path.replace("/", os.sep)))
    base   = os.path.realpath(base_dir)
    if not (target == base or target.startswith(base + os.sep)):
        abort(403)
    return target

def _unix_time() -> int: return int(time.time())

def _send_envelope(pid, inner_obj, set_udid: str | None = None):
    if TRACE:
        print("BMNet", pid, "result", inner_obj.get("error_code"), flush=True)
    packet_str = json.dumps(inner_obj, separators=(",",":"))
    outer = {"pid": int(pid) + 1, "packet": packet_str}
    enc = _aes_encode_urlsafe(json.dumps(outer, separators=(",",":")).encode("utf-8"))
    resp = make_response(enc, 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    if set_udid:
        resp.set_cookie("IREUD", set_udid, path="/", httponly=True, samesite="Lax")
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
    return _text_resp(PATCH_URL, gzip=request.accept_encodings["gzip"] > 0)

def bundle_path(relpath):
    """Support the Android revision 0 layout and the repository's repeated build numbers."""
    parts = relpath.split("/")
    if len(parts) not in (3, 4) or parts[0].lower() != "android" or not parts[1].isdigit():
        return None
    build, name = parts[1], parts[-1]
    revision = parts[2] if len(parts) == 4 else "0"
    if revision and not revision.isdigit():
        return None
    if name != "bundle_version.txt" and not (name.endswith(".10birds") or name.startswith("localize.")):
        return None
    candidates = [f"Android/{build}/{revision or '0'}/{name}"]
    if revision in ("", "0", build) or (build == "251" and revision in LOCAL_REVISIONS):
        candidates.extend((f"Android/{build}/{build}/{name}", f"Android/{build}/{name}"))
    if name == "dungeon.10birds" and build == "251" and revision in ("", "0", "251") and DUNGEON_FALLBACK:
        candidates.append("Android/250/250/dungeon.10birds")
    if build == "251" and revision in LOCAL_REVISIONS and name.startswith("localize.") and name[9:] in (
            "kr", "de", "es", "fr", "it", "pt", "br", "ru", "th", "vn", "cs", "ct", "jp"):
        candidates.append(f"Android/251/{revision}/localize.fallback")
    for relative in dict.fromkeys(candidates):
        for root in (EXTRA_BUNDLES, BUNDLES_DIR):
            path = _safe_join(root, relative)
            if os.path.isfile(path):
                return path
    return None


@app.route("/patch/<path:relpath>", methods=["GET", "HEAD"])
def serve_patch_files(relpath):
    from flask import send_file
    path = bundle_path(relpath)
    if TRACE and path:
        print("Bundle", os.path.basename(path), flush=True)
    if path is None:
        abort(404)
    try:
        response = send_file(path, mimetype="application/octet-stream", conditional=True, etag=True)
    except FileNotFoundError:
        abort(404)
    except OSError:
        abort(503)
    response.headers["Accept-Ranges"] = "bytes"
    # Bundles contain versioned static data. Permit local cache storage but
    # require ETag revalidation every time, including when a fallback changes.
    # The revision marker and all gameplay replies remain non-cacheable.
    response.headers["Cache-Control"] = ("no-store" if relpath.endswith("/bundle_version.txt")
                                         else "private, no-cache, must-revalidate")
    return response


# ====== Game handshake/router ======

# One completed solo Rift reply. All reads, invalidations and publication
# are serialized with PlayerDB.packet by the same reentrant save lock.
# Identical transport retries reuse the original deadline and committed state.
_rift_reply = None


def _rift_state(account):
    # Check both committed data and replacement of the backing file.
    # The reply cache never becomes part of the save.
    player = playerdb.data["players"].get(account)
    digest = hashlib.sha256(json.dumps(player, separators=(",", ":")).encode()).digest()
    return playerdb.path, playerdb._stamp, digest


def _game_reply(pid, packet, udid):
    global _rift_reply
    with playerdb.lock:
        previous, _rift_reply = _rift_reply, None
        tagged = solo() and pid in (82013, 82015) and "ire_attempt" in packet
        if tagged:
            # Native transport retries send the same encrypted form body.
            key = (udid, request.cookies.get("IREUD"), pid, hashlib.sha256(request.get_data()).digest())
            if previous:
                expires, identity, account, state, body = previous
                if (key == identity and time.monotonic() < expires
                        and playerdb._stamp == playerdb._disk_stamp() and playerdb._stamp is not None
                        and owner(udid) == account and _rift_state(account) == state):
                    # A lost terminal response is retried by BmWebClient.
                    # Never enter packet(), apply_progress or the grant path.
                    # A retransmission can itself be lost. Keep the same entry
                    # without extending its deadline. Any different request
                    # still invalidates it before dispatch.
                    _rift_reply = previous
                    return _bytes_resp(body)
        if pid in (82900, 82902):
            # Reserved native status probes are strictly read-only. Avoid a
            # full database deepcopy, progression migration and encounter tick.
            account = owner(udid)
            return _send_envelope(pid, bmnet_handle(pid, packet, {"udid": account}))
        response, account = _commit_packet(pid, packet, udid)
        if tagged:
            # Only successful packets reach here, after the atomic save.
            _rift_reply = (time.monotonic() + 60, key, account,
                           _rift_state(account), response.get_data())
        return response


@app.post("/patch/")
@app.post("/patch")
def patch_handshake():
    global _rift_reply
    # Unity WWWForm sends a single payload with a JSON string nested in the envelope.
    try:
        raw = request.get_data(as_text=True)
        if raw.lstrip().startswith("{"):
            outer = json.loads(raw)
        else:
            payload = parse_qs(raw, max_num_fields=8)["payload"][0]
            outer = json.loads(_aes_decode_urlsafe(payload))
        pid = int(outer["pid"])
        packet = outer["packet"]
        if isinstance(packet, str):
            packet = json.loads(packet)
        if not isinstance(packet, dict) or not 0 < pid < 2**31 - 1:
            raise ValueError("invalid packet")
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        with playerdb.lock:
            _rift_reply = None
        return _text_resp("Invalid BMNet packet", 400)

    device = packet.get("device_uid") if pid == 10001 else packet.get("android_uid") if pid == 80001 else None
    udid = device or request.cookies.get("IREUD") or request.headers.get("X-Device-UID")
    if pid in (91525, 91541, 91542, 91546, 91547) and solo() and os.environ.get("IRE_EDITION_SOLO") == "1":
        # Existing private Wi-Fi relay only forwards the game handshake.
        # The board uses the same local profile and atomic save transaction.
        if pid == 91541:
            from expansion.gauntlet import request_board
        elif pid == 91547:
            from expansion.forge_slot import request_board
        elif pid == 91546:
            from expansion.bridge_slot import request_board
        elif pid == 91542:
            from expansion.journey import request_board
        else:
            from expansion.crossroads import request_board
        try:
            with playerdb.packet():
                _rift_reply = None
                profile = packet.get("profile")
                if not isinstance(profile, str) or not 0 < len(profile) <= 128 or not profile.isprintable():
                    return _text_resp("Invalid local profile", 400)
                uid = owner(profile)
                player = playerdb.data["players"].get(uid)
                if not player or not player.get("character_sn"):
                    return _text_resp("Choose a character first", 409)
                from WorldUtilities.postfriend_handler import _seed_posts_if_empty
                playerdb.normalize_progression(player)
                from expansion.journey import retire_test_settings
                retire_test_settings(player)
                if pid == 91525:
                    _seed_posts_if_empty(uid)
                return _text_resp(request_board(player, packet, _unix_time()))
        except (TypeError, KeyError, ValueError, AmbiguousSoloSave):
            return _text_resp("Invalid board action", 400)
    if not isinstance(udid, str) or not udid.strip() or len(udid) > 256 or not udid.isprintable():
        with playerdb.lock:
            _rift_reply = None
        return _send_envelope(pid, {"error_code": 100, "success": False})

    if pid == 10001:
        try:
            with playerdb.lock:
                _rift_reply = None
                sn = playerdb.get_character_sn_if_any(owner(udid))
        except AmbiguousSoloSave:
            return _send_envelope(pid, {"error_code": 100, "success": False})
        except (OSError, ValueError):
            app.logger.error("Cannot read the save. Check the database before retrying.")
            return _send_envelope(pid, {"error_code": 9998, "success": False})
        return _send_envelope(pid, {
            "error_code": 0, "file_url": PATCH_URL, "udid": udid, "isag": False,
            "character_sn": sn, "device_login": bool(sn), "first_time": not sn,
            "server_time": _unix_time(),
        }, set_udid=udid)

    try:
        return _game_reply(pid, packet, udid)
    except RejectedPacket as exc:
        return exc.response
    except AmbiguousSoloSave:
        return _send_envelope(pid, {"error_code": 100, "success": False})
    except (TypeError, ValueError, KeyError, IndexError, OverflowError):
        app.logger.warning("Invalid fields for BMNet request %d", pid, exc_info=True)
        return _send_envelope(pid, {"error_code": 9999, "success": False})
    except Exception:
        app.logger.exception("BMNet handler failed for request %d", pid)
        return _send_envelope(pid, {"error_code": 9998, "success": False})


def _commit_packet(pid, packet, udid):
    with playerdb.packet():
        account = owner(udid)
        before = playerdb.data["players"].get(account, {})
        previous_run = before.get("battle")
        if before: playerdb.normalize_progression(before)
        previous_exp = before.get("character_exp", 0)
        from expansion.journey import retire_test_settings
        if before:
            retire_test_settings(before)
            if pid == 80001:
                playerdb.retire_test_gear(before)
        result = bmnet_handle(pid, packet, {"udid": account})
        if not isinstance(result, dict) or "error_code" not in result:
            raise RuntimeError("No BMNet response")
        if result["error_code"] == 0 and "remain_exp" in result and solo():
            limit_reward(playerdb.data["players"][account], previous_exp, result)
        if result["error_code"] == 0:
            from WorldUtilities.postfriend_handler import apply_progress
            apply_progress(account, pid, packet, result, previous_run)
        # Android 251 touches SendBird before setting the guild on creation
        # and before re-enabling the close button on disband. Offline the
        # guild chat URL is null. Reload the saved membership via login,
        # preserving the actual result for commit or rollback below.
        refresh = (
            ((pid == 84105 and result["error_code"] in (0, 1106))
             or (pid == 84115 and result["error_code"] == 0))
            and solo() and os.environ.get("IRE_GUILD_RELOAD") == "1"
        )
        # Error 9997 assumes an active combat HUD and never calls the result
        # callback. A stale tagged request needs Android session recovery.
        stale = (pid in (82009, 82013, 82015) and "ire_attempt" in packet
                 and result["error_code"] == 9997 and solo())
        # The Bridge has already stopped its combat timer when the clear
        # arrives. A session timeout needs the native login recovery path,
        # since a HUD toast alone would leave the character in an empty room.
        expired_bridge = (
            solo() and pid in (83105, 83107) and result["error_code"] == 9997
            and previous_run and previous_run.get("mode") == "despair"
            and previous_run.get("quest_level") in (6, 7, 8)
            and previous_run.get("expires", 0) <= time.time()
        )
        wire = {"error_code": 100} if refresh or stale or expired_bridge else result
        response = _send_envelope(pid, wire, set_udid=udid if pid == 80001 else None)
        if result["error_code"]:
            # Some handlers perform several writes before detecting a failed action.
            raise RejectedPacket(response)
        return response, account


class RejectedPacket(Exception):
    def __init__(self, response):
        self.response = response


# ====== Admin/debug endpoints (existing) ======
@app.get("/admin/players")
def admin_players():
    data = {"db_path": PLAYER_DB_PATH, "players": playerdb.list_players()}
    return _text_resp(json.dumps(data, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.get("/admin/player/<udid>")
def admin_player(udid):
    p = playerdb.get_player(udid)
    return _text_resp(json.dumps(p, ensure_ascii=False, indent=2), mime="application/json; charset=utf-8")

# ====== NEW Admin endpoints ======
@app.get("/admin/snapshot/<udid>")
def admin_snapshot(udid):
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
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    idx  = int(data.get("index", 0))
    lvl  = int(data.get("level", 1))
    resp = admin_set_active_quest(udid, idx, lvl)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/quest/active/clear")
def admin_quest_active_clear():
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    resp = admin_clear_active_quest(udid)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/tutorial")
def admin_tutorial():
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    skipped = data.get("skipped")
    completed = data.get("completed")
    index = data.get("index")
    resp = admin_set_tutorial(udid, skipped, completed, index)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/currency/set")
def admin_currency_set():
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
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    idx  = int(data.get("item_index", 0))
    cnt  = int(data.get("count", 1))
    eq   = bool(data.get("equipped", False))
    resp = admin_add_item(udid, idx, cnt, eq)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/inventory/remove")
def admin_inventory_remove():
    data = request.get_json(force=True, silent=True) or {}
    udid = data.get("udid") or request.values.get("udid") or "no-udid"
    idx  = int(data.get("item_index", 0))
    cnt  = int(data.get("count", 1))
    resp = admin_remove_item(udid, idx, cnt)
    return _text_resp(json.dumps(resp, ensure_ascii=False), mime="application/json; charset=utf-8")

@app.post("/admin/player/set_name_weapon")
def admin_set_name_weapon():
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
    import waitress
    waitress.serve(app, host=HTTP_BIND_IP, port=HTTP_PORT, max_request_body_size=1024 * 1024)
