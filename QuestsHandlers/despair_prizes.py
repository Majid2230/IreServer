"""Bridge of Despair milestone packages shared with the Android table builder."""


def package_id(quest_index, league):
    """Resolve the ten regular milestones for each of the five leagues."""
    floor = quest_index - 270000
    if not (1 <= league <= 5 and 5 <= floor <= 50 and floor % 5 == 0):
        return 0
    # SystemData_Package groups these by league, then by floor. Nearby
    # 139995–140004 are seasonal event bags outside the regular ladder.
    return 140000 + (league - 1) * 1000 + floor


def grant(udid, quest_index, league):
    """Give the exact item and amount shown by the client's PackageMgr."""
    package = package_id(quest_index, league)
    if not package:
        return []

    # The builder only needs package_id and runs without a player database.
    from . import encounters
    from .quests_handler import _items_index
    entries = _items_index.package_entries(package)
    if len(entries) != 1:
        return None
    item = entries[0]
    if (item["reward_type"] != "Item" or item["level_up"] or item["reward_amount"] <= 0
            or not _items_index.exists_in_items(item["item_index"])):
        return None
    # WebController (83106) calls InventoryMgr.AddItems with every changed
    # stack. Each slot must include the delta as well as the updated count.
    return encounters.grant(udid, [dict(item_index=item["item_index"], item_count=item["reward_amount"])])
