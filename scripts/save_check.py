"""Local backup and non-destructive recovery rehearsal for the Ire Docker service."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def inspect_save(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("players"), dict):
        raise ValueError("No Ire player table")
    characters = slots = equipped = locked = clears = unclaimed = 0
    serials = set()
    for player in data["players"].values():
        if not isinstance(player, dict):
            raise ValueError("Invalid player")
        if type(player.get("character_sn", 0)) is not int:
            raise ValueError("Invalid character serial")
        if player.get("character_sn"):
            if player["character_sn"] in serials:
                raise ValueError("Duplicate character serial")
            serials.add(player["character_sn"])
            characters += 1
        inventory = player.get("inventory", [])
        if not isinstance(inventory, list) or not all(isinstance(item, dict) for item in inventory):
            raise ValueError("Invalid inventory")
        if any(type(item.get("inven_sn")) is not int or item["inven_sn"] <= 0 for item in inventory):
            raise ValueError("Invalid inventory serial")
        if len(inventory) != len({item["inven_sn"] for item in inventory}):
            raise ValueError("Duplicate inventory serial")
        quests = player.get("quests", {})
        if not isinstance(quests, dict) or not isinstance(quests.get("cleared_map", {}), dict):
            raise ValueError("Invalid quest progress")
        posts = player.get("posts", [])
        if not isinstance(posts, list) or not all(isinstance(post, dict) for post in posts):
            raise ValueError("Invalid reward mail")
        if not isinstance(player.get("currency", {}), dict):
            raise ValueError("Invalid balances")
        slots += len(inventory)
        equipped += sum(item.get("item_state") == 1 for item in inventory)
        locked += sum(bool(item.get("is_lock")) for item in inventory)
        clears += sum(map(bool, quests.get("cleared_map", {}).values()))
        unclaimed += sum(not post.get("is_attach_received") for post in posts)
    return dict(characters=characters, slots=slots, equipped=equipped, locked=locked,
                clears=clears, unclaimed_posts=unclaimed, sha256=hashlib.sha256(raw).hexdigest())


def snapshot(raw, folder):
    summary = inspect_save(raw)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S-%fZ")
    path = folder / ("ire-" + stamp + ".json")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    if inspect_save(path.read_bytes()) != summary:
        raise ValueError("Backup verification failed")
    return path


def expected_progression(original):
    """Calculate the exact allowed XP conversion without reading a live database."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from expansion import progression
    with (ROOT / "DB_Data/SystemData_Player.csv").open(encoding="utf-8-sig") as source:
        starts = tuple(int(row["Start_Exp"]) for row in csv.DictReader(source))
    expected = original.copy()
    progression.migrate(expected, starts)
    return expected


def check_fidelity(before, after):
    """Check saved values, allowing migration to add previously missing defaults."""
    if before["players"].keys() != after["players"].keys():
        raise ValueError("Recovery changed the player table")
    for field in ("guilds", "next_guild_sn", "next_crack_sn"):
        if field in before and (field not in after or before[field] != after[field]):
            raise ValueError("Recovery changed " + field)
    for key, original in before["players"].items():
        loaded = after["players"][key]
        if loaded.get("xp_curve") != original.get("xp_curve"):
            original = expected_progression(original)
        for field in ("xp_curve", "xp_legacy"):
            if original.get(field) != loaded.get(field):
                raise ValueError("Recovery changed " + field)
        # A login refreshes the Veteran counter from the actual level.
        # Permit only that precise change for a migrated, unfinished goal.
        if original.get("xp_legacy") and original.get("achievements") != loaded.get("achievements"):
            goals = original.get("achievements", {})
            veteran = goals.get("123700")
            if veteran and not veteran.get("finished"):
                changed = dict(veteran, count=original["character_level"])
                original = dict(original, achievements={**goals, "123700": changed})
        for field in ("udid", "character_sn", "character_name", "character_level",
                      "character_exp", "weapon_item_type", "currency", "inventory",
                      "next_inven_sn", "item_sets", "preset_slots", "posts",
                      "achievements", "boons", "calendar", "blood_records", "blood_start",
                      "battle", "dungeon_state", "current_boss", "world_bosses", "cracks",
                      "salvation", "plunder", "despair", "expedition", "exped_state",
                      "guild_sn", "guild_name", "guild_emblem", "guild_attend_at",
                      "guild_reward_level", "guild_supply_at", "guild_donated", "shop_purchases",
                      "collections"):
            if field in original and (field not in loaded or original[field] != loaded[field]):
                raise ValueError("Recovery changed " + field)
        if original.get("inventory_schema") == 2 and original.get("inven_index") != loaded.get("inven_index"):
            raise ValueError("Recovery changed inventory capacity")
        quests = loaded.get("quests", {})
        for field, value in original.get("quests", {}).items():
            if field not in quests or value != quests[field]:
                raise ValueError("Recovery changed quest progress")


def _run_isolated(path, code, module_dir=ROOT):
    # Keep child diagnostics (including player identifiers and packet data) private.
    env = {k: v for k, v in os.environ.items() if not k.startswith("IRE_")}
    env.update(IRE_DB_PATH=str(path), IRE_DB_DATA_DIR=str(module_dir / "DB_Data"),
               IRE_SOLO="1", IRE_TRACE="0")
    setup = "import os, sys\nos.umask(0o077)\nsys.path.insert(0, sys.argv[1])\n"
    subprocess.run([sys.executable, "-I", "-B", "-c", setup + code, str(module_dir)],
                   cwd=module_dir, env=env, check=True, capture_output=True, timeout=60)


def _reload_copy(path, module_dir=ROOT):
    before = json.loads(path.read_bytes())
    try:
        _run_isolated(path, """
from contextlib import nullcontext
from player_db import db
if db.path != os.environ["IRE_DB_PATH"]:
    raise RuntimeError("Wrong database")
with db.packet() if hasattr(db, "packet") else nullcontext():
    for key in db.list_players():
        db.get_player(key)
db._save()
expected = db.data
db.data = {}
db._load()
if db.data != expected:
    raise ValueError("Reload failed")
""", module_dir)
    except subprocess.SubprocessError:
        raise ValueError("The isolated database failed to reload") from None
    restored = path.read_bytes()
    inspect_save(restored)
    check_fidelity(before, json.loads(restored))


def rehearse(raw):
    """Normalize and reload a private copy. Never write to the supplied backup."""
    summary = inspect_save(raw)
    with tempfile.TemporaryDirectory() as tmp:
        path = snapshot(raw, Path(tmp))
        _reload_copy(path)
        restored = inspect_save(path.read_bytes())
        if any(summary[k] != restored[k] for k in ("characters", "slots")):
            raise ValueError("Recovery changed character or inventory totals")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path, nargs="?")
    args = parser.parse_args()
    if args.backup is None:
        cmd = ["docker", "compose", "exec", "-T", "server"]
        if subprocess.run(cmd + ["test", "-s", "/data/players.json"], cwd=ROOT).returncode != 0:
            sys.exit("No active save. Start the service and create a character first.")
        raw = subprocess.check_output(cmd + ["cat", "/data/players.json"], cwd=ROOT)
        path = snapshot(raw, ROOT / ".runtime/backups")
        print("Saved", path)
    else:
        raw = args.backup.read_bytes()
    summary = rehearse(raw)
    print("Checked a disposable copy", json.dumps(summary))
