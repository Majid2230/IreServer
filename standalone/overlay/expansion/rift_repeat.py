"""Start one live solo Rift from a completed Auto Play victory, without simulating a clear."""
from QuestsHandlers import quests_bosscrack_handler as rifts
from QuestsHandlers.otherquests_handler import get_character_buffs


class Stop(Exception):
    """Abort the entire transaction, including any provisional summon."""
    def __init__(self, code):
        self.code = code


def request(uid, player, packet, receipt, run):
    # The receipt comes from the committed victory, never from a saved quest
    # flag, an Echo Replay simulation or a client-supplied list of rewards.
    sn = packet.get("character")
    index = packet.get("index")
    previous = packet.get("previous")
    if (not receipt or type(index) is not int or type(sn) is not int
            or sn != player["character_sn"] or (uid, sn, index, previous) != receipt
            or player.get("battle") or player.get("cracks", {}).get("active")):
        raise Stop(957)
    if not any(b["type"] == 101 and b["remain_sec"] > 0 for b in get_character_buffs(uid)):
        raise Stop(901)
    if len(player["inventory"]) >= player["inven_index"]:
        raise Stop(902)
    card = rifts.cracks.get(index)
    if not card or not rifts._can_enter(player, card):
        raise Stop(403)
    offering, price = card["offering_index"], card["offering_amount"]
    if offering <= 0 or price <= 0:
        raise Stop(953)
    # Match handle_crack_open's first eligible unlocked stack exactly.
    available = next((s["item_count"] for s in player["inventory"]
                      if s["item_index"] == offering and not s.get("is_lock")
                      and s["item_count"] >= price), 0)
    reply = dict(error_code=0, offering=offering, price=price, available=available)
    if not available:
        return dict(reply, error_code=954)
    if "ire_attempt" not in packet:
        return reply

    tag = packet["ire_attempt"]
    if rifts._bad_attempt(packet) or tag == previous or tag in player["cracks"].get("attempt_ids", ()):
        raise Stop(957)
    # The regular summon and scene creation run inside one playerdb.packet().
    # Do not fall back to gems, use a saved party, or spend a replay ticket.
    opened = run(uid, 82005, dict(crack_index=index, is_gem=False))
    if opened["error_code"]:
        raise Stop(opened["error_code"])
    room = run(uid, 82009, dict(crack_index=index, crack_level=1, friends=[], ire_attempt=tag))
    if room["error_code"] or room.get("crack_index") != index or not room.get("boss_data"):
        raise Stop(room["error_code"] or 957)
    if not any(b["type"] == 101 and b["remain_sec"] > 0 for b in room["character_buff"]):
        raise Stop(901)
    return dict(reply, room=room, item=opened["item_data"], token=tag)
