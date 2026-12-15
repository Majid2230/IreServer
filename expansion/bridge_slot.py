"""Despair shard exchange over the private character's existing journal transport."""
from .bridge_rewards import exchange, status


def request_board(player, packet, now):
    # A read must never create a partial Bridge state during login.
    char = packet.get('character')
    if type(char) is not int or char != player.get('character_sn') or char <= 0:
        raise ValueError('Unknown solo character')
    tap = packet.get('action', -1)
    if type(tap) is not int or not -1 <= tap <= 17:
        raise ValueError('Invalid Bridge selection')
    st = player.get('despair', {})
    revision = st.get('slot_revision', 0)
    note = ''
    if tap != -1:
        if type(packet.get('revision')) is not int or type(packet.get('balance')) is not int:
            raise ValueError('Missing exchange state')
        if packet['revision'] != revision:
            note = 'Selection changed. Current shard shown.'
        else:
            before = status(player)
            note = exchange(player, tap, expected_balance=packet['balance'])
            if before != status(player):
                revision += 1
                st['slot_revision'] = revision
    week = st.get('bridge_weekly', {})
    if week.get('week') != (now // 86400 + 3) // 7:
        week = {}
    claimed = sum(1 << i for i in range(5) if (i+1)*10 in week.get('milestones', []))
    if week.get('seals'):
        claimed |= 32
    paid = week.get('packages', {}).get(str(st.get('league')), [])
    packages = sum(1 << i for i in range(10) if (i+1)*5 in paid)
    return '|'.join(map(str, (46, revision, *status(player), claimed, packages, note)))
