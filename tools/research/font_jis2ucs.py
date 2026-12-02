"""Decode jis2ucs.bin / ucs2jis.bin as 65536-entry u16 tables and test the corpus bytes.

Question answered: does jis2ucs.bin map the Shift-JIS byte pairs we see in the corpus
(0x84AA, 0x84A0, 0x8179) to the expected box-drawing / bracket code points, and does it
have any mapping to U+00E1/U+00F1/U+00BF/U+00A1/U+00FC?
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import ROOT  # noqa: E402

FONT = ROOT / "work" / "font" / "disc1" / "PSP_GAME" / "USRDIR" / "data_sc" / "system"

SAMPLES = {
    0x84AA: "━ U+2501 box drawings heavy horizontal",
    0x84A0: "│ U+2502 box drawings light vertical",
    0x8179: "【 U+3010 left black lenticular bracket",
    0x8141: "Ａ U+FF21 fullwidth latin capital A",
    0x829F: "あ U+3042 hiragana A",
    0x889F: "亜 U+4E9C",
}


def load(name: str) -> list[int]:
    blob = (FONT / name).read_bytes()
    assert len(blob) == 131072, (name, len(blob))
    return list(struct.unpack("<65536H", blob))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    jis2ucs = load("jis2ucs.bin")
    ucs2jis = load("ucs2jis.bin")

    print("== identity prefix check")
    ident = [i for i in range(65536) if jis2ucs[i] == i]
    print(f"jis2ucs: {len(ident)} entries are identity; first non-identity index = "
          f"{next((i for i in range(65536) if jis2ucs[i] != i), None)}")
    ident_u = [i for i in range(65536) if ucs2jis[i] == i]
    print(f"ucs2jis: {len(ident_u)} entries are identity; first non-identity index = "
          f"{next((i for i in range(65536) if ucs2jis[i] != i), None)}")

    print("\n== jis2ucs lookups for corpus byte pairs")
    for code, expect in SAMPLES.items():
        v = jis2ucs[code]
        ch = chr(v) if v else "-"
        print(f"  0x{code:04X} -> U+{v:04X} {ch!r:>8}   ({expect})")

    print("\n== jis2ucs round-trip consistency")
    bad = sum(1 for c in range(65536) if jis2ucs[c] and ucs2jis[jis2ucs[c]] != c)
    print(f"  entries where ucs2jis[jis2ucs[c]] != c: {bad}")

    print("\n== reverse: do the Spanish code points exist in ucs2jis?")
    for cp, name in [(0xE1, "á"), (0xC1, "Á"), (0xE9, "é"), (0xED, "í"), (0xF3, "ó"),
                     (0xFA, "ú"), (0xF1, "ñ"), (0xD1, "Ñ"), (0xFC, "ü"), (0xDC, "Ü"),
                     (0xBF, "¿"), (0xA1, "¡"), (0xE0, "à"), (0xE7, "ç")]:
        j = ucs2jis[cp]
        print(f"  U+{cp:04X} {name} -> ucs2jis = 0x{j:04X}"
              f"{'  (identity/zero, no SJIS glyph)' if j in (0, cp) else ''}")

    print("\n== how many ucs2jis entries are non-zero and non-identity?")
    nz = [i for i in range(65536) if ucs2jis[i] not in (0, i)]
    print(f"  {len(nz)}; first 8: " + ", ".join(f"U+{i:04X}->0x{ucs2jis[i]:04X}" for i in nz[:8]))

    print("\n== jis2ucs coverage: distinct non-zero targets")
    tgt = {jis2ucs[c] for c in range(65536) if jis2ucs[c]}
    print(f"  {len(tgt)} distinct code points reachable from jis2ucs")


if __name__ == "__main__":
    main()
