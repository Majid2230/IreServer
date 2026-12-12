"""Walk the client campaign using simulated successes and a disposable save."""
import csv
import json
import os
from pathlib import Path
import tempfile

from replay import ROOT, check, packet_types


def rows(name):
    with (ROOT / "DB_Data" / f"SystemData_{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def main():
    names, schemas = packet_types()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["IRE_DB_PATH"] = str(Path(tmp, "campaign.json"))
        from ire_server import playerdb as db, bmnet_handle as handle
        assert db.path == os.environ["IRE_DB_PATH"]

        def call(pid, **data):
            with db.packet():
                response = handle(pid, data, {"udid": "journey"})
                assert response["error_code"] == 0, (pid, data, response["error_code"])
                errors = set()
                check(response, names[pid+1], schemas, errors, names[pid+1])
                assert not errors, errors
                return response

        def checked_history(expected):
            # WebController.cs response 80410 writes each index's highest
            # returned difficulty to CLEARQUEST, independently of its rank.
            history = call(80409)["quest_info"]
            highest = {}
            cleared = set()
            for quest in history:
                index = quest["quest_index"]
                assert index not in highest and quest["clear_rank_info"]
                for rank in quest["clear_rank_info"]:
                    level = rank["quest_level"]
                    assert rank["clear_Rank"] == 2 and (index, level) not in cleared
                    highest[index] = max(highest.get(index, 0), level)
                    cleared.add((index, level))
            if window and os.environ.get("IRE_ALTERNATE_CYCLE") == "1":
                # The original five-slot UI shows the sixth cycle in slot
                # five. Its ordinary fifth-cycle history is retained on disk.
                cleared = {(i, 6 if lv == 5 else lv) for i, lv in cleared}
                for i, lv in expected:
                    if lv == 5:
                        assert db.get_player("journey")["quests"]["cleared_map"][f"{i}:5"]
                        cleared.add((i, lv))
                for i, lv in cleared:
                    highest[i] = max(highest.get(i, 0), lv)
            assert cleared == expected, (cleared - expected, expected - cleared)
            return highest

        call(80101, character_name="Adventure", weapon_item_type=1)
        # Read the client table independently of the server quest catalog.
        catalog = {(int(r["Index"]), int(r["QuestLevel"])): r for r in rows("Quest")}
        window = (176000, 57) in catalog
        os.environ["IRE_ALTERNATE_CYCLE"] = "0"
        stages = {k for k, row in catalog.items() if row["QuestType"] in ("Normal", "Storyquest", "Prologue")}
        episodes = {k for k, row in catalog.items() if row["QuestType"] == "Episode"}
        assert len(stages) == (379 if (20001, 6) in stages else 316) and len(episodes) == 38
        monsters = {int(r["Index"]) for r in rows("Monster")}
        maps = json.loads((ROOT / "DB_Data/QuestIndex_Spawners.json").read_text())
        spawners = {int(index): [s["guid"] for s in entries if s["type"] == "Monster"]
                    for group in maps.values() for index, entries in group.items()}
        flow_ids = {r["Index"] for r in rows("EventFlow") if r["Type"] == "Episode"}
        dialogue = {r["Keyword"] for r in rows("Localize_EN") if r["Contents"].strip()}

        def playable(key):
            # QuestTabControl.cs checks the previous stage in the local
            # CLEARQUEST cache. A quest with no prerequisite uses player level.
            row = catalog[key]
            prev = int(row["PrevIndex"])
            if prev:
                return highest.get(prev, 0) >= int(row["PrevLevel"])
            return player["character_level"] >= int(row["PlayLevel"])

        done, visible = set(), set()
        while True:
            highest = checked_history(done)
            player = db.get_player("journey")
            for key in episodes - visible:
                if playable(key):
                    # EpisodeInformation opens a local conversation in camp.
                    flow = catalog[key]["EventFlow"]
                    assert flow in flow_ids and flow in dialogue, key
                    visible.add(key)
            if done == stages:
                break
            allowed = [k for k in stages - done if playable(k)]
            assert allowed, f"Unreachable stages {sorted(stages-done)[:4]}"
            index, level = min(allowed, key=lambda k: (k[1], k[0]))
            assert catalog[index, level]["Scene"]
            wire = level
            if window and level == 6:
                os.environ["IRE_ALTERNATE_CYCLE"] = "1"
                wire = 5
            start = call(80407, quest_index=index, quest_level=wire)
            ids = [m["uid"] for m in start["monster_data"]]
            assert ids and all(ids) and len(ids) == len(set(ids))
            assert sorted(ids) == sorted(spawners[index])
            assert all(m["spawner_type"] == 1 and m["index"] in monsters for m in start["monster_data"])
            cleared = call(80403, quest=[True, True, True, False, False])
            assert (cleared["quest_index"], cleared["quest_level"], cleared["is_new_clear"]) == (index, wire, True)
            done.add((index, level))
        assert visible == episodes
        print(f"Simulated {len(done)} clears with valid spawns, prerequisites, ranks and response fields")
        print(f"Verified {len(visible)} local episode references and English dialogue entries")
        print("Final inventory slots used", len(call(80203)["inven_data"]))
        print("Final XP", call(80103)["character_data"]["character_exp"])


if __name__ == "__main__":
    main()
