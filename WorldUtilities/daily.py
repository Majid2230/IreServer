"""Android 2.5.1 login calendars and camp tutorial supplies.

The client only displays the calendars. It has no attendance claim request.
Credit the displayed currencies at login, separate from starter and
subscription mail. Calendar rollover uses player_db's existing UTC day.
"""
from collections import Counter
import csv
from functools import lru_cache
import os
from pathlib import Path

from player_db import DEFAULT_WEAPON_BY_TYPE, db
from .item_handler import (_disassemble_entry, _item_master, _material_exp, _recipe_table,
                           _upgrade_cost, _upgrade_next, item_type_num_for_index)


@lru_cache(maxsize=1)
def calendar():
    directory = os.environ.get("IRE_DB_DATA_DIR", Path(__file__).resolve().parents[1] / "DB_Data")
    result = {"Attendance": {}, "LeteGift": {}}
    with Path(directory, "SystemData_AttendanceEvent.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            group = result[row["EventType"]]
            day = int(row["Day"])
            # LoginEvent and LeteGiftSection use RewardIndex only for type
            # 4 (Item). Several type 2 (Gem) records have nonzero indices.
            kind = {1: "gold", 2: "gem"}[int(row["RewardType"])]
            value, bonus = int(row["RewardAmount"]), int(row["Mileage"])
            if day in group or value <= 0 or bonus < 0:
                raise ValueError("Invalid attendance reward")
            group[day] = {kind: value, "mileage": bonus}
    if set(result["Attendance"]) != set(range(1, 31)) or set(result["LeteGift"]) != set(range(1, 8)):
        raise ValueError("Incomplete 2.5.1 attendance calendar")
    return result


def mark_login(udid):
    """Called inside db.packet after verifying or creating the character."""
    player = db.get_player(udid)
    stats = db.mark_login(udid)
    today = player["last_login"] // 86400
    state = player.get("calendar")
    if state is None:
        # Upgrade the old cumulative counter without repaying historical
        # days. Existing players who logged in today resume tomorrow.
        visits = stats["attend_count"]
        first = stats["is_today_first_login"]
    else:
        first = today > state["last_day"]
        visits = state["visits"] + int(first)
        today = max(today, state["last_day"])
    # Local rule: Attendance cycles after 30 visits. LeteGift ends after
    # seven. Player.IsLeteGift treats even day 0 as active, so return 8.
    attendance, lete = (visits - 1) % 30 + 1, min(visits, 8)
    if first:
        rewards = calendar()
        credit = Counter(rewards["Attendance"][attendance])
        credit.update(rewards["LeteGift"].get(lete, {}))
        db.adjust_currency(udid, **credit)
    player["calendar"] = dict(last_day=today, visits=visits)
    player["counters"].update(attend_count=attendance, lete_count=lete)
    player["flags"]["is_today_first_login"] = first
    camp_tutorial_index(player)
    return dict(is_today_first_login=first, attend_count=attendance, lete_count=lete)


# Req_TutorialStart has no index. CampMgr follows a chain locally from
# the first-clear event returned by 82507. These four actions require
# inventory. Extra calls for other steps in the same chain are normal.
# Map the saved first-clear event to its stage and guided action.
_GUIDES = {187005: (20001, 187010), 187060: (20003, 187070),
           187090: (20004, 187110), 187173: (20007, 187173)}


def _target(player, action):
    # InventoryMgr.SortByGrade orders equipped items by type. CampMgr
    # skips the armour lesson altogether when any equipped armour is G5+.
    category = "Armor" if action == 187173 else "Weapon"
    equipped = [slot for slot in player["inventory"] if slot.get("item_state")
                and (_item_master(slot["item_index"]) or {}).get("Category") == category]
    if not equipped or (action == 187173 and any(_item_master(i["item_index"])["Grade"] >= 5
                                               for i in equipped)):
        return None
    target = min(equipped, key=lambda i: item_type_num_for_index(i["item_index"]))
    info = _item_master(target["item_index"])
    if action == 187010 and (info["Grade"] >= 5 or not _upgrade_next(target["item_index"])):
        return None
    if action == 187110 and (info["Grade"] != 5 or not info["ComposeIndex"] or target.get("is_lock")):
        return None
    return target


def challenge_claimed(player):
    # AchievementTabControl highlights the first claimable Permanent entry.
    # Its reward can be different from the quest-specific achievement.
    if (player["tutorial"].get("index") in (187030, 187040)
            and player["quests"]["cleared_map"].get("20002:1")):
        from QuestsHandlers.world_handler import EVF
        player["tutorial"]["index"] = EVF.next_index(187040)


def camp_tutorial_index(player, *, started=False):
    """Resume after the last completed action, including on the first camp visit."""
    tut = player["tutorial"]
    event = tut.get("index", 0)
    if event in (187440, 187441, 187442) and player["quests"]["cleared_map"].get("20063:1"):
        from QuestsHandlers import encounters
        # CampMgr keeps 187440 -> 187441/2 locally after 80411. Skip has no
        # packet, so acknowledge the presentation once without opening the box.
        # Old saves can still point at the altar after appraising the 163015
        # from first-clear package 135030. Leave unopened first visits alone.
        if encounters.solo() and (started or not any(
                slot["item_index"] == 163015 and slot["item_count"] > 0 for slot in player["inventory"])):
            tut["index"] = 0
        return tut["index"]
    if event in (187030, 187040):
        # Repair saves created before the successful claim advanced the cursor.
        if player.get("achievements", {}).get("123349", {}).get("finished"):
            challenge_claimed(player)
        return tut["index"]
    if event not in _GUIDES:
        return event
    stage, action = _GUIDES[event]
    if not player["quests"]["cleared_map"].get(f"{stage}:1"):
        return event
    target = _target(player, action)
    progress = tut.get("supplied", {}).get(str(event))
    if target:
        if not progress:
            return event
        # UpgradeConfirm repeats weapon reinforcement until the grade cap.
        # The serial survives a partial upgrade, while item_index changes.
        if action == 187010 and target["inven_sn"] == progress["sn"]:
            return event
        # Any of several identical unequipped starters may sort first on
        # Android. A single disassembly removes one of those serials.
        tracked = progress.get("spares", [progress["sn"]])
        unchanged = {i["inven_sn"] for i in player["inventory"] if i["item_index"] == progress["index"]}
        if unchanged.issuperset(tracked):
            return event
    from QuestsHandlers.world_handler import EVF
    tut["index"] = EVF.next_index(action)
    return tut["index"]


def _reinforce(slot, armor):
    index = slot["item_index"]
    entry = _item_master(index)
    if entry["Grade"] >= 5 or not _upgrade_next(index):
        return {}
    # The local starter supply uses this equipment's own disassembly
    # material. UpgradeConfirm.AutoSelect repeats until the weapon reaches
    # grade 5. The armor overlay advances after one upgrade.
    stone = _disassemble_entry(index)["reward_idx"]
    xp = -slot.get("item_exp", 0)
    while _upgrade_next(index):
        xp += _upgrade_cost(index)
        index = _upgrade_next(index)
        if armor:
            break
    unit = _material_exp(stone)
    return {stone: (xp + unit - 1) // unit}


def tutorial_start(udid):
    from QuestsHandlers import encounters
    player = db.get_player(udid)
    tut = player["tutorial"]
    event = camp_tutorial_index(player, started=True)
    response = dict(error_code=0, item_list=[])
    if event not in _GUIDES or str(event) in tut.get("supplied", {}):
        return response
    stage, action = _GUIDES[event]
    if not player["quests"]["cleared_map"].get(f"{stage}:1"):
        return response
    inventory = player["inventory"]
    available = Counter()
    for slot in inventory:
        if not slot.get("item_state") and not slot.get("is_lock"):
            available[slot["item_index"]] += slot["item_count"]
    armor = action == 187173
    target = _target(player, action)
    if not target:
        return response
    index = target["item_index"]
    if action in (187010, 187173):
        required = _reinforce(target, armor)
    elif action == 187070:
        # InventoryTabControl filters unequipped candidates by weapon type
        # to exactly the corresponding grade-one starter.
        index = DEFAULT_WEAPON_BY_TYPE[item_type_num_for_index(index)]
        required = {index: 1}
    else:
        info = _item_master(index)
        recipe = _recipe_table()[info["ComposeIndex"]]
        required = {m["Index"]: m["Value"] for m in recipe["Materials"]}
        # ComposeConfirm accepts another unlocked weapon of the same grade.
        spares = sum(n for i, n in available.items() if (_item_master(i) or {}).get("Category") == "Weapon"
                     and _item_master(i)["Grade"] == info["Grade"])
        required[index] = max(0, info["Compose"] - 1 - spares) + available[index]
    if not required:
        return response
    missing = [dict(item_index=i, item_count=n - available[i]) for i, n in required.items() if n > available[i]]
    response["item_list"] = encounters.grant(udid, missing)
    progress = dict(sn=target["inven_sn"], index=target["item_index"])
    if action == 187070:
        spares = [i["inven_sn"] for i in inventory if i["item_index"] == index
                  and not i["item_state"] and not i["is_lock"]]
        progress = dict(sn=spares[0], index=index, spares=spares)
    tut.setdefault("supplied", {})[str(event)] = progress
    return response
