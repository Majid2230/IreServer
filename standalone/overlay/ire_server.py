# ire_server.py
# IRE bootstrap + encrypted patch handshake + bundle serving
import hashlib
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


@app.get("/healthz")
def health():
    builds = {}
    for build in ("250", "251"):
        marker = bundle_path(f"Android/{build}/bundle_version.txt")
        revision = b""
        if marker:
            with open(marker, "rb") as file:
                revision = file.read(32)
        missing = []
        if not revision.isdigit() or int(build.encode() + revision) > 2**31 - 1:
            missing.append("bundle_version.txt")
            revision = b"0"
        paths = {}
        for name in CORE + MODES:
            path = paths[name] = bundle_path(f"Android/{build}/{revision.decode()}/{name}")
            if path:
                with open(path, "rb") as file:
                    if unity_header(file.read(128), os.fstat(file.fileno()).st_size):
                        continue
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
    response = send_file(path, mimetype="application/octet-stream", conditional=True, etag=True)
    response.headers["Accept-Ranges"] = "bytes"
    response.headers["Cache-Control"] = "no-store"
    return response


# ====== Game handshake/router ======

# One completed solo Rift reply. All reads, invalidations and publication
# are serialized with PlayerDB.packet by the same reentrant save lock.
_rift_reply = None
# A live result screen may open one more fight. Login or a new attempt
# invalidates this permission. Nothing is added to a character's save.
_rift_clear = None


def _rift_state(account):
    # Check both committed data and replacement of the backing file.
    # The reply cache never becomes part of the save.
    player = playerdb.data["players"].get(account)
    digest = hashlib.sha256(json.dumps(player, separators=(",", ":")).encode()).digest()
    return playerdb.path, playerdb._mtime, digest


def _game_reply(pid, packet, udid):
    global _rift_reply, _rift_clear
    with playerdb.lock:
        previous, _rift_reply = _rift_reply, None
        tagged = solo() and pid in (82013, 82015) and "ire_attempt" in packet
        if tagged:
            # Native transport retries send the same encrypted form body.
            key = (udid, request.cookies.get("IREUD"), pid, hashlib.sha256(request.get_data()).digest())
            if previous:
                expires, identity, account, state, body = previous
                if (key == identity and time.monotonic() < expires
                        and playerdb._mtime == os.stat(playerdb.path).st_mtime_ns
                        and owner(udid) == account and _rift_state(account) == state):
                    # A lost terminal response is retried by BmWebClient.
                    # Never enter packet(), apply_progress or the grant path.
                    return _bytes_resp(body)
        response, account, cleared = _commit_packet(pid, packet, udid)
        if pid in (80001, 82005, 82009, 82013, 82015) or playerdb.data["players"].get(account, {}).get("battle"):
            _rift_clear = None
        if tagged and pid == 82015 and packet.get("ire_repeat") is True and packet["ire_attempt"]:
            _rift_clear = (account, playerdb.data["players"][account]["character_sn"],
                           cleared, packet["ire_attempt"])
        if tagged:
            # Only successful packets reach here, after the atomic save.
            _rift_reply = (time.monotonic() + 60, key, account,
                           _rift_state(account), response.get_data())
        return response


@app.post("/patch/")
@app.post("/patch")
def patch_handshake():
    global _rift_reply, _rift_clear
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
    if pid in (91525, 91546):
        return _text_resp("Retired activity", 410)
    if pid == 91552 and solo() and os.environ.get("IRE_EDITION_SOLO") == "1":
        from expansion import rift_repeat
        try:
            with playerdb.lock:
                with playerdb.packet():
                    profile = packet.get("profile")
                    if not isinstance(profile, str) or not 0 < len(profile) <= 128 or not profile.isprintable():
                        raise rift_repeat.Stop(957)
                    uid = owner(profile)
                    player = playerdb.data["players"].get(uid)
                    if not player or not player.get("character_sn"):
                        raise rift_repeat.Stop(957)
                    result = rift_repeat.request(uid, player, packet, _rift_clear, _run_action)
                    response = _text_resp(json.dumps(result, separators=(",", ":")))
                if "room" in result:
                    _rift_clear = _rift_reply = None
                return response
        except rift_repeat.Stop as exc:
            return _text_resp(json.dumps({"error_code": exc.code}))
        except Exception:
            app.logger.exception("Could not start live Rift repeat")
            return _text_resp('{"error_code":957}')
    if pid in (91549, 91550, 91551) and solo() and os.environ.get("IRE_EDITION_SOLO") == "1":
        from expansion import echo, guild_supply
        service = echo if pid == 91549 else guild_supply
        try:
            with playerdb.packet():
                profile = packet.get("profile")
                if not isinstance(profile, str) or not 0 < len(profile) <= 128 or not profile.isprintable():
                    raise ValueError("Invalid local profile")
                uid = owner(profile)
                player = playerdb.data["players"].get(uid)
                if not player or not player.get("character_sn"):
                    raise ValueError("Character required")
                if pid == 91551:
                    from WorldUtilities import raids
                    return _text_resp(raids.preview(player, packet))
                reply = service.request(uid, player, packet)
                if packet["action"]:
                    _rift_reply = None
                return _text_resp(reply)
        except service.Refused as exc:
            return _text_resp("E|" + str(exc))
        except (TypeError, KeyError, ValueError, IndexError, OverflowError, AmbiguousSoloSave):
            return _text_resp("E|Refresh and try again.")
        except Exception:
            app.logger.exception("Could not commit local request %s", pid)
            return _text_resp("E|Service unavailable. Reopen to check your balance.")
    if pid in (91541, 91542, 91547, 91548) and solo() and os.environ.get("IRE_EDITION_SOLO") == "1":
        # Existing private Wi-Fi relay only forwards the game handshake.
        # The board uses the same local profile and atomic save transaction.
        if pid == 91548:
            from expansion import field_parcel
        elif pid == 91541:
            from expansion.gauntlet import request_board
        elif pid == 91547:
            from expansion.forge_slot import request_board
        else:
            from expansion.journey import request_board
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
                if pid == 91548:
                    return _text_resp(field_parcel.deliver(playerdb, uid, player, packet))
                if pid==91547 and packet.get("action")==0:
                    from expansion import festival
                    festival.sync(player)
                playerdb.normalize_progression(player)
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


def _run_action(account, pid, packet):
    """Run one normal BMNet action inside the caller's save transaction."""
    before = playerdb.data["players"].get(account, {})
    previous_run = before.get("battle")
    if before:
        playerdb.normalize_progression(before)
    from expansion import festival
    # One trusted-clock snapshot per transaction, including a boundary tick.
    remaining=festival.sync(before) if pid not in (82902,10007,80009) else None
    previous_exp = before.get("character_exp", 0)
    result = bmnet_handle(pid, packet, {"udid": account})
    if not isinstance(result, dict) or "error_code" not in result:
        raise RuntimeError("No BMNet response")
    if result["error_code"] == 0 and "remain_exp" in result and solo():
        limit_reward(playerdb.data["players"][account], previous_exp, result)
    if result["error_code"] == 0:
        from WorldUtilities.postfriend_handler import apply_progress
        apply_progress(account, pid, packet, result, previous_run)
        festival.camp(playerdb.data["players"].get(account,{}),pid,result,remaining)
    return result


def _commit_packet(pid, packet, udid):
    with playerdb.packet():
        account = owner(udid)
        before = playerdb.data["players"].get(account, {})
        previous_run = before.get("battle")
        result = _run_action(account, pid, packet)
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
        return response, account, result.get("crack_index")


class RejectedPacket(Exception):
    def __init__(self, response):
        self.response = response


if __name__ == "__main__":
    print(f"[HTTP     ] http://{HTTP_BIND_IP}:{HTTP_PORT}")
    print(f"[BUNDLES  ] {BUNDLES_DIR}")
    print(f"[VERSIONS ] string={BUNDLE_VERSION} build={BUNDLE_BUILD_NUM}")
    print(f"[PLAYERDB ] {PLAYER_DB_PATH}")
    import waitress
    waitress.serve(app, host=HTTP_BIND_IP, port=HTTP_PORT, max_request_body_size=1024 * 1024)
