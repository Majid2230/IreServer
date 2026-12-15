"""Read-only local viewer of the in-game virtual shop balance."""
import os
import re

from flask import Blueprint, abort, request

from . import budget
from player_db import db

local = Blueprint("shop_balance", __name__)


@local.get("/local-budget")
def solo_budget():
    # The Mac viewer runs inside the edition's private loopback network.
    if (os.environ.get("IRE_EDITION_SOLO") != "1" or os.environ.get("IRE_SOLO") != "1"
            or request.remote_addr != "127.0.0.1"
            or not re.fullmatch(r"127\.0\.0\.1(:\d+)?", request.host)):
        abort(404)
    with db.lock:
        db._maybe_reload()
        created = [p for p in db.data["players"].values() if int(p.get("character_sn", 0)) > 0]
        if len(created) != 1:
            return "", 204
        return budget.balance(created[0])
