"""Patch one file inside an ISO9660 image by appending replacement bytes and
updating the file's directory record (LBA + size, both endians).

Usage:
    python tools/patch_iso.py SOURCE.iso /PSP_GAME/.../file.mc1 replacement.bin OUTPUT.iso
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

SECTOR = 2048


def read_pvd(iso: Path):
    with iso.open("rb") as f:
        f.seek(16 * SECTOR)
        pvd = f.read(SECTOR)
    if pvd[1:6] != b"CD001":
        raise ValueError("not an ISO9660 image")
    root = pvd[156:156 + 34]
    root_lba = struct.unpack_from("<I", root, 2)[0]
    root_size = struct.unpack_from("<I", root, 10)[0]
    return root_lba, root_size


def parse_dir(iso: Path, lba: int, size: int):
    with iso.open("rb") as f:
        f.seek(lba * SECTOR)
        data = f.read(size)
    entries = []
    i = 0
    while i < len(data):
        length = data[i]
        if length == 0:
            i = ((i // SECTOR) + 1) * SECTOR
            continue
        rec = data[i:i + length]
        child_lba = struct.unpack_from("<I", rec, 2)[0]
        child_size = struct.unpack_from("<I", rec, 10)[0]
        flags = rec[25]
        name_len = rec[32]
        name = rec[33:33 + name_len]
        is_dir = bool(flags & 2)
        if not (name_len == 1 and name in (b"\x00", b"\x01")):
            entries.append({
                "name": name.decode("ascii", "replace"),
                "is_dir": is_dir,
                "lba": child_lba,
                "size": child_size,
                "rec_abs": lba * SECTOR + i,
            })
        i += length
    return entries


def find_record(iso: Path, target: str):
    parts = [p for p in target.strip("/").split("/") if p]
    root_lba, root_size = read_pvd(iso)
    cur_lba, cur_size = root_lba, root_size
    for idx, part in enumerate(parts):
        entries = parse_dir(iso, cur_lba, cur_size)
        match = None
        for e in entries:
            if e["name"] == part:
                match = e
                break
        if match is None:
            raise FileNotFoundError(f"component not found: {part} (in {target})")
        if idx == len(parts) - 1:
            return match
        if not match["is_dir"]:
            raise NotADirectoryError(part)
        cur_lba, cur_size = match["lba"], match["size"]
    raise RuntimeError("unreachable")


def main(argv):
    if len(argv) != 4:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    src = Path(argv[0]); target = argv[1]; repl = Path(argv[2]); out = Path(argv[3])
    if not src.is_file() or not repl.is_file():
        print("source/replacement missing", file=sys.stderr)
        return 2
    rec = find_record(src, target)
    new_data = repl.read_bytes()
    # copy source iso
    out.parent.mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copyfile(src, out)
    # append
    with out.open("rb") as f:
        f.seek(0, 2)
        cur_size = f.tell()
    new_lba = (cur_size + SECTOR - 1) // SECTOR
    pad = new_lba * SECTOR - cur_size
    with out.open("ab") as f:
        if pad:
            f.write(b"\x00" * pad)
        f.write(new_data)
        # pad to sector
        total = new_lba * SECTOR + len(new_data)
        rem = (SECTOR - (len(new_data) % SECTOR)) % SECTOR
        f.write(b"\x00" * rem)
    # update record
    with out.open("r+b") as f:
        f.seek(rec["rec_abs"] + 2)
        f.write(struct.pack("<I", new_lba))
        f.seek(rec["rec_abs"] + 6)
        f.write(struct.pack(">I", new_lba))
        f.seek(rec["rec_abs"] + 10)
        f.write(struct.pack("<I", len(new_data)))
        f.seek(rec["rec_abs"] + 14)
        f.write(struct.pack(">I", len(new_data)))
    print(f"patched {target}: lba {rec['lba']}->{new_lba}, size {rec['size']}->{len(new_data)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
