"""Rebuild a Falcom container with substituted entry payloads.

The entry table is parsed with ``common.parse_container_header``. Replacement
payloads are *stored bytes*: a compressed entry must be given a complete
Falcom BZip mode-2 payload (as produced by ``tools/lz.py compress``), while a
raw entry takes the file bytes verbatim. Untouched payloads are copied
byte-for-byte; offsets, stored sizes and plain sizes are recomputed.

    python tools/container_build.py IN --replace NAME=PATH [--replace ...] --out OUT
    python tools/container_build.py IN --replace-dir DIR --out OUT
    python tools/container_build.py IN --replace-json map.json --out OUT

The rebuilt container is re-parsed before it is written, so a malformed table
can never reach ``OUT``. Exit code 2 means the input was not a container.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

from common import (
    CONTAINER_HEADER_SIZE,
    ENTRY_SIZE,
    NAME_LEN,
    ContainerEntry,
    IsoFormatError,
    parse_container_header,
)
from lz import LzError, decompress_entry, parse_entry_header


def _read_replacement(path: Path) -> bytes:
    if not path.is_file():
        raise FileNotFoundError(f"replacement payload {path} does not exist")
    return path.read_bytes()


def _entry_payload(blob: bytes, entry: ContainerEntry) -> bytes:
    return blob[entry.offset : entry.offset + entry.stored_size]


def _payload_plain_size(entry: ContainerEntry, payload: bytes) -> int:
    """Validate a replacement payload and return the plain size to store."""
    if not entry.compressed:
        return 0
    try:
        parse_entry_header(payload)
        return len(decompress_entry(payload))
    except LzError as exc:
        raise LzError(
            f"replacement for compressed entry {entry.name!r} is not a valid "
            f"BZip mode-2 payload: {exc}"
        ) from exc


def build_container(blob: bytes, replacements: dict[str, bytes]) -> bytes:
    """Return a rebuilt container with ``replacements`` applied by entry name."""
    entries = parse_container_header(blob)
    known = {entry.name for entry in entries}
    unknown = sorted(set(replacements) - known)
    if unknown:
        raise ValueError(
            "replacement names not in the container: "
            + ", ".join(repr(name) for name in unknown)
            + f"; container has {len(entries)} entries"
        )

    count = len(entries)
    payloads: list[bytes] = []
    plain_sizes: list[int] = []
    for entry in entries:
        if entry.name in replacements:
            payload = replacements[entry.name]
            payloads.append(payload)
            plain_sizes.append(_payload_plain_size(entry, payload))
        else:
            payloads.append(_entry_payload(blob, entry))
            plain_sizes.append(entry.plain_size)

    table = bytearray()
    offset = CONTAINER_HEADER_SIZE + count * ENTRY_SIZE
    for index, (entry, payload, plain_size) in enumerate(
        zip(entries, payloads, plain_sizes)
    ):
        base = CONTAINER_HEADER_SIZE + index * ENTRY_SIZE
        # Keep the original name bytes and reserved padding: names are never
        # changed, and untouched entries must stay byte-for-byte identical.
        table += blob[base : base + NAME_LEN]
        table += struct.pack("<III", offset, len(payload), plain_size)
        table += blob[base + NAME_LEN + 12 : base + ENTRY_SIZE]
        offset += len(payload)

    out = struct.pack("<4I", count, count, count, count) + bytes(table) + b"".join(payloads)

    # Re-parse and cross-check before returning; never emit a broken table.
    rebuilt = parse_container_header(out)
    if [entry.name for entry in rebuilt] != [entry.name for entry in entries]:
        raise IsoFormatError("rebuilt entry names/order differ from the original")
    if len(rebuilt) != count:
        raise IsoFormatError("rebuilt entry count differs from the original")
    for entry, payload, plain_size in zip(rebuilt, payloads, plain_sizes):
        if entry.stored_size != len(payload) or entry.plain_size != plain_size:
            raise IsoFormatError(
                f"rebuilt entry {entry.name!r} has inconsistent sizes"
            )
        if entry.offset + entry.stored_size > len(out):
            raise IsoFormatError(f"rebuilt entry {entry.name!r} falls outside the file")
    return out


def _load_json_map(path: Path) -> dict[str, Path]:
    with path.open(encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"{path} must contain a JSON object mapping entry name -> path")
    mapping: dict[str, Path] = {}
    for name, value in raw.items():
        if not isinstance(name, str) or not isinstance(value, str):
            raise ValueError(f"{path}: invalid entry {name!r} -> {value!r}")
        mapping[name] = Path(value)
    return mapping


def collect_replacements(
    entries: list[ContainerEntry],
    specs: list[str],
    replace_dir: Path | None,
    replace_json: Path | None,
) -> dict[str, bytes]:
    mapping: dict[str, Path] = {}
    if replace_dir is not None:
        for entry in entries:
            candidate = replace_dir / entry.name
            if candidate.is_file():
                mapping[entry.name] = candidate
    if replace_json is not None:
        mapping.update(_load_json_map(replace_json))
    for spec in specs:
        name, sep, raw_path = spec.partition("=")
        if not sep or not name or not raw_path:
            raise ValueError(f"--replace expects NAME=PATH, got {spec!r}")
        mapping[name] = Path(raw_path)
    return {name: _read_replacement(path) for name, path in mapping.items()}


def write_manifest(
    path: Path,
    source: Path,
    output: Path,
    rebuilt: bytes,
    replacements: set[str],
) -> None:
    entries = parse_container_header(rebuilt)
    rows = []
    for entry in entries:
        payload = _entry_payload(rebuilt, entry)
        rows.append(
            {
                "name": entry.name,
                "replaced": entry.name in replacements,
                "offset": entry.offset,
                "stored_size": entry.stored_size,
                "plain_size": entry.plain_size,
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        )
    manifest = {
        "source": str(source),
        "output": str(output),
        "entry_count": len(entries),
        "replaced": sorted(replacements),
        "entries": rows,
    }
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path, help="source Falcom container")
    parser.add_argument(
        "--replace",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="store PATH as entry NAME (repeatable); PATH is the payload as stored",
    )
    parser.add_argument(
        "--replace-dir",
        type=Path,
        help="use DIR/<entry name> for every entry whose file exists",
    )
    parser.add_argument(
        "--replace-json",
        type=Path,
        help="JSON object mapping entry name -> payload path",
    )
    parser.add_argument("--out", type=Path, required=True, help="rebuilt container")
    parser.add_argument("--manifest", type=Path, help="optional JSON manifest")
    args = parser.parse_args(argv)

    blob = args.input.read_bytes()
    try:
        entries = parse_container_header(blob)
    except IsoFormatError as exc:
        print(f"{args.input}: not a container: {exc}", file=sys.stderr)
        return 2

    try:
        replacements = collect_replacements(
            entries, args.replace, args.replace_dir, args.replace_json
        )
        output = build_container(blob, replacements)
    except (OSError, ValueError) as exc:
        print(f"{args.input}: {exc}", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(output)
    if args.manifest is not None:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        write_manifest(args.manifest, args.input, args.out, output, set(replacements))
    print(
        f"{args.input} -> {args.out}  {len(blob)} -> {len(output)} bytes  "
        f"{len(entries)} entries, {len(replacements)} replaced"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
