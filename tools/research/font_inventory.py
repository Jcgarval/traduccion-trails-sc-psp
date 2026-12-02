"""List font-related files in the ISO and copy them to work/font/ for probing.

Question answered: which font assets exist, what are their sizes and magic bytes?
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import ROOT, load_index, read_iso_file  # noqa: E402

DEST = ROOT / "work" / "font"
KEYWORDS = ("font", "jis2", "ucs2", "ascii", "sfont", "pspfont")


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    for disc in (1, 2):
        idx = load_index(disc)
        hits = [
            p for p in idx
            if not idx[p]["dir"] and any(k in p.lower() for k in KEYWORDS)
        ]
        print(f"=== disc{disc}: {len(hits)} candidate files")
        for p in sorted(hits):
            data = read_iso_file(disc, p, idx)
            head = data[:16].hex(" ")
            print(f"{idx[p]['size']:>9}  {head}  {p}")
            out = DEST / f"disc{disc}" / p.lstrip("/")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
        print()


if __name__ == "__main__":
    main()
