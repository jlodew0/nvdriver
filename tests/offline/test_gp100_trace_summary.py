"""Synthetic GP100 queue writes; no hardware or captures required."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import gp100_trace_summary as trace

BAR0 = 0x10000000
BAR3 = 0x20000000


def write(addr, value):
    return f"W 4 0.1 1 {addr:#x} {value:#x} 0 0"


def sample(unit=0x14, fn=3, n=4, slot=15, low=False):
    base = BAR3 + 0x8000 + (0x8200 if low else 0x200) + slot * 2048
    raw = bytearray(36 + n)
    raw[4:6] = len(raw).to_bytes(2, "little")
    raw[8] = raw[21] = unit
    raw[9] = 12
    raw[16] = 20
    raw[22] = fn
    raw[36:] = bytes([7]) * n
    return [
        write(base + i, int.from_bytes(raw[i : i + 4], "little"))
        for i in range(0, len(raw), 4)
    ] + [write(BAR0 + (0x10A4A4 if low else 0x10A4A0), (slot + 1) % 16)]


class Decode(unittest.TestCase):
    def test_sizes_and_wrap(self):
        lines = sample() + sample(12, 1, 12, low=True) + sample(19, 13, 516, slot=2)
        report = trace.summary(lines, BAR0, BAR3)
        for ref, n in [(11, 12), (24, 4), (40, 516)]:
            self.assertEqual(
                report[ref],
                {"count": 1, "sha256": hashlib.sha256(bytes([7]) * n).hexdigest()},
            )

    def test_no_stale_bytes(self):
        with self.assertRaises(ValueError):
            trace.summary(sample() + sample()[:-2] + sample()[-1:], BAR0, BAR3)
        self.assertIsNone(trace.summary(sample() * 2, BAR0, BAR3)[24]["sha256"])
        self.assertEqual(trace.summary([], BAR0, BAR3)[24]["count"], 0)

    def test_metadata(self):
        lines = ["LSPCI 00:01.0 Device", "MARK 0.1 No lost events"]
        self.assertEqual(trace.summary(lines + sample(), BAR0, BAR3)[24]["count"], 1)

    def test_loss(self):
        for event in (
            "MARK 0.000000 Lost 1 events.",
            "MARK 0.02 Overrun",
            "UNSUPPORTED 0.1",
            "U 0 1 1 0x2000fa00 0",
            "W 4",
            write(BAR0 + 0x10A4A0, 16),
        ):
            with self.assertRaises(ValueError):
                trace.summary(sample() + [event], BAR0, BAR3)

    def test_native_unknown(self):
        benign = "UNKNOWN 0.000010 3 0x10000080 00,00,00 0x0 0"
        self.assertEqual(trace.summary([benign] + sample(), BAR0, BAR3)[24]["count"], 1)
        with self.assertRaises(ValueError):
            trace.summary(
                [benign.replace("0x10000080", "0x20008200")] + sample(), BAR0, BAR3
            )

    def test_short_unrelated_unit(self):
        other = sample(unit=10, slot=0)
        short = other[:5] + other[-1:]
        self.assertEqual(trace.summary(short + sample(), BAR0, BAR3)[24]["count"], 1)
        target = sample()
        with self.assertRaises(ValueError):
            trace.summary(target[:5] + target[-1:], BAR0, BAR3)

    def test_bad_header(self):
        with self.assertRaises(ValueError):
            trace.summary(sample(n=8), BAR0, BAR3)
        with self.assertRaises(ValueError):
            trace.summary(sample()[1:], BAR0, BAR3)


if __name__ == "__main__":
    unittest.main()
