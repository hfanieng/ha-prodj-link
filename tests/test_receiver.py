"""Synthetic Pro DJ Link packets. No hardware or Home Assistant required."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/prodj_link"))
from receiver import ANNOUNCE_PORT, BEAT_PORT, Receiver


def announcement(number):
    data = bytearray(54)
    data[:11] = b"Qspt1WmJOL\x06"
    data[12:18] = b"XDJ-XZ"
    data[36] = number
    return bytes(data)


def beat(number, bpm=12600, speed=0x10147A, within_bar=2):
    data = bytearray(96)
    data[:11] = b"Qspt1WmJOL\x28"
    data[84:88] = speed.to_bytes(4, "big")
    data[90:92] = bpm.to_bytes(2, "big")
    data[92] = within_bar
    data[95] = number
    return bytes(data)


class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.receiver = Receiver()
        for number in (1, 2, 33):
            self.receiver.receive(ANNOUNCE_PORT, announcement(number), "A", 0)

    def test_two_decks_one_address(self):
        self.assertEqual(list(self.receiver.decks), [1, 2])
        self.assertEqual(self.receiver.announcements, 2)
        self.receiver.receive(BEAT_PORT, beat(1), "A", 1)
        self.receiver.receive(BEAT_PORT, beat(2, 10510, 0xF999A, 4), "A", 1)
        self.receiver.receive(ANNOUNCE_PORT, announcement(1), "A", 2)
        first, second = self.receiver.decks.values()
        self.assertEqual(first.name, "XDJ-XZ")
        self.assertAlmostEqual(first.beat.effective_bpm, 126.63, places=2)
        self.assertAlmostEqual(second.beat.pitch_percent, -2.5, places=2)
        self.assertAlmostEqual(second.beat.effective_bpm, 102.47, places=2)
        self.assertEqual(second.beat.within_bar, 4)

    def test_ignore_unrelated_or_invalid_packets(self):
        for packet in (
            b"", beat(1)[:10], beat(1)[:-1], b"!" + beat(1)[1:],
            beat(1, bpm=65535), beat(1, speed=0), beat(1, within_bar=5),
            beat(33), announcement(1), beat(1)[:10] + b"!" + beat(1)[11:],
        ):
            self.receiver.receive(BEAT_PORT, packet, "A", 1)
        self.receiver.receive(ANNOUNCE_PORT, beat(1), "A", 1)
        self.receiver.receive(ANNOUNCE_PORT, announcement(1), "B", 1)
        self.receiver.receive(BEAT_PORT, beat(1), "B", 1)
        self.assertEqual(self.receiver.beats, 0)
        self.assertIsNone(self.receiver.decks[1].beat)

    def test_silence_then_reconnect(self):
        self.receiver.receive(BEAT_PORT, beat(1), "A", 1)
        self.receiver.expire(4)
        self.assertIsNone(self.receiver.decks[1].beat)
        self.receiver.expire(7)
        self.assertFalse(self.receiver.decks)
        self.receiver.receive(BEAT_PORT, beat(1), "A", 8)
        self.assertFalse(self.receiver.decks)
        self.receiver.receive(ANNOUNCE_PORT, announcement(1), "B", 9)
        self.assertEqual(self.receiver.decks[1].host, "B")
        self.assertIsNone(self.receiver.decks[1].beat)
