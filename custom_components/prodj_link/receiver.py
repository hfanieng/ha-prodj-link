"""Receive Pro DJ Link announcements, beats and optional deck status."""

import asyncio
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass
from time import monotonic

MAGIC = b"Qspt1WmJOL"
ANNOUNCE_PORT = 50000
BEAT_PORT = 50001
STATUS_PORT = 50002
STATUS_TIMEOUT = 3.0
DEVICE_TIMEOUT = 7.0
BEAT_TIMEOUT = 3.0


@dataclass(frozen=True)
class Beat:
    bpm: float
    speed: float
    within_bar: int
    received: float

    @property
    def effective_bpm(self) -> float:
        return self.bpm * self.speed

    @property
    def pitch_percent(self) -> float:
        return (self.speed - 1) * 100


@dataclass
class Deck:
    host: str
    name: str
    announced: float
    beat: Beat | None = None
    status_at: float = 0
    source: tuple[int, int, int, int] | None = None
    metadata: dict | None = None
    mac: str = ""
    on_air: bool | None = None
    air_at: float = 0
    master: bool | None = None

    @property
    def bpm(self) -> float | None:
        return round(self.beat.effective_bpm, 2) if self.beat else None

    def set_source(self, source):
        if self.source != source:
            self.source = source
            self.metadata = None


class Receiver:
    """Track one XDJ-XZ and independent CDJs in distinct player slots."""

    def __init__(self) -> None:
        self.decks: dict[int, Deck] = {}
        self.controller: str | None = None
        self.announcements = 0
        self.beats = 0
        self.occupied: dict[int, float] = {}
        self.target: str | None = None
        self.player: int | None = None
        self.sender: asyncio.DatagramTransport | None = None

    def expire(self, now: float) -> None:
        """Age beat activity independently of device availability."""
        for number, deck in list(self.decks.items()):
            if now - deck.announced >= DEVICE_TIMEOUT:
                del self.decks[number]
                continue
            if now - deck.air_at >= STATUS_TIMEOUT:
                deck.on_air = None
            if now - deck.status_at >= STATUS_TIMEOUT:
                deck.master = None
                deck.set_source(None)
            if deck.beat and now - deck.beat.received >= BEAT_TIMEOUT:
                deck.beat = None

        if not any(d.name == "XDJ-XZ" for d in self.decks.values()):
            self.controller = None

    def has_controller(self) -> bool:
        return self.controller == self.target and all(
            n in self.decks and self.decks[n].name == "XDJ-XZ" for n in (1, 2)
        )

    def receive(self, port: int, data: bytes, host: str, now: float) -> None:
        if not data.startswith(MAGIC):
            return
        self.expire(now)
        if port == ANNOUNCE_PORT and len(data) == 54 and data[10] == 0x06:
            number = data[36]
            if number in (3, 4):
                self.occupied[number] = now
                if number == self.player:
                    self.player = None
                    for active in self.decks.values():
                        active.set_source(None)
                        active.master = None
            name = data[12:32].split(b"\0", 1)[0].decode("ascii", "replace").strip()
            mac = data[38:44].hex()
            if name == "XDJ-XZ":
                if number not in (1, 2) or host != (self.target or self.controller or host):
                    return
            elif not (name.startswith("CDJ-") and name.isascii() and name.isprintable()
                      and 1 <= number <= 6 and mac != "000000000000"):
                return
            deck = self.decks.get(number)
            if deck is None:
                if name == "XDJ-XZ":
                    self.controller = host
                elif any(d.mac == mac for d in self.decks.values()):
                    return
                self.decks[number] = Deck(host, name, now, mac=mac)
            elif (deck.host, deck.name, deck.mac) == (host, name, mac):
                deck.announced = now
            else:
                return
            self.announcements += 1
        elif port == STATUS_PORT and self.player and host == self.target:
            if len(data) < 48 or data[10] != 10:
                return
            deck = self.decks.get(data[33])
            if not deck or deck.host != host or deck.name != "XDJ-XZ":
                return
            source = (*data[40:43], int.from_bytes(data[44:48], "big"))
            origin = self.decks.get(source[0])
            valid = (origin and origin.host == host and origin.name == "XDJ-XZ"
                     and source[2] == 1 and source[3] != 0)
            flags = data[0x89] if len(data) > 0x89 else 0
            deck.master = bool(flags & 0x20) if flags else None
            deck.status_at = now
            deck.set_source(source if valid else None)
        elif (port == BEAT_PORT and len(data) == 45 and data[10] == 3
              and data[33] == 33 and host == self.controller):
            for number in (1, 2):
                deck = self.decks.get(number)
                channel = data[35 + number]
                if deck and deck.name == "XDJ-XZ" and channel in (0, 1):
                    deck.on_air = bool(channel)
                    deck.air_at = now
        elif port == BEAT_PORT and len(data) == 96 and data[10] == 0x28:
            deck = self.decks.get(data[95])
            if not deck or deck.host != host:
                return
            speed = int.from_bytes(data[84:88], "big") / 0x100000
            bpm = int.from_bytes(data[90:92], "big")
            if not (0 < speed <= 2 and 0 < bpm < 0xFFFF and 1 <= data[92] <= 4):
                return
            deck.beat = Beat(bpm / 100, speed, data[92], now)
            self.beats += 1


class _Listener(asyncio.DatagramProtocol):
    def __init__(self, receiver: Receiver, port: int) -> None:
        self.receiver = receiver
        self.port = port

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self.receiver.receive(self.port, data, addr[0], monotonic())


@asynccontextmanager
async def listen(target=None, local=None):
    """Close all sockets on exit, including a failed second bind."""
    receiver = Receiver()
    receiver.target = target
    loop = asyncio.get_running_loop()
    with ExitStack() as stack:
        ports = [ANNOUNCE_PORT, BEAT_PORT]
        if target:
            ports.append(STATUS_PORT)
        for port in ports:
            bind = local if port == STATUS_PORT else "0.0.0.0"
            transport, _ = await loop.create_datagram_endpoint(
                lambda port=port: _Listener(receiver, port), local_addr=(bind, port)
            )
            stack.callback(transport.close)
            if port == ANNOUNCE_PORT:
                receiver.sender = transport
        yield receiver
