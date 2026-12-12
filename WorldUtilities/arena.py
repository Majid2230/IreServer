"""Local lobby coin allowance and end-of-match result. Transport is separate."""
import json
from pathlib import Path
import time

from player_db import db
from .item_handler import build_inventorydata

RULES = {r["Type"]: r for r in json.loads((Path(__file__).resolve().parents[1] /
                                          "DB_Data/SystemData_Arena.json").read_text())}


def handle(pid, req, udid):
    day, elapsed = divmod(int(time.time()), 86400)
    p = db.get_player(udid)
    limit = RULES[1]["RewardLimitPerDay"]
    state = p.get("arena", {})
    if state.get("day") != day:
        state = p["arena"] = {"day": day, "remaining": limit}
    if pid == 85101:
        state["lobby"] = True
        return dict(error_code=0, remain_sec=86400-elapsed, remain_coin=state["remaining"])
    match = RULES.get(int(req.get("match_type", 0)))
    if not match or not state.get("lobby") or not isinstance(req.get("is_win"), bool):
        return {"error_code": 9999}
    state["lobby"] = False
    amount = min(match["WinRewardAmount" if req["is_win"] else "LoseRewardAmount"], state["remaining"])
    item = db.add_item(udid, match["RewardIndex"], amount) if amount else {}
    state["remaining"] -= amount
    data = build_inventorydata(item)
    data["get_item_count"] = amount
    return dict(error_code=0, get_item=data, achieve_update_datas=[])
