"""Determine what indexes jis2ucs.bin: raw Shift-JIS, or JIS X 0208 row/cell.

Question answered: for a known Shift-JIS pair from the corpus (0x84AA) and for textbook
characters (あ, Ａ, 、), which index convention makes jis2ucs.bin return the right Unicode?
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import ROOT  # noqa: E402

FONT = ROOT / "work" / "font" / "disc1" / "PSP_GAME" / "USRDIR" / "data_sc" / "system"


def sjis_to_jis(lead: int, trail: int) -> int:
    """Convert a Shift-JIS pair to a JIS X 0208 (row<<8)|cell code, both 0x21-based."""
    l = lead - (0x81 if lead < 0xA0 else 0xC1)
    t = trail - (0x40 if trail < 0x7F else 0x41)
    row = l * 2 + 0x21
    cell = t + 0x21
    if cell > 0x7E:
        row += 1
        cell -= 0x5E
    return (row << 8) | cell


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    jis2ucs = list(struct.unpack("<65536H", (FONT / "jis2ucs.bin").read_bytes()))

    cases = [
        (0x8140, "ideographic space U+3000"),
        (0x8141, "、 U+3001"),
        (0x8179, "【 U+3010"),
        (0x8260, "Ａ U+FF21"),
        (0x829F, "あ U+3042"),
        (0x84AA, "━ U+2501 (corpus box drawing)"),
        (0x84A0, "│ U+2502 (corpus box drawing)"),
        (0x889F, "亜 U+4E9C"),
    ]
    print("lead trail | sjis_index -> U+   | jis_index  -> U+")
    print("-" * 62)
    for sjis, label in cases:
        lead, trail = sjis >> 8, sjis & 0xFF
        jis = sjis_to_jis(lead, trail)
        a, b = jis2ucs[sjis], jis2ucs[jis]
        print(f"0x{sjis:04X} {label:<34} | 0x{sjis:04X} -> U+{a:04X} | 0x{jis:04X} -> U+{b:04X}")

    print("\n== coverage of each convention")
    for name, conv in (("raw SJIS index", lambda s: s), ("JIS row/cell index", None)):
        pass
    # nonzero count over the whole table, and where the nonzero entries cluster
    nz = [i for i in range(65536) if jis2ucs[i]]
    print(f"nonzero entries: {len(nz)}")
    from collections import Counter
    hi = Counter(i >> 8 for i in nz)
    print("high byte histogram (top 12):", hi.most_common(12))

    # If the table is JIS-indexed, only 0x21..0x7E rows should be populated.
    out_of_jis = [i for i in nz if not (0x21 <= (i >> 8) <= 0x7E and 0x21 <= (i & 0xFF) <= 0x7E)]
    print(f"nonzero entries outside the JIS 0x2121..0x7E7E grid: {len(out_of_jis)}")
    if out_of_jis:
        print("  first 10:", ", ".join(f"0x{i:04X}->U+{jis2ucs[i]:04X}" for i in out_of_jis[:10]))

    print("\n== is the mapping injective over the JIS grid?")
    seen: dict[int, int] = {}
    dupes = 0
    for i in range(0x2121, 0x7F7F):
        v = jis2ucs[i]
        if not v:
            continue
        if v in seen:
            dupes += 1
        else:
            seen[v] = i
    print(f"  distinct targets {len(seen)}, duplicate targets {dupes}")


if __name__ == "__main__":
    main()
