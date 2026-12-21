"""Bounded read-only XDJ-XZ dbserver queries."""

import socket
import struct

GREETING = bytes.fromhex("11 00000001")


def read(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError("Incomplete database reply")
        data.extend(chunk)
    return bytes(data)


def field(sock):
    tag = read(sock, 1)[0]
    if tag in (15, 16, 17):
        return int.from_bytes(read(sock, 1 << (tag - 15)), "big")
    if tag not in (20, 38):
        raise ValueError(f"Unknown field {tag}")
    size = int.from_bytes(read(sock, 4), "big")
    if size > 8192:
        raise ValueError("Oversized metadata field")
    if tag == 20:
        return read(sock, size)
    return read(sock, size * 2).decode("utf-16-be").rstrip("\0")


def request(sock, tx, kind, *numbers):
    header = struct.pack(">BIBIBHBBBI", 17, 0x872349AE, 17, tx, 16, kind, 15, len(numbers), 20, 12)
    types = bytes([6] * len(numbers)).ljust(12, b"\0")
    sock.sendall(header + types + b"".join(struct.pack(">BI", 17, n) for n in numbers))


def reply(sock, tx):
    if field(sock) != 0x872349AE or field(sock) != tx:
        raise ValueError("Unexpected transaction")
    kind, count, types = field(sock), field(sock), field(sock)
    if not isinstance(types, bytes) or not 0 <= count <= len(types) <= 12:
        raise ValueError("Invalid argument list")
    return kind, [field(sock) for _ in range(count)]


def database_port(connect):
    with connect(12523) as query:
        query.sendall(b"\0\0\0\x0fRemoteDBServer\0")
        port = int.from_bytes(read(query, 2), "big")
    if not 1024 <= port < 65535:
        raise ValueError("Database not available")
    return port


def fetch(host, local, player, source):
    """Fetch one loaded rekordbox track in an executor, never on the event loop."""
    def connect(port):
        return socket.create_connection((host, port), timeout=1.5, source_address=(local, 0))

    port = database_port(connect)
    _, slot, track_type, track_id = source
    with connect(port) as db:
        db.sendall(GREETING)
        if read(db, 5) != GREETING:
            raise ValueError("Unexpected greeting")
        request(db, 0xFFFFFFFE, 0, player)
        if reply(db, 0xFFFFFFFE)[0] != 0x4000:
            raise ValueError("Session refused")
        context = int.from_bytes(bytes([player, 1, slot, track_type]), "big")
        request(db, 1, 0x2002, context, track_id)
        code, result = reply(db, 1)
        if code != 0x4000 or len(result) < 2 or not 0 < result[1] <= 64:
            raise ValueError(f"No metadata menu ({code:#x})")
        count = result[1]
        request(db, 2, 0x3000, context, 0, count, 0, count, 0)
        values = {}
        for _ in range(count + 2):
            kind, row = reply(db, 2)
            if kind == 0x4201:
                if not values:
                    raise ValueError("Empty menu")
                return values
            if kind == 0x4101 and len(row) >= 7:
                key = row[6] & 0xFFFF
                if key == 4 and row[1] != track_id:
                    raise ValueError("Track changed")
                if key == 11 and isinstance(row[1], int) and row[1] > 0:
                    values["seconds"] = row[1]
                elif key in (4, 7, 2) and isinstance(row[3], str) and row[3].strip():
                    values[{4: "title", 7: "artist", 2: "album"}[key]] = row[3].strip()
        raise ValueError("Missing menu footer")
