#!/usr/bin/env python3
"""Apply the machine-translation cache onto the extracted corpus.

The cache written by ``tools/auto_translate.py`` is keyed by
``sha1("gemini|" + english_text)`` and stores the Spanish string with its
control tokens already restored. This tool walks a corpus file, copies every
record whose key is present into a new working file and leaves the rest
untouched, so a build can be exercised before the translation run finishes.

Usage:
    python tools/apply_cache.py --disc 1 --out translation/working/cache_disc1.json
    python tools/apply_cache.py --disc all
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from common import DISCS, TRANSLATION_DIR

KINDS = ("event_strings", "text_table_strings", "battle_strings")


def cache_key(src: str) -> str:
    return hashlib.sha1(("gemini|" + src).encode("utf-8")).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def apply_disc(disc: int, cache: dict, src_path: Path, out_path: Path) -> dict:
    data = load_json(src_path)
    stats = {"total": 0, "translated": 0, "empty": 0}
    for kind in KINDS:
        for rec in data.get(kind, []):
            stats["total"] += 1
            text = rec.get("text", "")
            hit = cache.get(cache_key(text)) if text else None
            if hit:
                rec["spanish"] = hit
                rec["status"] = "translated"
                stats["translated"] += 1
            else:
                # Drop stale values from earlier experimental runs so the build
                # never sees text that was not produced by the current backend.
                rec["spanish"] = ""
                rec["status"] = "pending"
                stats["empty"] += 1
    data["counts"] = dict(data.get("counts") or {})
    data["counts"]["translated"] = stats["translated"]
    data["counts"]["pending"] = stats["empty"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    stats["out"] = str(out_path)
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--disc", default="all", choices=["1", "2", "all"])
    ap.add_argument("--cache", default=str(TRANSLATION_DIR / "cache" / "mt_cache.json"))
    ap.add_argument("--out", default=None, help="output JSON (single disc only)")
    args = ap.parse_args(argv)

    cache = load_json(Path(args.cache))
    discs = DISCS if args.disc == "all" else [int(args.disc)]
    for disc in discs:
        src = TRANSLATION_DIR / "corpus" / f"disc{disc}.json"
        if not src.exists():
            src = TRANSLATION_DIR / "working" / f"disc{disc}.json"
        out = Path(args.out) if args.out else (
            TRANSLATION_DIR / "working" / f"cache_disc{disc}.json"
        )
        stats = apply_disc(disc, cache, src, out)
        print(
            f"disc {disc}: {stats['translated']}/{stats['total']} translated "
            f"({100 * stats['translated'] / max(stats['total'], 1):.1f}%) -> {out}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
