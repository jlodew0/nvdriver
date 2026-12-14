"""Offline GP100 command queue summary for one Linux mmiotrace start.

Use physical BAR starts from resource rows 0 and 3 saved at capture time.
The surface offset is a hypothesis; only report complete, consistent requests.
No GPU access, payload export, or replay generation.
"""

import argparse
import collections
import hashlib
import json
import re
import sys

HEADS = {0x10A4A0: 0x200, 0x10A4A4: 0x8200}
ELEMENT = 0x800
COUNT = 16
RPC = 0x14
BODY = RPC + 0x10
# (unit, function) -> (reference request, body size), gp100_replay.rs
TARGETS = {(0x0C, 1): (11, 12), (0x14, 3): (24, 4), (0x13, 0x0D): (40, 0x204)}


def commands(lines, bar0, bar3, surface=0x8000):
    """Yield (reference ID, body) only for complete host writes before a head update."""
    first = bar3 + surface + HEADS[0x10A4A0]
    end = first + 2 * COUNT * ELEMENT
    if (
        min(bar0, bar3, surface) < 0
        or bar0 == bar3
        or any(first <= bar0 + h < end for h in HEADS)
    ):
        raise ValueError("invalid or overlapping queue addresses")
    data = bytearray(end - first)
    valid = bytearray(len(data))
    for line in lines:
        fields = line.split()
        if not fields:
            continue
        op = fields[0]
        if op == "MARK" and re.fullmatch(
            r"(?:lost\s+\d+\s+events?\.?|overrun\b.*)",
            " ".join(fields[2:]),
            re.IGNORECASE,
        ):
            raise ValueError("trace loss")
        if op in ("VERSION", "LSPCI", "PCIDEV", "MAP", "UNMAP", "MARK", "R"):
            continue
        if op not in ("W", "U", "UNKNOWN") or len(fields) < 6:
            raise ValueError("malformed or unsupported event")
        address = int(fields[3 if op == "UNKNOWN" else 4], 16)
        if op != "W":
            # The unknown instruction's access length is not reliable.
            if (
                first <= address < end
                or address - bar0 in HEADS
                or address == bar0 + 0x10A100
            ):
                raise ValueError("unknown queue access")
            continue
        width = int(fields[1])
        if width not in (1, 2, 4, 8):
            raise ValueError("invalid write width")
        value = int(fields[5], 16)
        if not 0 <= value < 1 << (width * 8):
            raise ValueError("invalid write value")
        if address == bar0 + 0x10A100 and value & 2:
            valid[:] = bytes(len(valid))
        if address < end and address + width > first:
            pos = address - first
            if pos < 0 or pos + width > len(data):
                raise ValueError("partial queue write")
            data[pos : pos + width] = value.to_bytes(width, "little")
            valid[pos : pos + width] = bytes([1]) * width
        queue = HEADS.get(address - bar0)
        if queue is None:
            continue
        if width != 4 or value >= COUNT:
            raise ValueError("invalid queue head")
        slot = (value - 1) % COUNT
        i = queue - 0x200 + slot * ELEMENT
        seen = valid[i : i + ELEMENT]
        valid[i : i + ELEMENT] = bytes(ELEMENT)
        if not any(seen):
            continue
        raw = data[i : i + ELEMENT]
        # An unrelated unit can use a shorter command format. Never
        # consult old slot bytes to decide whether it can be skipped.
        if not all(seen[:RPC]):
            raise ValueError("incomplete transport header")
        if raw[8] not in {unit for unit, _ in TARGETS}:
            continue
        if not all(seen[:BODY]):
            raise ValueError("incomplete command header")
        unit, fn = raw[RPC + 1 : RPC + 3]
        target = TARGETS.get((unit, fn))
        if target is None:
            continue
        ref, size = target
        if (
            raw[8] != unit
            or raw[9] != 12
            or raw[13] != raw[RPC]
            or int.from_bytes(raw[4:6], "little") != BODY + size
            or int.from_bytes(raw[16:20], "little")
            != int.from_bytes(raw[6:8], "little") + RPC
        ):
            raise ValueError("inconsistent command")
        if not all(seen[BODY : BODY + size]):
            raise ValueError("missing RPC bytes")
        yield ref, bytes(raw[BODY : BODY + size])


def summary(lines, bar0, bar3, surface=0x8000):
    counts = collections.Counter()
    digests = {}
    for ref, body in commands(lines, bar0, bar3, surface):
        counts[ref] += 1
        digests[ref] = hashlib.sha256(body).hexdigest()
    return {
        ref: {
            "count": counts[ref],
            "sha256": digests[ref] if counts[ref] == 1 else None,
        }
        for ref in (11, 24, 40)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bar0", "bar3", "surface"):
        parser.add_argument(
            "--" + name,
            type=lambda s: int(s, 0),
            required=name != "surface",
            default=0x8000,
        )
    args = parser.parse_args()
    try:
        report = summary(sys.stdin, args.bar0, args.bar3, args.surface)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report))
    return 0 if all(r["count"] == 1 for r in report.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
