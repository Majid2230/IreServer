"""Shared rules for the offline campaign loop and optional world encounters."""

SCENES = {176050: 176000, 176060: 176030, 176070: 176040, 176080: 176000}
GATES = {176050: (20063, 3), 176060: (20063, 4), 176070: (20063, 5), 176080: (20014, 1)}
SEALS = (20012, 20016, 20023, 20028, 20033, 20038, 20045, 20052, 20059)

# The last scene has two key mothers. StoryQuestMgr looks up their UIDs,
# then EndingMgr waits for Drako's Skill_02_For_Prologue before the warp.
KERR = "6c09ad09-7bd9-4108-b25b-1f97c0b6d714"
DRAKO = "fa53c787-fa1c-43fd-be7b-3183e86ab388"
_FINAL_GUARDS = {"Deadman": 10000, "Ash": 10100, "Hellhound": 10200}
_FINAL_OFFSET = (10, 16, 23, 30, 33)

# One reachable S+ MAX endpoint per OW-origin family and per armor slot.
# The Faint's alternate forms and broken crafting shells have no extra weight.
RIFT_WEAPONS = (
    30629, 31129, 31629, 32129, 32279, 32329, 35629, 36129, 36629, 37129,
    37179, 37229, 39044, 39179, 40629, 41129, 41629, 42129, 42179, 42229,
    42279, 42329, 45629, 46129, 46629, 47129, 47179, 47229, 47279, 47329,
    47529, 51279, 755279,
)
RIFT_ARMOR = tuple(head + offset * 5000 for head in
                   (56168, 56329, 56429, 56729, 57029, 57229)
                   for offset in range(5)) + (57129,)


def scene_id(index):
    if 175300 <= index < 176000:
        from . import rifts
        return rifts.scene_id(index)
    return SCENES.get(index, index)


def campaign_id(index, slot):
    """Five active actors and one optional seal per stage, stable on reload."""
    if not 20001 <= index <= 20063 or not 0 <= slot <= 9:
        raise ValueError((index, slot))
    return 182100 + (index - 20001) * 10 + slot


def finale_actor(spawner, difficulty):
    if spawner["guid"] == KERR:
        return campaign_id(20063, 4) if difficulty == 6 else 19650 + 5 * (difficulty - 1)
    if spawner["guid"] == DRAKO:
        return 179110 + min(4, difficulty - 1)
    if difficulty == 6:
        return campaign_id(20063, {"Deadman": 0, "Ash": 1, "Hellhound": 2}[spawner["name"]])
    return _FINAL_GUARDS[spawner["name"]] + _FINAL_OFFSET[difficulty - 1]


def roster(index, difficulty, points, slots):
    """Bind all original spawn points without changing their objective or trigger."""
    if 270001 <= index <= 270050 and 6 <= difficulty <= 8:
        from . import bridge_floors
        return bridge_floors.roster(index, difficulty, points, slots)
    if index == 20063:
        return {sp["guid"]: finale_actor(sp, difficulty) for sp in points}
    if difficulty != 6 or not 20001 <= index < 20063:
        return None
    # Serve the authored adversaries in wave order, independent of Unity's
    # serialization order. Separate boss roles from reinforcements and summons.
    guards = [k for k in slots[:2] if k]
    leaders = [k for k in slots[2:] if k]
    result = {}
    guard = leader = 0
    for sp in sorted(points, key=lambda r: (r["parent"], r["name"], r["guid"])):
        if sp["parent"].startswith("KeyMother") or sp["name"].startswith("[Boss]"):
            chosen = leaders[leader % len(leaders)]
            leader += 1
        else:
            chosen = guards[guard % len(guards)]
            guard += 1
        result[sp["guid"]] = chosen
    return result
