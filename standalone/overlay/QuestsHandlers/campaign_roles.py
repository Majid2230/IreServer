"""Additional scene bindings where the quest preview omits ordinary enemies.

The five preview slots are not a spawn list. A boss in a guard position uses
the boss HUD, damage and death callbacks. Use original normal variants nearest
the recommended level for each cycle. The sixth cycle has its own full roster.
"""

# Within a stage, use the scene species names (before trailing wave numbers).
# The short 1-5 entry covers only the two cycles missing normal Hellhounds.
_GUARDS = {
    20005: {"Hellhound": (10200, 10210)},
    20019: {"Hellhound": (10203, 10212, 10218, 10225, 10231),
            "Deadman": (10003, 10012, 10018, 10025, 10031)},
    20022: {"Nir": (10402, 10411, 10418, 10424, 10430)},
    20034: {"Golem": (10602, 10610, 10617, 10623, 10629),
            "Goupha": (10702, 10710, 10717, 10724, 10729)},
    20043: {"UndeadLion": (10405, 10413, 10420, 10426, 10431)},
    20046: {"Golem": (10604, 10611, 10618, 10624, 10629)},
    20049: {"Hellhound": (10207, 10214, 10221, 10228, 10232),
            "ElectronicHellhound": (11102, 11109, 11116, 11122, 11127)},
    20053: {"UndeadLion": (10407, 10414, 10420, 10427, 10431),
            "Meadowman": (10507, 10514, 10521, 10527, 10532)},
}


def affected(index, level):
    return ((index, level) == (20050, 6) or
            1 <= level <= 5 and (index in _GUARDS or index == 20044))


def binding(index, level, point, slots):
    """Only override known incomplete previews. Preserve every scene UID."""
    if not affected(index, level):
        return None
    name, parent = point["name"], point["parent"]
    if (index, level) == (20050, 6):
        # Fresh NG+5 encounters use world_rules.roster. Update the matching
        # protected actor in previously cached starts as well.
        return slots[2] if point["guid"] == "1e4643ea-a37c-4e95-9658-800912ec2f04" else None
    if name.startswith("[Boss]") or parent.startswith("KeyMother"):
        if index == 20049:
            # Both leaders have the same catalog name. Their prefabs differ.
            return slots[1 if name == "[Boss] ElectronicHellhound" else 0]
        if index == 20044 and level in (3, 4):
            # Only Petram is a leader in these cycles. An Einher name match
            # would erroneously put an ordinary sentry in a key position.
            return slots[2]
        return None
    species = name.split("_", 1)[0]
    if index == 20049 and "Electronic" in parent:
        species = "ElectronicHellhound"
    choices = _GUARDS.get(index, {}).get(species, ())
    return choices[level - 1] if level <= len(choices) else None


# Only fresh first-cycle starts use these variants. The default preview often
# repeats level 1 or 3 actors late into the campaign. Keep the existing prefab,
# tribe, moves, element and status family. Use lower variants for dense waves.
FIRST_CYCLE_VARIANTS = {
    20029: {10200: 10202},
    20030: {10100: 10102, 15100: 15121},
    20031: {10100: 10102, 10300: 10301, 15100: 15121, 15300: 15311},
    20038: {10300: 10303},
    20042: {10500: 10502, 15500: 15510},
    20048: {10000: 10003, 10050: 10053, 15000: 15025},
    20051: {10200: 10204, 15200: 15215},
    20052: {10050: 10053, 15000: 15025},
    20054: {10300: 10304},
    20056: {10600: 10602, 15600: 15605},
    20058: {10300: 10303},
    20059: {10300: 10303},
    20060: {10100: 10106},
}
