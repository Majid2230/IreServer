"""Offline encrypted session recovery test for a single disposable iretest backup.

Run with the server's Python dependencies from the repository root:
    python -B scripts/rehearse_recovery.py path/to/disposable.json [--rollback]

Each login uses a new interpreter and the in-process Flask test client. Time
is fixed to the saved login to isolate recovery from daily resets and expired
mail. The optional rollback tests only the pinned old storage implementation
on the temporary copy. It does not switch the running server or Git checkout.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

if __package__:
    from . import save_check
else:
    import save_check

PREVIOUS = "2fa5b2070286d3d378bb4ad7afb3ed4e11f80621"
LOADER_SHA256 = "2cdfc7ecf571f8955c7057d4c9bf47566b128b6e7b94303d9a02bc35e6e629fa"


def _previous_loader(directory):
    """Only execute the reviewed loader, from local objects without lazy fetch."""
    directory.mkdir(mode=0o700)
    for name in ("player_db.py", "inventorydata/SystemData_InventorySlot.txt",
                 "SystemData_Inventory.zip"):
        try:
            data = subprocess.check_output(
                ["git", "--no-replace-objects", "cat-file", "blob", PREVIOUS + ":" + name],
                cwd=save_check.ROOT, stderr=subprocess.DEVNULL, timeout=10,
                env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""))
        except (subprocess.SubprocessError, OSError):
            raise ValueError("The pinned local Git revision is unavailable") from None
        if name == "player_db.py" and hashlib.sha256(data).hexdigest() != LOADER_SHA256:
            raise ValueError("Unexpected previous loader checksum")
        target = directory / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(data)
    return directory


def _test_player(data):
    players = data["players"]
    if len(players) != 1:
        raise ValueError("Expected only the disposable test character")
    uid, player = next(iter(players.items()))
    if (player.get("character_name") != "iretest" or not player.get("character_sn")
            or player.get("udid") != uid or not player.get("inventory")
            or not player.get("last_login")):
        raise ValueError("Expected a playable disposable test character")
    return uid, player


def _visible_posts(player):
    # 80701 displays the first attachment. Storage fidelity covers the others.
    cards = {}
    for post in player.get("posts", []):
        expiry = post.get("expire_at", 0)
        if post.get("is_attach_received") or (expiry and expiry <= player["last_login"]):
            continue
        item = (post.get("items") or [{}])[0]
        index = item.get("item_index", 0)
        kind = 4 if index else 2 if post.get("gem") else 3 if post.get("bone") else 1
        amount = item.get("item_count") or post.get("gem") or post.get("bone") or post.get("gold", 0)
        cards[post["post_sn"]] = (kind, index, amount)
    return cards


def _protocol_probe(toggle):
    """Executed only inside a short-lived child with a private database path."""
    path = Path(os.environ["IRE_DB_PATH"])
    uid, saved = _test_player(json.loads(path.read_bytes()))
    sys.path.insert(0, str(save_check.ROOT / "tests"))
    # Import with the copy selected before the test fixture imports the service.
    import ire_server
    from test_server import EncryptedBMNet
    from QuestsHandlers.quests_handler import quests
    from WorldUtilities.item_handler import _item_master

    case = EncryptedBMNet()
    case.setUpClass()
    case.assertIs(case.db, ire_server.playerdb)
    case.assertEqual(Path(case.db.path), path)
    with patch("time.time", return_value=saved["last_login"]):
        client, login = case.login(uid)
        case.assertEqual(login["character_sn"], saved["character_sn"])
        profile = case.profile(client)
        expected_player = save_check.expected_progression(saved)
        for field in ("character_sn", "character_name", "character_level", "character_exp"):
            case.assertEqual(profile[field], expected_player[field])
        for currency in ("gem", "gold", "bone", "mileage"):
            case.assertEqual(profile["character_" + currency], saved["currency"][currency])
        slots = saved["inventory"]
        case.assertEqual(profile["equipped_items"],
                         [s["item_index"] for s in slots if s.get("item_state") == 1])
        inventory = case.send(client, 80203)["inven_data"]
        actual = {item["inven_sn"]: item for item in inventory}
        case.assertEqual(len(inventory), len(slots))
        case.assertEqual(set(actual), {s["inven_sn"] for s in slots})
        for slot in slots:
            wire = actual[slot["inven_sn"]]
            # 80203 pads legacy equipment to the current template minimum.
            # Check every saved socket and only the exact empty suffix. The
            # separate storage fidelity check still compares the raw inventory.
            minimum = (_item_master(slot["item_index"]) or {}).get("MinShardSlot", 0)
            sockets = slot.get("items_socket", [])
            case.assertEqual(wire["items_socket"], sockets + [
                {"socket_arr": pos, "socket_index": 0, "isfree": True}
                for pos in range(len(sockets) + 1, minimum + 1)])
            for key in ("item_index", "item_count", "item_state", "is_lock", "item_level",
                        "item_type", "item_exp", "awake_count", "trust_count", "bonusattack",
                        "bonuselement", "bonusabnormal", "transcendence_exp",
                        "transcendence_level", "items_skill"):
                if key in slot:
                    case.assertEqual(wire[key], slot[key])

        progress = saved["quests"]
        expected = {}
        for key, cleared in progress["cleared_map"].items():
            if cleared:
                index, level = key.split(":")
                row = quests.by_key[int(index), int(level)]
                if row["quest_type"].upper() in ("PROLOGUE", "NORMAL", "STORYQUEST"):
                    expected[key] = progress["best_rank"].get(index, {}).get(level) or 5
        ranks = {str(q["quest_index"]) + ":" + str(r["quest_level"]): r["clear_Rank"]
                 for q in case.send(client, 80409)["quest_info"] for r in q["clear_rank_info"]}
        case.assertEqual(ranks, expected)

        # An empty mailbox would cause 80701 to seed welcome mail.
        if saved.get("posts"):
            mail = case.send(client, 80701)["post_list"]
            cards = {p["post_sn"]: (p["attach_type"], p["attach_item_index"], p["attach_item_count"])
                     for p in mail}
            case.assertEqual(len(mail), len(cards))
            case.assertEqual(cards, _visible_posts(saved))
        if toggle:
            first = slots[0]
            reply = case.send(client, 80257, inven_sn=first["inven_sn"], islock=not first["is_lock"])
            case.assertEqual(reply["is_lock"], not first["is_lock"])


def _login_copy(path, toggle):
    expected = json.loads(path.read_bytes())
    _, player = _test_player(expected)
    if toggle:
        first = player["inventory"][0]
        first["is_lock"] = not first["is_lock"]
    try:
        save_check._run_isolated(path, "from scripts.rehearse_recovery import _protocol_probe\n"
                                 f"_protocol_probe({bool(toggle)})")
    except subprocess.SubprocessError:
        raise ValueError("Encrypted session verification failed. Check server dependencies and backup.") from None
    save_check.check_fidelity(expected, json.loads(path.read_bytes()))


def rehearse(raw, rollback=False):
    with tempfile.TemporaryDirectory() as tmp:
        copy = save_check.snapshot(raw, Path(tmp))
        original = json.loads(copy.read_bytes())
        _test_player(original)
        save_check._reload_copy(copy)
        _login_copy(copy, True)
        if rollback:
            save_check._reload_copy(copy, _previous_loader(Path(tmp) / "previous"))
            save_check._reload_copy(copy)
        _login_copy(copy, True)
        _login_copy(copy, False)
        recovered = copy.read_bytes()
        save_check.check_fidelity(original, json.loads(recovered))
        result = save_check.inspect_save(recovered)
        result.pop("sha256")
        result.update(encrypted_logins=3, lock_round_trip=True,
                      rollback_storage=PREVIOUS[:7] if rollback else None)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument("--rollback", action="store_true",
                        help="also round-trip through the pinned local storage revision")
    args = parser.parse_args()
    try:
        report = rehearse(args.backup.read_bytes(), args.rollback)
    except (OSError, TypeError, KeyError, ValueError) as error:
        if type(error) is ValueError:
            sys.exit(str(error))
        sys.exit("The disposable backup could not be verified")
    print("Offline recovery passed", json.dumps(report))
