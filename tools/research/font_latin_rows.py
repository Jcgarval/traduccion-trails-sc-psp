"""Dump the rows of jis2ucs.bin that fall outside standard JIS X 0208 (rows 9..15).

Question answered: are the JIS rows 0x29/0x2A a Latin-1 accented block added by Falcom, and
do the Spanish code points we need live there?
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import ROOT  # noqa: E402

FONT = ROOT / "work" / "font" / "disc1" / "PSP_GAME" / "USRDIR" / "data_sc" / "system"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    jis2ucs = list(struct.unpack("<65536H", (FONT / "jis2ucs.bin").read_bytes()))
    ucs2jis = list(struct.unpack("<65536H", (FONT / "ucs2jis.bin").read_bytes()))

    rows = sorted({i >> 8 for i in range(65536) if jis2ucs[i] and i >> 8})
    print("populated rows:", " ".join(f"0x{r:02X}" for r in rows))
    print()

    for row in (0x29, 0x2A):
        print(f"== row 0x{row:02X} (JIS ku {row - 0x20})")
        cells = [(row << 8) | c for c in range(0x21, 0x7F)]
        line = []
        for code in cells:
            v = jis2ucs[code]
            line.append(f"{code & 0xFF:02X}:{chr(v) if v else '.'}")
        for i in range(0, len(line), 16):
            print("   " + " ".join(line[i:i + 16]))
        print()

    print("== full round-trip check jis2ucs -> ucs2jis over the whole grid")
    bad = [(c, jis2ucs[c], ucs2jis[jis2ucs[c]]) for c in range(0x2121, 0x7F7F)
           if jis2ucs[c] and ucs2jis[jis2ucs[c]] != c]
    print(f"   {len(bad)} mismatches")
    for c, u, back in bad[:20]:
        print(f"   0x{c:04X} -> U+{u:04X} -> 0x{back:04X}")

    print("\n== the Spanish set, both directions")
    need = "áéíóúÁÉÍÓÚñÑüÜ¿¡"
    for ch in need:
        cp = ord(ch)
        jis = ucs2jis[cp]
        back = jis2ucs[jis] if jis else 0
        ok = "OK" if back == cp else "BROKEN"
        print(f"  {ch} U+{cp:04X} -> JIS 0x{jis:04X} -> back U+{back:04X}  {ok}")


if __name__ == "__main__":
    main()
