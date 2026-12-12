"""Optional pairing of local guest devices. Never merge two existing characters."""
import hashlib
import os
import secrets
import time

from player_db import db


class AmbiguousSoloSave(Exception):
    """The dedicated save contains several characters and no matching device."""


def owner(device):
    """Resolve each request inside the save lock, including first creation.

    Only the dedicated single-player edition shares one character across app
    installs. Keep its existing key so guild, quest and inventory references
    survive VM replacement. Never mutate or merge profiles during a lookup.
    """
    with db.lock:
        db._maybe_reload()
        account = db.data.get("paired_devices", {}).get(device, device)
        if os.environ.get("IRE_EDITION_SOLO") != "1" or os.environ.get("IRE_SOLO", "1") != "1":
            return account

        saved = []
        for key, player in db.data["players"].items():
            if not key or not isinstance(player, dict):
                raise ValueError("Invalid player record")
            serial = player.get("character_sn", 0)
            if (type(serial) is not int and not (isinstance(serial, str) and serial.isdecimal())) or int(serial) < 0:
                raise ValueError("Invalid character serial")
            if int(serial) > 0:
                saved.append(key)
        if not saved or account in saved:
            return account
        if len(saved) == 1:
            return saved[0]
        raise AmbiguousSoloSave()


def digest(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def handle(pid, req, device):
    """Called under PlayerDB.packet. Local grants and play do not need pairing."""
    now = int(time.time())
    codes = db.data.setdefault("pairing_codes", {})
    for key in tuple(codes):
        if codes[key]["expires"] <= now:
            del codes[key]
    if pid == 80005:
        if not db.get_character_sn_if_any(device):
            return {"error_code": 106}
        for key in tuple(codes):
            if codes[key]["owner"] == device:
                del codes[key]
        while True:
            code = str(10_000_000 + secrets.randbelow(90_000_000))
            if digest(code) not in codes:
                break
        codes[digest(code)] = {"expires": now + 600, "owner": device}
        return {"error_code": 0, "code": code}
    candidate = req.get("android_uid") or req.get("device_uid")
    if candidate != device or db.get_character_sn_if_any(device):
        return {"error_code": 130}
    code = req.get("code")
    if not isinstance(code, str) or digest(code) not in codes:
        return {"error_code": 131}
    source = codes.pop(digest(code))["owner"]
    if not db.get_character_sn_if_any(source):
        return {"error_code": 131}
    db.data.setdefault("paired_devices", {})[device] = source
    return {"error_code": 0}
