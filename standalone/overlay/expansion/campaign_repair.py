"""Once-only offline deliveries and the legacy NG+5 replay."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from .field_parcel import (STAMP, CREDIT_STAMP, BUNDLE_STAMP, GEM_STAMP, AMBER_STAMP,
                           WINTER_STAMP, RIFT_STAMP, RELIC_STAMP, FERONIA_STAMP, FORGE_STAMP, _fits)

KEY = "campaign_repair_69"
AMBER = 97202
GIFT = "gem_gift_70"
UPDATE_GIFT = "update_gift_82"
MEMORY_II = 97751
GATES = {20035: 1, 20063: 2}
CLAIM_MARKERS = (CREDIT_STAMP, BUNDLE_STAMP, GEM_STAMP, AMBER_STAMP,
                 WINTER_STAMP, RIFT_STAMP, RELIC_STAMP, FERONIA_STAMP, FORGE_STAMP)
STAGES = range(20001, 20064)
CYCLE = {f"{i}:6" for i in STAGES}


def gates(player):
    return player.get(KEY, {}).get("rift_access", 0)


def retained(player, index, level):
    return level == 6 and bool(gates(player) & GATES.get(index, 0))


def _extract(values):
    archived = {}
    if isinstance(values, dict):
        for key in list(values):
            if str(key).strip() in CYCLE:
                archived[key] = values.pop(key)
            elif str(key).isdigit() and int(key) in STAGES and isinstance(values[key], dict):
                levels = values[key]
                if "6" in levels:
                    archived[key] = {"6": levels.pop("6")}
                    if not levels:
                        del values[key]
    return archived


def receipt_path(db, owner):
    # owner is the saved account after local_devices.owner has resolved
    # replacements and aliases. Character serials can repeat across saves.
    token = hashlib.sha256(owner.encode("utf-8")).hexdigest()
    source = Path(db.path)
    return source.with_name(f".{source.name}.{KEY}.{token}.json")


def received(db, owner, key):
    try:
        receipt = json.loads(receipt_path(db, owner).read_text(encoding="utf-8"))
        return not isinstance(receipt, dict) or key in receipt
    except FileNotFoundError:
        return False
    except (ValueError, OSError):
        return True


def login(db, owner, player):
    """Stage an account receipt. The player file is the atomic source of truth."""
    path = receipt_path(db, owner)
    blocked = False
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(receipt, dict) or
                (receipt.get("new") is not True and
                 (receipt.get("amber") != 6 or type(receipt.get("rift_access")) is not int
                  or receipt["rift_access"] not in range(4)))):
            raise ValueError("Unrecognized campaign receipt")
    except FileNotFoundError:
        receipt = None
    except (ValueError, OSError):
        # A damaged receipt must not block login or authorize another grant.
        # Keep the existing player marker, if present, to repair the receipt.
        blocked = True
        receipt = None if KEY in player else {"new": True}
    if KEY not in player:
        if receipt is None:
            repair(db, owner, player)
        else:
            # A pre-repair player file was restored over a newer installation.
            # Preserve its inventory and campaign as they are.
            player[KEY] = {k:v for k,v in receipt.items() if k not in (GIFT, STAMP, *CLAIM_MARKERS, UPDATE_GIFT)}
    # An Edition 69/early 70 save may have the Amber award already.
    # This gift is independent. Recover its claim from either local record.
    if GIFT not in player:
        if blocked or (receipt is not None and GIFT in receipt):
            player[GIFT] = 1000 if (receipt or {}).get(GIFT) == 1000 else 0
        else:
            db.adjust_currency(owner, gem=1000)
            player[GIFT] = 1000
    if STAMP not in player and (blocked or (receipt is not None and STAMP in receipt)):
        # A restored profile must not replay a delivery. Never restore its contents.
        player[STAMP] = {}
    for marker in CLAIM_MARKERS:
        if blocked or (receipt is not None and marker in receipt):
            player[marker] = True
    # The apology is independent of account age and the campaign replay.
    # The player marker and both currencies commit in this login transaction.
    if UPDATE_GIFT not in player:
        if not blocked and UPDATE_GIFT not in (receipt or {}):
            db.adjust_currency(owner, gold=1_000_000, gem=2_000)
            player[UPDATE_GIFT] = "pending_memory"
        else:
            player[UPDATE_GIFT] = True
    if player[UPDATE_GIFT] == "pending_memory":
        # Merge with an unlocked stack or leave a slot free for battle loot.
        # A full bag can collect on its next login without repaying currency.
        bag = dict(inventory=player["inventory"], inven_index=player["inven_index"]-1)
        if _fits(bag, {MEMORY_II: 30}):
            db.add_item(owner, MEMORY_II, 30, whole_stack=True)
            player[UPDATE_GIFT] = True
    stage_receipt(db, owner, player, receipt)


def stage_receipt(db, owner, player, receipt=None):
    path = receipt_path(db, owner)
    record = player[KEY]
    # Do not duplicate quest history, name, device ID or inventory in this file.
    summary = ({"amber": 6, "rift_access": gates(player)}
               if record.get("amber") == 6 else {"new": True})
    summary[GIFT] = player[GIFT]
    for key in (STAMP, *CLAIM_MARKERS, UPDATE_GIFT):
        # A different delivery must never erase an earlier receipt after restore.
        if key in player or (key in receipt if receipt is not None else received(db, owner, key)):
            summary[key] = True
    if receipt != summary:
        db._campaign_receipt = (str(path), json.dumps(summary, separators=(",", ":")))


def repair(db, key, player):
    """Run only inside login's packet, before the client reads camp or inventory."""
    if KEY in player or not player.get("character_sn"):
        return
    q = player["quests"]
    record = {"amber": 6}
    old = {}
    record["rift_access"] = sum(bit for i, bit in GATES.items()
                                if q["cleared_map"].get(f"{i}:6"))
    for name in ("cleared_map", "best_rank", "best_star", "try_count", "clear_count", "fail_count", "cleared"):
        values = q.get(name)
        if isinstance(values, list):
            removed = [_extract(entry) for entry in values]
            if any(removed):
                old[name] = removed
        else:
            removed = _extract(values)
            if removed:
                old[name] = removed
    active = q.get("active") or {}
    battle = player.get("battle") or {}
    # An old sixth-cycle result must not skip stages on the new run.
    # Leave every unrelated battle and paid entry untouched.
    if (battle.get("mode") in (None, "campaign")
            and active.get("quest_index") in STAGES
            and active.get("campaign_level", active.get("quest_level")) == 6):
        old["active"] = deepcopy(active)
        q["active"] = None
        if battle.get("mode") == "campaign":
            old["battle"] = player.pop("battle")
    if old:
        record["previous"] = old
    player[KEY] = record
    db.add_item(key, AMBER, 6)
