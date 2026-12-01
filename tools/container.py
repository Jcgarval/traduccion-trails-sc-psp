"""Inspect (and optionally unpack) a Falcom container file.

Containers are `.dat`, `.bcc`, `.mcc`, `.mce`, `.mcp`, `.mcl`, `.mc1`, `.mc2`,
`.mc3`, `.mcz` and `map4/*.bin`. Format is documented in ``tools/common.py``.

    python tools/container.py work/extracted/disc1/.../map5/dt0001.dat
    python tools/container.py work/extracted/disc1/.../map5/dt0001.dat --unpack work/unpacked

``--unpack`` writes each payload as stored. Compressed entries stay compressed;
decompression is a separate, not-yet-implemented step (see ``specs/002-*``).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from common import IsoFormatError, iter_container_payloads


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--unpack", type=Path, help="write payloads under this directory")
    args = parser.parse_args(argv)

    blob = args.file.read_bytes()
    try:
        payloads = list(iter_container_payloads(blob))
    except IsoFormatError as exc:
        print(f"{args.file}: not a container: {exc}", file=sys.stderr)
        return 2

    print(f"{args.file}  {len(blob)} bytes  {len(payloads)} entries")
    for entry, data in payloads:
        kind = "lz" if entry.compressed else "raw"
        ratio = f"{entry.plain_size / entry.stored_size:.2f}" if entry.stored_size else "-"
        print(
            f"  {entry.name:<20} off={entry.offset:<9} stored={entry.stored_size:<9}"
            f" plain={entry.plain_size:<9} {kind:<3} ratio={ratio}"
        )
        if args.unpack:
            args.unpack.mkdir(parents=True, exist_ok=True)
            suffix = ".lz" if entry.compressed else ""
            (args.unpack / f"{entry.name}{suffix}").write_bytes(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
