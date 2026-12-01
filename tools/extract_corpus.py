"""Extract the translatable text corpus from a Trails in the Sky SC (PSP) disc.

Produces ``translation/corpus/disc{N}.json`` and ``translation/corpus/manifest.json``.

Sources:
  * Event scripts: ``data_sc/map4/*.mc1`` -> entries named ``*.bin`` (mode 2).
  * Text tables: ``data_sc/text/*._dt`` (Format A).
  * Battle text: ``data_sc/battle/dat/dt3*._dt``.

Usage:
    python tools/extract_corpus.py
    python tools/extract_corpus.py --disc 1
    python tools/extract_corpus.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import tempfile
from pathlib import Path

from common import (
    DISCS,
    TRANSLATION_DIR,
    iso_path,
    load_index,
    parse_container_header,
    read_iso_file,
)
from lz import LzError, decompress_entry, parse_entry_header
import script as script_mod

OUT_DIR_DEFAULT = TRANSLATION_DIR / "corpus"
MANIFEST_DEFAULT_NAME = "manifest.json"

LETTER_BYTES = set(range(0x41, 0x5B)) | set(range(0x61, 0x7B))


def has_letter(data: bytes) -> bool:
    return any(b in LETTER_BYTES for b in data)


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, sort_keys=True, indent=2, ensure_ascii=False)
        fh.write("\n")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Text-table (Format A) parsing
# ---------------------------------------------------------------------------


def parse_format_a(data: bytes) -> list[int]:
    if len(data) < 2:
        raise ValueError("file too short for Format-A header")
    table_bytes = struct.unpack_from("<H", data, 0)[0]
    count = table_bytes // 2
    if count == 0:
        raise ValueError("Format-A offset table is empty")
    if 2 + count * 2 > len(data):
        raise ValueError(
            f"Format-A offset table exceeds file: {2 + count * 2} > {len(data)}"
        )
    offsets = list(struct.unpack_from(f"<{count}H", data, 2))
    if len(offsets) > 1:
        last = offsets[-1]
        prev = offsets[-2]
        if last == 0 or last >= len(data) or last < prev:
            offsets = offsets[:-1]
    for i in range(1, len(offsets)):
        if offsets[i] < offsets[i - 1]:
            raise ValueError(
                f"Format-A offsets not monotonic at {i}: "
                f"{offsets[i - 1]} -> {offsets[i]}"
            )
    if offsets and offsets[0] < 2 + count * 2:
        raise ValueError(
            f"Format-A first offset {offsets[0]} overlaps offset table "
            f"({2 + count * 2})"
        )
    if not offsets:
        raise ValueError("Format-A offset table is empty")
    return offsets


def split_nul_segments(record: bytes) -> list[bytes]:
    segs: list[bytes] = []
    n = len(record)
    pos = 0
    while pos < n:
        seg_start = pos
        while pos < n and record[pos] != 0:
            pos += 1
        if pos < n:
            pos += 1  # include terminating NUL
        seg = record[seg_start:pos]
        if seg:
            segs.append(seg)
    return segs


def extract_text_table_strings(
    disc: int, iso_path_str: str, data: bytes, battle: bool,
    format_a: bool = True,
) -> tuple[list[dict], str | None]:
    """Return (records, error_reason). error_reason None on success."""
    if format_a:
        try:
            offsets = parse_format_a(data)
        except ValueError as exc:
            return [], str(exc)
    else:
        offsets = [0]

    records: list[dict] = []
    string_index = 0
    for i in range(len(offsets)):
        start = offsets[i]
        if start >= len(data):
            continue
        end = offsets[i + 1] if i + 1 < len(offsets) else len(data)
        if end < start:
            end = len(data)
        if end > len(data):
            end = len(data)
        record_bytes = data[start:end]

        pos = 0
        n = len(record_bytes)
        while pos < n:
            seg_start_rel = pos
            while pos < n and record_bytes[pos] != 0:
                pos += 1
            if pos < n:
                pos += 1
            seg = record_bytes[seg_start_rel:pos]
            if not seg:
                continue
            if not has_letter(seg):
                continue
            if battle:
                core = seg[:-1] if seg.endswith(b"\x00") else seg
                low = core.lower()
                if low.endswith(b".eff") or low.endswith(b".x"):
                    continue
                # Backslash-bearing segments are dropped only when they are not
                # printable text (binary noise). Printable ones such as enemy
                # descriptions that encode line breaks as "\\n" are kept.
                if b"\\" in seg and not all(
                    (32 <= b < 127) or b in (9, 10, 13, 0x5C) for b in core
                ):
                    continue
                # Segments shorter than 4 bytes (including the terminator) are
                # at most 3 characters and are enum/binary tokens, not prose;
                # validated by inspection (only ~101 distinct printable short
                # strings, all 1-2 letter codes).
                if len(seg) < 4:
                    continue

            core = seg[:-1] if seg.endswith(b"\x00") else seg
            text = core.decode("latin-1")
            abs_offset = start + seg_start_rel
            rid = f"d{disc}:{iso_path_str}:{string_index}"
            records.append(
                {
                    "id": rid,
                    "iso_path": iso_path_str,
                    "string_index": string_index,
                    "offset": abs_offset,
                    "length": len(seg),
                    "raw_hex": seg.hex(),
                    "text": text,
                }
            )
            string_index += 1

    return records, None


# ---------------------------------------------------------------------------
# Event-script extraction
# ---------------------------------------------------------------------------


def extract_event_strings(
    disc: int, iso_path_str: str, data: bytes
) -> tuple[list[dict], list[dict], str | None]:
    """Return (string_records, blockers_for_this_file, file_error)."""
    string_records: list[dict] = []
    blockers: list[dict] = []
    file_error: str | None = None

    try:
        entries = parse_container_header(data)  # may raise IsoFormatError
    except Exception as exc:  # noqa: BLE001 - recorded as blocker
        return string_records, blockers, f"container parse failed: {exc}"

    # sort entries by name for determinism
    for centry in sorted(entries, key=lambda e: e.name):
        if not centry.name.endswith(".bin"):
            continue
        payload = data[centry.offset : centry.offset + centry.stored_size]

        # detect mode
        try:
            plain_size, mode, stream_len = parse_entry_header(payload)
        except LzError as exc:
            blockers.append(
                {
                    "disc": disc,
                    "path": iso_path_str,
                    "entry": centry.name,
                    "reason": f"non-mode-2 or undecodable entry header: {exc}",
                }
            )
            continue
        if mode != 2:
            blockers.append(
                {
                    "disc": disc,
                    "path": iso_path_str,
                    "entry": centry.name,
                    "reason": f"unsupported compression mode {mode}",
                }
            )
            continue

        # decompress
        try:
            script_bytes = decompress_entry(payload)
        except LzError as exc:
            blockers.append(
                {
                    "disc": disc,
                    "path": iso_path_str,
                    "entry": centry.name,
                    "reason": f"decompression failed: {exc}",
                }
            )
            continue

        # parse script
        try:
            hdr = script_mod.parse_header(script_bytes)
            blocks = script_mod.extract_text(script_bytes, hdr)
        except Exception as exc:  # noqa: BLE001
            blockers.append(
                {
                    "disc": disc,
                    "path": iso_path_str,
                    "entry": centry.name,
                    "reason": f"script parse failed: {exc}",
                }
            )
            continue

        block_id = 0
        for block in blocks:
            if isinstance(block, dict) and "_error" in block:
                blockers.append(
                    {
                        "disc": disc,
                        "path": iso_path_str,
                        "entry": centry.name,
                        "reason": (
                            f"script walk error at offset "
                            f"{block.get('offset')}: {block.get('_error')}"
                        ),
                    }
                )
                block_id += 1
                continue

            strings = block.get("strings", []) if isinstance(block, dict) else []
            if not strings:
                block_id += 1
                continue

            opcode = block.get("opcode")
            name = block.get("name")
            for si, s in enumerate(strings):
                text = s.get("text", "")
                m = re.match(r"^(#\d+F)", text)
                speaker_tag = m.group(1) if m else None
                rid = (
                    f"d{disc}:{iso_path_str}:{centry.name}"
                    f":b{block_id}:s{si}"
                )
                string_records.append(
                    {
                        "id": rid,
                        "disc": disc,
                        "container_path": iso_path_str,
                        "entry_name": centry.name,
                        "block_id": block_id,
                        "string_index": si,
                        "opcode": opcode,
                        "name": name,
                        "speaker_tag": speaker_tag,
                        "offset": s.get("offset"),
                        "length": s.get("length"),
                        "raw_hex": s.get("raw_hex"),
                        "text": text,
                    }
                )
            block_id += 1

    return string_records, blockers, file_error


# ---------------------------------------------------------------------------
# Per-disc extraction
# ---------------------------------------------------------------------------


def extract_disc(disc: int) -> tuple[dict, list[dict], list[dict]]:
    """Return (corpus_dict, manifest_sources, blockers_list)."""
    index = load_index(disc)
    event_strings: list[dict] = []
    text_table_strings: list[dict] = []
    battle_strings: list[dict] = []
    blockers: list[dict] = []
    sources: list[dict] = []

    # --- event scripts: all map4/*.mc1 (mode filter applied per entry) ---
    mc1_paths = sorted(
        p
        for p in index
        if (not index[p]["dir"])
        and "/map4/" in p
        and p.endswith(".mc1")
    )
    for ipath in mc1_paths:
        data = read_iso_file(disc, ipath, index)
        src_status = "ok"
        src_count = 0
        recs, blks, ferr = extract_event_strings(disc, ipath, data)
        event_strings.extend(recs)
        src_count += len(recs)
        blockers.extend(blks)
        if ferr:
            blockers.append(
                {
                    "disc": disc,
                    "path": ipath,
                    "entry": None,
                    "reason": ferr,
                }
            )
            src_status = "blocked"
        if blks:
            src_status = "partial" if src_count > 0 else "blocked"
        sources.append(
            {
                "disc": disc,
                "path": ipath,
                "size": len(data),
                "sha256": sha256_bytes(data),
                "status": src_status,
                "string_count": src_count,
            }
        )

    # --- text tables: data_sc/text/*._dt ---
    text_paths = sorted(
        p
        for p in index
        if (not index[p]["dir"])
        and "/data_sc/text/" in p
        and p.endswith("._dt")
    )
    for ipath in text_paths:
        data = read_iso_file(disc, ipath, index)
        recs, err = extract_text_table_strings(disc, ipath, data, battle=False)
        src_status = "ok"
        src_count = 0
        if err:
            blockers.append(
                {
                    "disc": disc,
                    "path": ipath,
                    "entry": None,
                    "reason": f"text table Format-A parse failed: {err}",
                }
            )
            src_status = "blocked"
        else:
            text_table_strings.extend(recs)
            src_count = len(recs)
        sources.append(
            {
                "disc": disc,
                "path": ipath,
                "size": len(data),
                "sha256": sha256_bytes(data),
                "status": src_status,
                "string_count": src_count,
            }
        )

    # --- battle text: data_sc/battle/dat/dt3*._dt ---
    battle_paths = sorted(
        p
        for p in index
        if (not index[p]["dir"])
        and "/data_sc/battle/dat/" in p
        and p.split("/")[-1].startswith("dt3")
        and p.endswith("._dt")
    )
    for ipath in battle_paths:
        data = read_iso_file(disc, ipath, index)
        recs, err = extract_text_table_strings(disc, ipath, data, battle=True, format_a=False)
        src_status = "ok"
        src_count = 0
        if err:
            blockers.append(
                {
                    "disc": disc,
                    "path": ipath,
                    "entry": None,
                    "reason": f"battle table Format-A parse failed: {err}",
                }
            )
            src_status = "blocked"
        else:
            battle_strings.extend(recs)
            src_count = len(recs)
        sources.append(
            {
                "disc": disc,
                "path": ipath,
                "size": len(data),
                "sha256": sha256_bytes(data),
                "status": src_status,
                "string_count": src_count,
            }
        )

    # sort string lists
    event_strings.sort(
        key=lambda r: (
            r.get("container_path", ""),
            r.get("entry_name", ""),
            r.get("block_id", 0),
            r.get("string_index", 0),
        )
    )
    text_table_strings.sort(key=lambda r: (r.get("iso_path", ""), r.get("offset", 0)))
    battle_strings.sort(key=lambda r: (r.get("iso_path", ""), r.get("offset", 0)))
    blockers.sort(key=lambda r: (r.get("path", ""), str(r.get("entry")), r.get("reason", "")))

    corpus = {
        "disc": disc,
        "event_strings": event_strings,
        "text_table_strings": text_table_strings,
        "battle_strings": battle_strings,
        "blockers": blockers,
        "counts": {
            "event_strings": len(event_strings),
            "text_table_strings": len(text_table_strings),
            "battle_strings": len(battle_strings),
            "blockers": len(blockers),
        },
    }
    return corpus, sources, blockers


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build(discs: list[int], out_dir: Path, manifest_path: Path) -> None:
    all_sources: list[dict] = []
    all_blockers: list[dict] = []
    totals = {
        "event_strings": 0,
        "text_table_strings": 0,
        "battle_strings": 0,
        "blockers": 0,
    }

    for disc in discs:
        corpus, sources, blockers = extract_disc(disc)
        out_path = out_dir / f"disc{disc}.json"
        write_json(out_path, corpus)
        all_sources.extend(sources)
        # blockers with disc already included
        all_blockers.extend(blockers)
        totals["event_strings"] += corpus["counts"]["event_strings"]
        totals["text_table_strings"] += corpus["counts"]["text_table_strings"]
        totals["battle_strings"] += corpus["counts"]["battle_strings"]
        totals["blockers"] += corpus["counts"]["blockers"]

    all_sources.sort(key=lambda s: (s["disc"], s["path"]))
    all_blockers.sort(key=lambda b: (b["disc"], b["path"], str(b.get("entry")), b.get("reason", "")))

    manifest = {
        "discs": discs,
        "sources": all_sources,
        "blocked": all_blockers,
        "counts": {
            "discs": discs,
            "event_strings": totals["event_strings"],
            "text_table_strings": totals["text_table_strings"],
            "battle_strings": totals["battle_strings"],
            "blockers": totals["blockers"],
        },
    }
    write_json(manifest_path, manifest)


def run_check(discs: list[int], out_dir: Path, manifest_path: Path) -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp_out = Path(td) / "corpus"
        tmp_manifest = tmp_out / MANIFEST_DEFAULT_NAME
        # respect manifest filename? use default name in tmp
        build(discs, tmp_out, tmp_manifest)

        # compare
        ok = True
        # disc files
        for disc in discs:
            target = out_dir / f"disc{disc}.json"
            cand = tmp_out / f"disc{disc}.json"
            if not target.exists():
                print(f"MISSING: {target}")
                ok = False
                continue
            if target.read_bytes() != cand.read_bytes():
                print(f"DIFFER: {target}")
                ok = False
        # manifest
        if not manifest_path.exists():
            print(f"MISSING: {manifest_path}")
            ok = False
        else:
            if manifest_path.read_bytes() != tmp_manifest.read_bytes():
                print(f"DIFFER: {manifest_path}")
                ok = False

    if ok:
        print("check: all outputs identical")
        return 0
    return 1


def parse_disc_arg(value: str) -> list[int]:
    if value == "all":
        return list(DISCS)
    if value == "1":
        return [1]
    if value == "2":
        return [2]
    raise argparse.ArgumentTypeError(f"invalid disc: {value!r}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--disc", default="all", help="1, 2, or all (default all)")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR_DEFAULT, help="output directory")
    parser.add_argument(
        "--manifest", type=Path, default=None, help="manifest path (default out-dir/manifest.json)"
    )
    parser.add_argument("--check", action="store_true", help="regenerate to temp and compare")
    args = parser.parse_args(argv)

    discs = parse_disc_arg(args.disc)
    out_dir = args.out_dir
    manifest_path = args.manifest if args.manifest is not None else out_dir / MANIFEST_DEFAULT_NAME

    if args.check:
        return run_check(discs, out_dir, manifest_path)

    build(discs, out_dir, manifest_path)
    print(f"wrote corpus for discs {discs} -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))