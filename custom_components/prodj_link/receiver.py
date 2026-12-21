"""Receive Pro DJ Link announcements and beats without joining the network."""

import asyncio
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass
from time import monotonic

MAGIC = b"Qspt1WmJOL"
ANNOUNCE_PORT = 50000
BEAT_PORT = 50001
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


class Receiver:
    """Track only announced players 1 and 2, ignoring the mixer."""

    def __init__(self) -> None:
        self.decks: dict[int, Deck] = {}
        self.announcements = 0
        self.beats = 0

    def expire(self, now: float) -> None:
        """Age beat activity independently of device availability."""
        for number, deck in list(self.decks.items()):
            if now - deck.announced >= DEVICE_TIMEOUT:
                del self.decks[number]
            elif deck.beat and now - deck.beat.received >= BEAT_TIMEOUT:
                deck.beat = None

    def receive(self, port: int, data: bytes, host: str, now: float) -> None:
        if not data.startswith(MAGIC):
            return
        self.expire(now)
        if port == ANNOUNCE_PORT and len(data) == 54 and data[10] == 0x06:
            number = data[36]
            if number not in (1, 2):
                return
            name = data[12:32].split(b"\0", 1)[0].decode("ascii", "replace").strip()
            deck = self.decks.get(number)
            if deck is None:
                self.decks[number] = Deck(host, name, now)
            elif deck.host == host:
                deck.announced = now
            else:
                return
            self.announcements += 1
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
async def listen():
    """Close both sockets on exit, including a failed second bind."""
    receiver = Receiver()
    loop = asyncio.get_running_loop()
    with ExitStack() as stack:
        for port in (ANNOUNCE_PORT, BEAT_PORT):
            transport, _ = await loop.create_datagram_endpoint(
                lambda port=port: _Listener(receiver, port), local_addr=("0.0.0.0", port)
            )
            stack.callback(transport.close)
        yield receiver
