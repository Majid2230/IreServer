"""Offline deliveries. The client cannot choose the reward or its amount."""
from copy import deepcopy
from hashlib import sha256
from hmac import compare_digest
import random

from . import world_rules

STAMP = "field_parcel_1"
FORGE_STAMP = "forge_parcel_106"
FORGE_ITEMS = {39255: 6, 56605: 6}
_FORGE_VERIFIER = "e3340d011017a1499ded50613592747731d38866bb4d4036bef57004466279b3"
FERONIA_STAMP = "feronia_relic_v_105"
FERONIA_ITEMS = {97764: 2, 97251: 500, 97250: 50}
_FERONIA_VERIFIER = "649559f85aa09a5f8634dfc573aced35a4917d9d6f5ec7ab47b1999b23615885"
RELIC_STAMP = "relic_parcel_105"
RELIC_CENTS = 100_000
RELIC_ITEMS = {97765: 2, 163325: 10}
_RELIC_VERIFIER = "e32c6e0de8c6a429c2acb4cd1e25e60e159030c3100f43b9553ed4e8340f403c"
RIFT_STAMP = "rift_parcel_94"
RIFT_GEMS, RIFT_CENTS = 5_000, 60_000
RIFT_ITEMS = {163076: 2, 163176: 2}
_RIFT_VERIFIER = "e289f392d4fffe5d97f7ce51b5d8b39eeb05e4288445034507280491003663b8"
WINTER_STAMP = "winter_parcel_88"
WINTER_ITEMS = {163025: 6, 163125: 6, 98860: 5, 98865: 5}
WINTER_GEMS, WINTER_GOLD = 3_000, 1_000_000
_WINTER_VERIFIER = "4619a7e34a26b45901c826df989587d4f3b0b20d57873053bc0da22f21172e26"
AMBER_STAMP = "amber_parcel_87"
AMBER_ITEMS = {97200: 999, 97201: 700, 97202: 500, 97203: 200}
_AMBER_VERIFIER = "f6d034bf3d55825980a66a6c0a964cf7ef13f463c628160c715d09daad2e7045"
GEM_STAMP = "gem_parcel_82"
_GEM_VERIFIER = "1a97cd934ba8775e81a820084348e87ba2bb420c8e0b5f85ad237ef5a474bcd4"
CREDIT_STAMP = "shop_credit_1"
CREDIT_CENTS = 50_000
BUNDLE_STAMP = "field_bundle_1"
BUNDLE_CENTS = 10_000
BUNDLE_ITEMS = {160040: 5, 160101: 5, 98801: 5}
_BUNDLE_VERIFIER = "912118c7cd7e1dee76b37d5a7e8e7bcc14a9b0878e283edd0869b1c89aa8c1b8"
_CREDIT_VERIFIER = "7162362bf92650933d7d64112f11ff7b51f3006f2490fed99db9eabb407633ba"
CONTENTS = {97761: 3, 97762: 1, 163076: 2, 163176: 2, 97203: 10}
CHESTS = {163076: world_rules.RIFT_WEAPONS, 163176: world_rules.RIFT_ARMOR}
_VERIFIER = "94955a725158bca9f12011ef2ed4f7d85cae16b211298b0286d998eeeefb8eab"


def bake(tables, csvs):
    # The ordinary portable boxes include other rarities and expedition sets.
    # Give the two finale pools separate, portable stacks.
    from . import gear
    items = {row["Index"]: row for row in tables["Item"]}
    rows = {int(row["Index"]): row for row in csvs["Item"]}
    for idx, category in ((39255, "Weapon"), (56605, "Armor")):
        row = rows[idx]
        if (row["Category"] != category or row["Grade"] != "30"
                or int(row["TranscendenceEXP"]) <= 0 or row["MaxCount"] != "1"):
            raise ValueError("Missing S+ transcendence material")
    labels = {row["Keyword"] for row in tables["Localize_EN"]}
    for idx, kind in ((163076, "Weapon"), (163176, "Armour")):
        if idx in items or str(idx) in labels:
            raise ValueError("Duplicate box ID")
        pool = CHESTS[idx]
        if len(pool) != len(set(pool)) or any(
                rows[i]["Rarity"] != "OtherWorldly" or int(rows[i]["Grade"]) != 30
                or rows[i]["Category"] != ("Armor" if kind == "Armour" else kind)
                for i in pool):
            raise ValueError("Unexpected finale reward")
        item = deepcopy(items[idx-1])
        item.update(Index=idx, Localize=str(idx), Rarity="OtherWorldly")
        gear._emit(tables, csvs, rows[idx-1], item, "Rift " + kind + " Box",
                   f"Appraise for one S+ MAX Otherworldly Rift {kind.lower()} from the NG+5 finale.", labels)


def _claim_key(packet):
    if set(packet) != {"profile", "character", "proof"}:
        return None
    proof = packet["proof"]
    if not isinstance(proof, str) or len(proof) != 64 or not proof.isascii():
        return None
    check = sha256(b"ire/offline/verify/1/" + proof.encode("ascii")).hexdigest()
    if compare_digest(check, _FORGE_VERIFIER):
        return FORGE_STAMP
    if compare_digest(check, _FERONIA_VERIFIER):
        return FERONIA_STAMP
    if compare_digest(check, _RELIC_VERIFIER):
        return RELIC_STAMP
    if compare_digest(check, _RIFT_VERIFIER):
        return RIFT_STAMP
    if compare_digest(check, _WINTER_VERIFIER):
        return WINTER_STAMP
    if compare_digest(check, _AMBER_VERIFIER):
        return AMBER_STAMP
    if compare_digest(check, _GEM_VERIFIER):
        return GEM_STAMP
    if compare_digest(check, _BUNDLE_VERIFIER):
        return BUNDLE_STAMP
    if compare_digest(check, _CREDIT_VERIFIER):
        return CREDIT_STAMP
    if compare_digest(check, _VERIFIER):
        return STAMP
    return None


def _fits(player, contents):
    from player_db import _item_stack_limit, _item_is_unique_equipment
    items = player["inventory"]
    extra = 0
    for idx, count in contents.items():
        if _item_is_unique_equipment(idx):
            extra += count
            continue
        cap = _item_stack_limit(idx)
        if cap < count:
            raise ValueError("Incomplete item catalog")
        # This mirrors add_item(whole_stack=True), including the lock check.
        if not any(row["item_index"] == idx and not row.get("item_state")
                   and not row.get("is_lock") and row["item_count"] + count <= cap for row in items):
            extra += 1
    return extra <= max(0, player["inven_index"] - len(items))


def _winter_reply(currency, granted):
    # Replay the saved balances if a successful response was interrupted.
    return f"8|{int(granted)}|{currency['gem']}|{currency['gold']}"


def _rift_reply(currency, granted):
    return f"10|{int(granted)}|{currency['gem']}|{currency['gold']}"


def deliver(db, owner, player, packet):
    """Commit the selected reward and its marker together inside PlayerDB.packet."""
    from . import campaign_repair
    key = _claim_key(packet)
    if (not db._in_packet or type(packet.get("character")) is not int
            or packet["character"] != player.get("character_sn") or key is None
            or campaign_repair.KEY not in player or campaign_repair.GIFT not in player):
        return "0"
    # Check the auxiliary receipt too if a pre-delivery player file was restored.
    if key in player or campaign_repair.received(db, owner, key):
        if key == RIFT_STAMP:
            return _rift_reply(player["currency"], False)
        if key == WINTER_STAMP:
            return _winter_reply(player["currency"], False)
        if key == GEM_STAMP:
            return "6|0|" + str(player["currency"]["gem"])
        return "2"
    if key == GEM_STAMP:
        balance = db.adjust_currency(owner, gem=8_000)
        player[key] = True
        campaign_repair.stage_receipt(db, owner, player)
        return "6|8000|" + str(balance["gem"])
    if key == CREDIT_STAMP:
        from Shop_Handler import budget
        total = budget.credit(player, CREDIT_CENTS)
        player[CREDIT_STAMP] = True
        campaign_repair.stage_receipt(db, owner, player)
        return "4|" + budget.dollars(CREDIT_CENTS) + "|" + budget.dollars(total)
    if key == WINTER_STAMP:
        # Both counters are signed Int32 fields in the Unity client.
        if (player["currency"]["gold"] > 2147483647 - WINTER_GOLD or
                player["currency"]["gem"] > 2147483647 - WINTER_GEMS):
            return "9"
    if key == RIFT_STAMP and player["currency"]["gem"] > 2147483647 - RIFT_GEMS:
        return "9"
    contents = {FORGE_STAMP: FORGE_ITEMS, FERONIA_STAMP: FERONIA_ITEMS,
                RIFT_STAMP: RIFT_ITEMS, AMBER_STAMP: AMBER_ITEMS, BUNDLE_STAMP: BUNDLE_ITEMS,
                WINTER_STAMP: WINTER_ITEMS, RELIC_STAMP: RELIC_ITEMS}.get(key, CONTENTS)
    if not _fits(player, contents):
        return "3"
    from player_db import _item_is_unique_equipment
    for idx, count in contents.items():
        unique = _item_is_unique_equipment(idx)
        for _ in range(count if unique else 1):
            amount = 1 if unique else count
            slot = db.add_item(owner, idx, amount, whole_stack=True)
            if not slot or slot["item_index"] != idx or slot["item_count"] < amount:
                raise ValueError("Incomplete delivery")
    if key in (FORGE_STAMP, FERONIA_STAMP):
        if key == FERONIA_STAMP:
            from .salvage import normalize_inventory
            normalize_inventory(player["inventory"])
        player[key] = True
        result = "13" if key == FORGE_STAMP else "12"
    elif key == RIFT_STAMP:
        # Leave any older parcel's reserved rolls and receipt intact. Each
        # stack has the same S+ pool, but a separate one-time grant marker.
        from Shop_Handler import budget
        currency = db.adjust_currency(owner, gem=RIFT_GEMS)
        budget.credit(player, RIFT_CENTS)
        player[key] = True
        result = _rift_reply(currency, True)
    elif key == WINTER_STAMP:
        currency = db.adjust_currency(owner, gem=WINTER_GEMS, gold=WINTER_GOLD)
        player[key] = True
        result = _winter_reply(currency, True)
    elif key == AMBER_STAMP:
        player[key] = True
        result = "7"
    elif key in (BUNDLE_STAMP, RELIC_STAMP):
        # Save the boxes, wallet credit and single-use marker in one packet.
        from Shop_Handler import budget
        code, amount = ("11", RELIC_CENTS) if key == RELIC_STAMP else ("5", BUNDLE_CENTS)
        total = budget.credit(player, amount)
        player[key] = True
        result = "|".join((code, budget.dollars(amount), budget.dollars(total)))
    else:
        # Store the two finale pairs now so selling one cannot reroll its mate.
        player[key] = {str(idx): random.sample(pool, 2) for idx, pool in CHESTS.items()}
        result = "1"
    campaign_repair.stage_receipt(db, owner, player)
    return result
