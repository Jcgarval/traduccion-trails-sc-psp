"""Shared constants and helpers for the Trails in the Sky SC (PSP) toolchain.

Everything that touches the source ISOs goes through this module so that paths,
sector sizes and container assumptions are defined exactly once.

Conventions
-----------
* ISO paths are absolute *inside* the ISO and start with ``/`` (e.g.
  ``/PSP_GAME/USRDIR/data_sc/text/t_item._dt``).
* Disc numbers are ``1`` or ``2``.
* Nothing here writes to the source ISOs; they are opened ``"rb"`` only.
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parent.parent

SECTOR_SIZE = 2048
ISO_DIRNAME = "Legend of Heroes - Trails in the Sky - Second Chapter (USA) (PSN)"
DISCS = (1, 2)

TOOLS_DIR = ROOT / "tools"
WORK_DIR = ROOT / "work"
EXTRACT_DIR = WORK_DIR / "extracted"
BUILD_DIR = ROOT / "build"
TRANSLATION_DIR = ROOT / "translation"
QA_DIR = ROOT / "qa"

#: 16-byte name inside a Falcom container entry; the rest is reserved padding.
NAME_LEN = 16
#: One container entry: name[16] + offset + stored size + plain size + 8 pad.
ENTRY_SIZE = 32
#: Containers repeat the entry count four times before the entry table.
CONTAINER_HEADER_SIZE = 16


class IsoFormatError(ValueError):
    """Raised when a file does not look like the format we expected."""


def iso_path(disc: int) -> Path:
    """Absolute path of the source ISO for ``disc``."""
    if disc not in DISCS:
        raise ValueError(f"disc must be one of {DISCS}, got {disc!r}")
    return ROOT / ISO_DIRNAME / f"{ISO_DIRNAME} (Disc {disc}).iso"


def index_path(disc: int) -> Path:
    """Path of the committed ISO file index for ``disc``."""
    return TOOLS_DIR / f"index_disc{disc}.json"


def load_index(disc: int) -> dict[str, dict]:
    """Load the committed ISO index: ``{iso_path: {lba, size, dir}}``."""
    path = index_path(disc)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing; run `python tools/index_rom.py` first"
        )
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def read_iso_file(disc: int, iso_file: str, index: dict[str, dict] | None = None) -> bytes:
    """Read one file out of the ISO by its in-ISO absolute path."""
    idx = index if index is not None else load_index(disc)
    try:
        entry = idx[iso_file]
    except KeyError:
        raise KeyError(f"{iso_file!r} not in index_disc{disc}.json") from None
    if entry["dir"]:
        raise IsADirectoryError(iso_file)
    with iso_path(disc).open("rb") as fh:
        fh.seek(entry["lba"] * SECTOR_SIZE)
        return fh.read(entry["size"])


@dataclass(frozen=True)
class ContainerEntry:
    """One entry of a Falcom container (`.dat`, `.bcc`, `.mc1`, ...)."""

    name: str
    offset: int
    stored_size: int
    plain_size: int

    @property
    def compressed(self) -> bool:
        """True when the payload needs decompressing (``plain_size != 0``)."""
        return self.plain_size != 0

    @property
    def extension(self) -> str:
        return self.name.rsplit(".", 1)[-1].lower() if "." in self.name else ""


def parse_container_header(blob: bytes) -> list[ContainerEntry]:
    """Parse the entry table of a Falcom container.

    Layout (verified on `.dat`, `.bcc`, `.mcc`, `.mce`, `.mcp`, `.mcl`, `.mc1`,
    `.mc2`, `.mc3`, `.mcz` and `map4/*.bin`)::

        u32 count          (repeated four times)
        count * 32-byte entries: name[16] | u32 offset | u32 stored | u32 plain
                                 | 8 bytes reserved
        payloads at the given offsets

    Entries with ``plain_size == 0`` are stored raw (images); otherwise the
    payload is Falcom-LZ compressed and ``stored_size`` counts the compressed
    bytes. Raises :class:`IsoFormatError` on anything that does not fit.
    """
    if len(blob) < CONTAINER_HEADER_SIZE:
        raise IsoFormatError("file too short for a container header")
    counts = struct.unpack_from("<4I", blob, 0)
    if len(set(counts)) != 1:
        raise IsoFormatError(f"container count fields disagree: {counts}")
    count = counts[0]
    table_end = CONTAINER_HEADER_SIZE + count * ENTRY_SIZE
    if count == 0 or table_end > len(blob):
        raise IsoFormatError(f"implausible entry count {count} for {len(blob)} bytes")

    entries: list[ContainerEntry] = []
    for i in range(count):
        base = CONTAINER_HEADER_SIZE + i * ENTRY_SIZE
        raw_name = blob[base : base + NAME_LEN]
        name = raw_name.split(b"\x00", 1)[0].decode("ascii", "replace")
        if not name:
            raise IsoFormatError(f"entry {i} has an empty name")
        offset, stored, plain = struct.unpack_from("<III", blob, base + NAME_LEN)
        if offset > len(blob) or offset + stored > len(blob):
            raise IsoFormatError(
                f"entry {i} ({name}) points outside the file: "
                f"offset={offset} stored={stored} file={len(blob)}"
            )
        entries.append(ContainerEntry(name, offset, stored, plain))
    return entries


def iter_container_payloads(blob: bytes) -> Iterator[tuple[ContainerEntry, bytes]]:
    """Yield ``(entry, raw payload)`` for a container blob (payload still packed)."""
    for entry in parse_container_header(blob):
        yield entry, blob[entry.offset : entry.offset + entry.stored_size]


def extract_iso_path(disc: int, iso_file: str, dest_root: Path = EXTRACT_DIR) -> Path:
    """Copy one ISO file to ``work/extracted/disc<N>/<iso path>`` and return its path."""
    data = read_iso_file(disc, iso_file)
    dest = dest_root / f"disc{disc}" / iso_file.lstrip("/")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest
