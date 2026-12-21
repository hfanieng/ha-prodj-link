"""Optional virtual player for a single, explicitly selected XDJ-XZ."""

import asyncio
from ipaddress import IPv4Address, IPv4Interface
import logging
import socket
import struct
from time import monotonic

import psutil

from .database import fetch
from .receiver import ANNOUNCE_PORT, DEVICE_TIMEOUT, MAGIC, Receiver

_LOGGER = logging.getLogger(__name__)


def interface(host):
    """Choose the directly connected IPv4 interface used to reach this controller."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
        route.connect((host, ANNOUNCE_PORT))
        local = route.getsockname()[0]
    target = IPv4Address(host)
    for addresses in psutil.net_if_addrs().values():
        mac = next((a.address for a in addresses if a.family == psutil.AF_LINK), None)
        for addr in addresses:
            if addr.address == local and mac and addr.netmask:
                network = IPv4Interface(f"{local}/{addr.netmask}").network
                if target in network and host != local and target not in (
                    network.network_address, network.broadcast_address
                ):
                    hardware = bytes.fromhex(mac.replace(":", ""))
                    if len(hardware) == 6:
                        return local, hardware
    raise ValueError("Select an XDJ-XZ on the local network")


async def announce(receiver: Receiver, local, mac):
    """Avoid occupied numbers and withdraw when another player claims our number."""
    await asyncio.sleep(6)
    while True:
        now = monotonic()
        receiver.expire(now)
        if not receiver.has_controller():
            receiver.player = None
        elif receiver.player is None:
            receiver.player = next(
                (n for n in (3, 4) if n not in receiver.occupied
                 or now - receiver.occupied[n] > DEVICE_TIMEOUT), None
            )
        if receiver.player:
            packet = struct.pack(
                ">10sBB20sBBBBBB6s4sIBB", MAGIC, 6, 0, b"HA Pro DJ Link",
                1, 3, 0, 54, receiver.player, 1, mac, socket.inet_aton(local),
                0x02000000, 1, 0,
            )
            receiver.sender.sendto(packet, (receiver.target, ANNOUNCE_PORT))
        await asyncio.sleep(1.5)


async def resolve(receiver: Receiver, local):
    """Serialize lookups and retain results only while their track is loaded."""
    retry = {}
    while True:
        await asyncio.sleep(0.25)
        receiver.expire(monotonic())
        if not receiver.player:
            retry.clear()
            continue
        loaded = {d.source for d in receiver.decks.values() if d.source}
        retry = {key: when for key, when in retry.items() if key in loaded}
        for deck in list(receiver.decks.values()):
            source = deck.source
            if not source or deck.metadata or retry.get(source, 0) > monotonic():
                continue
            existing = next((d.metadata for d in receiver.decks.values()
                             if d.source == source and d.metadata), None)
            if existing:
                deck.metadata = existing
                continue
            player = receiver.player
            try:
                result = await asyncio.to_thread(fetch, receiver.target, local, player, source)
            except (OSError, EOFError, ValueError, TypeError) as err:
                _LOGGER.debug("Metadata query failed (%s)", type(err).__name__)
                retry[source] = monotonic() + 10
            else:
                receiver.expire(monotonic())
                # set_source keeps the same tuple until a change or unload.
                if receiver.player == player and deck.source is source:
                    deck.metadata = result
            break
