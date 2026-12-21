"""Monitor Pro DJ Link locally without recording packets or sending traffic."""

import argparse
import asyncio
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/prodj_link"))
from receiver import listen


async def monitor(seconds: int) -> None:
    async with listen() as receiver:
        for elapsed in range(1, seconds + 1):
            await asyncio.sleep(1)
            receiver.expire(monotonic())
            fields = [f"{elapsed}s announcements={receiver.announcements} beats={receiver.beats}"]
            for number, deck in sorted(receiver.decks.items()):
                beat = deck.beat
                detail = (
                    f"{beat.bpm:.2f} BPM {beat.pitch_percent:+.2f}% "
                    f"-> {beat.effective_bpm:.2f} BPM beat={beat.within_bar}"
                    if beat else "no recent beat"
                )
                fields.append(f"{deck.name!r} deck {number}: {detail}")
            print(" | ".join(fields), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("--seconds must be positive")
    try:
        asyncio.run(monitor(args.seconds))
    except OSError as err:
        parser.exit(1, f"Could not listen for Pro DJ Link: {err}\n")
    except KeyboardInterrupt:
        pass
