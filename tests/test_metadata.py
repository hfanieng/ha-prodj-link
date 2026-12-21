"""Simulate track changes, loss and player-number conflicts without hardware."""

import asyncio
from importlib.util import find_spec
from time import monotonic
import unittest
from unittest.mock import patch

from test_receiver import Receiver, announcement


def status(deck, track):
    packet = bytearray(48)
    packet[:11] = b"Qspt1WmJOL\x0a"
    packet[33] = deck
    packet[40:43] = bytes([1, 2, 1])
    packet[44:48] = track.to_bytes(4, "big")
    return bytes(packet)


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.receiver = Receiver()
        self.receiver.target = "A"
        self.receiver.player = 3
        for n in (1, 2):
            self.receiver.receive(50000, announcement(n), "A", monotonic())
        self.first = self.receiver.decks[1]

    def test_source_lifetime(self):
        receive = self.receiver.receive
        now = monotonic()
        receive(50002, status(1, 10), "B", now)
        self.assertIsNone(self.first.source)
        receive(50002, status(1, 10), "A", now)
        self.first.metadata = {"title": "First"}
        receive(50002, status(1, 10), "A", now)
        self.assertEqual(self.first.metadata["title"], "First")
        receive(50002, status(1, 11), "A", now)
        self.assertIsNone(self.first.metadata)
        self.first.metadata = {"title": "Second"}
        receive(50002, status(1, 0), "A", now)
        self.assertIsNone(self.first.metadata)
        receive(50002, status(1, 11), "A", now)
        self.first.metadata = {"title": "Second"}
        self.receiver.expire(now + 4)
        self.assertIsNone(self.first.metadata)
        self.assertIsNone(self.first.source)

    def test_number_conflict(self):
        self.receiver.receive(50002, status(1, 10), "A", monotonic())
        self.receiver.receive(50000, announcement(3), "B", monotonic())
        self.assertIsNone(self.receiver.player)
        self.assertIsNone(self.first.source)

    @unittest.skipUnless(find_spec("homeassistant"), "Requires Home Assistant Core")
    def test_late_result_and_shared_source(self):
        asyncio.run(self._switch())

    async def _switch(self):
        from custom_components.prodj_link.metadata import resolve

        receiver = self.receiver
        receiver.receive(50002, status(1, 10), "A", monotonic())
        started = asyncio.Event()
        release = asyncio.Event()

        async def lookup(_fetch, _host, _local, _player, source):
            if source[-1] == 10:
                started.set()
                await release.wait()
                return {"title": "Stale"}
            return {"title": "Current"}

        with patch("asyncio.to_thread", side_effect=lookup) as query:
            task = asyncio.create_task(resolve(receiver, "local"))
            try:
                await asyncio.wait_for(started.wait(), 2)
                for n in (1, 2):
                    receiver.receive(50002, status(n, 11), "A", monotonic())
                release.set()
                for _ in range(20):
                    await asyncio.sleep(0.1)
                    if receiver.decks[2].metadata:
                        break
                for deck in receiver.decks.values():
                    self.assertEqual(deck.metadata, {"title": "Current"})
                self.assertEqual(query.await_count, 2)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
