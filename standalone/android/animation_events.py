"""Scoped repairs to build 132 Unity MecanimEventData. All timings stay intact."""
import hashlib
import struct

import UnityPy

GREATER = "7e27d06598d48a047982e332b5e3403a"
FALICH = "88aec3e4e1e785146abee53add1d082a"
WITCH = "c1cf89540e259d342b67830081ee167d"
DOLL = "bd5dba3fd889808478bee6babf284bb6"
SOURCE = {
    GREATER: "8fde1e03b6b492db6b934740de2bce0c19a6c4254123a3bfead36d2fb86866fd",
    FALICH: "434226aac03968aef2f593b57a6d6ae97c0781ee6fe9d6b93cc0ee11df9304ed",
    WITCH: "b65165cde917ed41846e361d81070fb45a3c7067f3733a56da7e07f3f0dbff74",
    DOLL: "0885013dc0fba958715bcfd84ddb25f4c0fd70c2e92d7ab03f59974e6e68b633",
}
WRONG = "Deadman_Normal_001_Skill_02_T"
RIGHT = "Deadman_LesserBoss_001_Skill_02_T"
BAD_SOUND = "Monster_Witchdoll_Attack_03_3"


def field(value):
    raw = value.encode()
    return struct.pack("<I", len(raw)) + raw + bytes(-len(raw) % 4)


def clips(raw):
    def take(fmt):
        nonlocal pos
        result = struct.unpack_from("<" + fmt, raw, pos)
        pos += struct.calcsize("<" + fmt)
        return result

    def string():
        nonlocal pos
        size, = take("I")
        assert size < 1024
        data = raw[pos:pos + size]
        pos += (size + 3) & ~3
        return data.decode()

    pos = 32
    count, = take("I")
    assert count < 800
    for _ in range(count):
        *_, state, total = take("6i")
        assert 0 <= total < 500
        row = []
        for _ in range(total):
            msg = string()
            t, kind, _, _ = take("fiii")
            offset = pos
            key = string()
            _, _, enabled = take("iqi")
            assert enabled in (0, 1)
            row.append((t, msg, key, enabled, offset, pos - 4))
        yield state, row
    assert len(raw) - pos == 12


def repair(name, source):
    assert hashlib.sha256(source).hexdigest() == SOURCE[name]
    env = UnityPy.load(source)
    obj, = (o for o in env.objects if o.type.name == "MonoBehaviour")
    raw = obj.get_raw_data()
    changes = []
    for state, row in clips(raw):
        for t, msg, key, enabled, pos, flag in row:
            if not enabled:
                continue
            if name in (GREATER, FALICH) and msg == "EndBodyAction" and key == WRONG and .3422 < t < .3424:
                if name == GREATER:
                    changes.append((pos, field(WRONG), field(RIGHT)))
                else:
                    # The regular variant never started the first strike.
                    # Keep its four real windows and no extra damage.
                    changes.append((flag, struct.pack("<i", 1), bytes(4)))
            if name in (WITCH, DOLL) and msg == BAD_SOUND and not key:
                assert any(m == "PlaySound" and k == BAD_SOUND and on for _, m, k, on, *_ in row)
                changes.append((flag, struct.pack("<i", 1), bytes(4)))
    (at, before, after), = changes
    assert raw[at:at+len(before)] == before
    fixed = raw[:at] + after + raw[at+len(before):]
    # The event behaviour is the last object in these four v15 assets.
    # Preserve every other byte, including the player's original 4K data offset.
    assert obj.byte_start + len(raw) == len(source)
    head = bytearray(source[:obj.byte_start])
    assert struct.unpack_from(">III", head, 4) == (len(source), 15, 4096)
    assert struct.unpack_from("<II", head, 184) == (obj.byte_start - 4096, len(raw))
    struct.pack_into(">I", head, 4, len(head) + len(fixed))
    struct.pack_into("<I", head, 188, len(fixed))
    blob = bytes(head) + fixed
    check, = (o for o in UnityPy.load(blob).objects if o.type.name == "MonoBehaviour")
    assert check.get_raw_data() == fixed
    return blob
