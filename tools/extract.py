"""Copy files out of a source ISO into ``work/extracted/disc<N>/``.

The source ISOs are never written to. Run from the repository root:

    python tools/extract.py 1 /PSP_GAME/USRDIR/data_sc/text/t_item._dt
    python tools/extract.py 1 --prefix /PSP_GAME/USRDIR/data_sc/text/
    python tools/extract.py 2 --prefix /PSP_GAME/USRDIR/data_sc/map4/ --dry-run

Extracted files keep their in-ISO path, so a later rebuild can map them back.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from common import EXTRACT_DIR, load_index, read_iso_file


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("disc", type=int, choices=(1, 2))
    parser.add_argument("paths", nargs="*", help="exact in-ISO paths to extract")
    parser.add_argument("--prefix", help="extract every file under this in-ISO prefix")
    parser.add_argument("--dest", type=Path, default=EXTRACT_DIR, help="output root")
    parser.add_argument("--dry-run", action="store_true", help="list matches, write nothing")
    args = parser.parse_args(argv)

    if not args.paths and not args.prefix:
        parser.error("give at least one path or --prefix")

    index = load_index(args.disc)
    selected: list[str] = []
    for path in args.paths:
        if path not in index:
            print(f"not in ISO: {path}", file=sys.stderr)
            return 2
        selected.append(path)
    if args.prefix:
        selected.extend(k for k, v in index.items() if not v["dir"] and k.startswith(args.prefix))

    seen = set()
    written = 0
    for path in selected:
        if path in seen:
            continue
        seen.add(path)
        if args.dry_run:
            print(f"{index[path]['size']:>10}  {path}")
            continue
        data = read_iso_file(args.disc, path, index)
        dest = args.dest / f"disc{args.disc}" / path.lstrip("/")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        written += len(data)
        print(f"wrote {dest} ({len(data)} bytes)")
    if args.dry_run:
        print(f"{len(seen)} file(s) matched")
    else:
        print(f"{len(seen)} file(s), {written} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
