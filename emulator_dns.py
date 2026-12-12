"""A non-recursive DNS responder exclusively for a dedicated, offline Android test AVD."""
import socket
import struct


SERVICE = b"\x07service\x04game\x0710birds\x03com\x00"


def answer(packet):
    if len(packet) < 17:
        return None
    ident, flags, queries, _, _, _ = struct.unpack_from("!6H", packet)
    if queries != 1 or flags & 0xF800:
        return None
    end = 12
    while end < len(packet) and 0 < packet[end] <= 63:
        end += 1 + packet[end]
    if end + 5 > len(packet) or end > 266 or packet[end] != 0:
        return None
    question = packet[12:end+5]
    qtype, qclass = struct.unpack_from("!HH", packet, end + 1)
    known = question[:-4].lower() == SERVICE and qclass == 1
    has_address = known and qtype == 1
    status = 0x8400 | (flags & 0x0100) | (0 if known else 3)
    header = struct.pack("!6H", ident, status, 1, int(has_address), 0, 0)
    record = struct.pack("!HHHIH4s", 0xC00C, 1, 1, 30, 4, socket.inet_aton("10.0.2.2"))
    return header + question + (record if has_address else b"")


if __name__ == "__main__":
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        server.bind(("0.0.0.0", 1053))
        while True:
            query, address = server.recvfrom(1232)
            reply = answer(query)
            if reply is not None:
                server.sendto(reply, address)
