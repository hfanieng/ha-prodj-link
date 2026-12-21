"""One-shot probe using the integration's receiver in a Home Assistant Python environment."""

import argparse
import asyncio
from ipaddress import IPv4Address
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from custom_components.prodj_link.metadata import announce, interface, resolve
from custom_components.prodj_link.receiver import listen


async def probe(host):
    local, mac = await asyncio.to_thread(interface, host)
    async with listen(host, local) as receiver:
        async with asyncio.TaskGroup() as group:
            sender = group.create_task(announce(receiver, local, mac))
            reader = group.create_task(resolve(receiver, local))
            for _ in range(20):
                await asyncio.sleep(1)
                if receiver.has_controller() and all(receiver.decks[n].metadata for n in (1, 2)):
                    break
            sender.cancel()
            reader.cancel()
        for number in (1, 2):
            deck = receiver.decks.get(number)
            track = deck.metadata if deck and deck.metadata else {}
            print("Deck", number, {k: bool(v) if isinstance(v, str) else v for k, v in track.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=IPv4Address)
    args = parser.parse_args()
    asyncio.run(probe(str(args.target)))
