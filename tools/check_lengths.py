#!/usr/bin/env python3
"""Report translated strings that do not fit the game's fixed boxes.

The PSP engine wraps dialogue automatically at the box width, so the only hard
limit is how many characters fit on one *page* (the text between two
``<0x02>``/``<0x03>`` control codes, which clear the box and wait for input).
English pages have a median of ~46 visible characters and a 99th percentile of
~122, which puts the box at roughly three lines of ~38 characters.

This tool measures the Spanish text of every record in a working corpus and
writes a worklist of the strings that need shortening, so the fix happens in
the translation (as the project rules demand) and not by shrinking the font.

Usage:
    python tools/check_lengths.py --disc 1
    python tools/check_lengths.py --disc all --out translation/working/length_report.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from common import DISCS, TRANSLATION_DIR

TOKEN_RE = re.compile(r"<0x[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]+)?>")
TAG_RE = re.compile(r"#[0-9]+[A-Za-z]?")
PAGE_RE = re.compile(r"<0x02>|<0x03>")

# Visible characters that fit on one page, per source family. Event dialogue
# boxes are the widest; menu/UI panels are narrower.
PAGE_LIMIT = {
    "event_strings": 110,
    "text_table_strings": 300,  # books/help pages are scrollable panels
    "battle_strings": 24,
}


def visible(text: str) -> int:
    return len(TAG_RE.sub("", TOKEN_RE.sub("", text)))


def page_lengths(text: str) -> list[int]:
    return [visible(p) for p in PAGE_RE.split(text) if p.strip()]


def check_disc(disc: int, working: Path | None) -> dict:
    path = working or TRANSLATION_DIR / "working" / f"disc{disc}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    report = {
        "disc": disc,
        "source": str(path),
        "counts": {},
        "over_limit": [],
    }
    for kind, limit in PAGE_LIMIT.items():
        records = data.get(kind, [])
        translated = over = 0
        worst = 0
        for rec in records:
            es = rec.get("spanish") or ""
            if not es or es == rec.get("text"):
                continue
            translated += 1
            pages = page_lengths(es)
            longest = max(pages) if pages else 0
            worst = max(worst, longest)
            if longest > limit:
                over += 1
                report["over_limit"].append(
                    {
                        "id": rec.get("id"),
                        "kind": kind,
                        "limit": limit,
                        "length": longest,
                        "english": rec.get("text", ""),
                        "spanish": es,
                        "iso_path": rec.get("iso_path") or rec.get("container_path"),
                        "offset": rec.get("offset"),
                        "entry_name": rec.get("entry_name"),
                    }
                )
        report["counts"][kind] = {
            "records": len(records),
            "translated": translated,
            "over_limit": over,
            "worst": worst,
            "limit": limit,
        }
    report["over_limit"].sort(key=lambda r: -r["length"])
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--disc", default="all", choices=["1", "2", "all"])
    ap.add_argument("--working", default=None, help="single working JSON to inspect")
    ap.add_argument("--out", default=None)
    ap.add_argument("--top", type=int, default=10, help="worst offenders to print")
    args = ap.parse_args(argv)

    discs = DISCS if args.disc == "all" else [int(args.disc)]
    reports = []
    for disc in discs:
        working = Path(args.working) if args.working else None
        report = check_disc(disc, working)
        reports.append(report)
        print(f"disc {disc}: {report['source']}")
        for kind, st in report["counts"].items():
            print(
                f"  {kind:20s} translated {st['translated']:6d}/{st['records']:6d}"
                f"  over {st['limit']:3d} chars: {st['over_limit']:5d}"
                f"  worst {st['worst']}"
            )
        for item in report["over_limit"][: args.top]:
            print(f"    {item['length']:4d}  {item['english'][:70]!r}")
            print(f"          {item['spanish'][:70]!r}")

    out = Path(args.out) if args.out else TRANSLATION_DIR / "working" / "length_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reports, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {out}")
    total_over = sum(r["counts"][k]["over_limit"] for r in reports for k in r["counts"])
    print(f"total strings needing shortening: {total_over}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
