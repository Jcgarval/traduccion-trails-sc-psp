"""Rebuild ``tools/index_disc{1,2}.json`` from the source ISOs.

The index maps every file path inside the ISO to its location::

    "/PSP_GAME/USRDIR/data_sc/text/t_item._dt": {"lba": 1234, "size": 40284, "dir": false}

It is committed so that other tools never need to walk the directory tree again.
Run with ``--check`` to verify the committed indexes still match the ISOs
without rewriting them.

Usage:
    python tools/index_rom.py            # rewrite both indexes
    python tools/index_rom.py --check    # exit 1 if an index is stale
    python tools/index_rom.py 1          # only disc 1
"""

from __future__ import annotations

import json
import struct
import sys

from common import DISCS, SECTOR_SIZE, index_path, iso_path


def _read_dir(fh, lba: int, size: int) -> list[dict]:
    fh.seek(lba * SECTOR_SIZE)
    data = fh.read(size)
    entries: list[dict] = []
    i = 0
    while i < len(data):
        length = data[i]
        if length == 0:  # padding: skip to the next sector boundary
            i = ((i // SECTOR_SIZE) + 1) * SECTOR_SIZE
            continue
        record = data[i : i + length]
        lba_ = struct.unpack_from("<I", record, 2)[0]
        size_ = struct.unpack_from("<I", record, 10)[0]
        flags = record[25]
        name_len = record[32]
        name = record[33 : 33 + name_len]
        if not (name_len == 1 and name in (b"\x00", b"\x01")):
            entries.append(
                {
                    "lba": lba_,
                    "size": size_,
                    "dir": bool(flags & 2),
                    "name": name.decode("ascii", "replace"),
                }
            )
        i += length
    return entries


def index_iso(path) -> dict[str, dict]:
    """Walk the ISO9660 tree and return the full path -> location map."""
    result: dict[str, dict] = {}
    with open(path, "rb") as fh:
        fh.seek(16 * SECTOR_SIZE)
        pvd = fh.read(SECTOR_SIZE)
        if pvd[1:6] != b"CD001":
            raise ValueError(f"{path} is not an ISO9660 image")
        root = pvd[156 : 156 + 34]
        root_lba = struct.unpack_from("<I", root, 2)[0]
        root_size = struct.unpack_from("<I", root, 10)[0]

        def walk(lba: int, size: int, prefix: str) -> None:
            for entry in _read_dir(fh, lba, size):
                path_ = prefix + "/" + entry["name"]
                if entry["dir"]:
                    result[path_ + "/"] = {
                        "lba": entry["lba"],
                        "size": entry["size"],
                        "dir": True,
                    }
                    walk(entry["lba"], entry["size"], path_)
                else:
                    result[path_] = {
                        "lba": entry["lba"],
                        "size": entry["size"],
                        "dir": False,
                    }

        walk(root_lba, root_size, "")
    return result


def main(argv: list[str]) -> int:
    check = "--check" in argv
    discs = [int(a) for a in argv if a.isdigit()] or list(DISCS)
    failed = 0
    for disc in discs:
        fresh = index_iso(iso_path(disc))
        target = index_path(disc)
        if check:
            old = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
            if old != fresh:
                print(f"disc {disc}: STALE ({len(old)} indexed vs {len(fresh)} found)")
                failed += 1
            else:
                print(f"disc {disc}: ok ({len(fresh)} entries)")
            continue
        target.write_text(json.dumps(fresh, indent=0), encoding="utf-8")
        print(f"disc {disc}: wrote {target.name} with {len(fresh)} entries")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
