#!/usr/bin/env python3
"""Rebuild translated game files from the corpus and patch an ISO.

Reads ``translation/working/disc{N}.json`` (produced by ``tools/auto_translate.py``)
and writes the Spanish text back into the three source families:

  * event scripts  -> ``data_sc/map4/*.mc1`` (``.bin`` entry, LZ mode 2)
  * text tables    -> ``data_sc/text/*._dt``   (Format A: u16 table + u16 offsets)
  * battle text    -> ``data_sc/battle/dat/dt3*._dt`` (NUL segments, no table)

Rebuilt files are written under ``work/build/disc{N}/<iso path>`` and patched into
a copy of the ISO with the same append-and-update-record strategy as
``tools/patch_iso.py`` (but in a single pass, so the image is copied once).

Usage:
    python tools/build_translation.py --verify-noop
    python tools/build_translation.py --disc 1
    python tools/build_translation.py --disc all --rewrap
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
import sys
from pathlib import Path

from common import (
    BUILD_DIR,
    DISCS,
    TRANSLATION_DIR,
    WORK_DIR,
    iso_path,
    iter_container_payloads,
    load_index,
    read_iso_file,
)
from lz import compress_entry, decompress_entry
import script as script_mod
from container_build import build_container
from patch_iso import SECTOR, find_record
import extract_corpus as corpus_mod

TOKEN_RE = re.compile(r"<0x[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]+)?>")
TAG_RE = re.compile(r"#[0-9]+[A-Za-z]?")
PLACEHOLDER_RE = re.compile(r"<TAG_\d+>")

KIND_KEYS = ("event_strings", "text_table_strings", "battle_strings")


# ---------------------------------------------------------------------------
# Corpus helpers
# ---------------------------------------------------------------------------

def working_path(disc: int) -> Path:
    p = TRANSLATION_DIR / "working" / f"disc{disc}.json"
    if p.exists():
        return p
    return TRANSLATION_DIR / "corpus" / f"disc{disc}.json"


WORKING_OVERRIDE: Path | None = None


def load_disc(disc: int) -> dict:
    if WORKING_OVERRIDE is not None:
        return json.loads(WORKING_OVERRIDE.read_text(encoding="utf-8"))
    return json.loads(working_path(disc).read_text(encoding="utf-8"))


def clean_plain(text: str) -> str:
    """Remove engine tokens/control bytes to inspect the visible prose."""
    t = TOKEN_RE.sub("", text)
    t = TAG_RE.sub("", t)
    return "".join(ch for ch in t if ch >= " " or ch == "\t")


def is_prose(text: str) -> bool:
    """True when a string is human-readable text worth translating.

    Binary noise, file paths and token-only strings are rejected so they are
    never rewritten in the game files.
    """
    if not text:
        return False
    plain = clean_plain(text).strip()
    if not plain:
        return False
    if "\\" in plain or "/" in plain:
        return False
    if plain.lower().endswith((".eff", ".x", ".dat", ".bin", ".mc1")):
        return False
    letters = sum(1 for ch in plain if ch.isalpha())
    if letters < 3:
        return False
    if letters / len(plain) < 0.35:
        return False
    printable = sum(1 for ch in plain if ch.isprintable())
    if printable / len(plain) < 0.85:
        return False
    return True


def choose_text(record: dict) -> str | None:
    """Return the Spanish text to insert, or None to leave the string untouched."""
    en = record.get("text") or ""
    es = record.get("spanish") or ""
    if not es or es == en:
        return None
    if PLACEHOLDER_RE.search(es):
        return None
    if not is_prose(en):
        return None
    return es


def encode_text(text: str) -> bytes:
    return script_mod.encode_scp_text(text)


def encode_segment(text: str, original_raw: bytes) -> bytes:
    """Encode text; match the original trailing-NUL convention exactly."""
    enc = encode_text(text)
    had_nul = original_raw.endswith(b"\x00")
    if had_nul:
        if not enc.endswith(b"\x00"):
            enc += b"\x00"
    else:
        if enc.endswith(b"\x00"):
            enc = enc[:-1]
    return enc


# ---------------------------------------------------------------------------
# Optional line re-wrap
# ---------------------------------------------------------------------------

def _wrap_words(message: str, width: int, nl: str) -> str:
    words = message.split(" ")
    lines: list[str] = []
    cur = ""
    for word in words:
        cand = word if not cur else cur + " " + word
        if not cur or len(TOKEN_RE.sub("", cand)) <= width:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return nl.join(lines)


def rewrap(text: str, width: int) -> str:
    """Re-break explicit lines inside each message, keeping all control tokens."""
    # Event scripts render breaks as <0x01>; text tables keep raw \x01.
    nl = "<0x01>" if "<0x01>" in text else ("\x01" if "\x01" in text else None)
    if nl is None:
        return text
    ends = ["<0x02>", "<0x03>"] if "<0x02>" in text else ["\x02", "\x03"]
    pattern = "(" + "|".join(re.escape(t) for t in [nl] + ends) + ")"
    parts = re.split(pattern, text)
    out: list[str] = []
    for part in parts:
        if part == nl:
            continue  # drop old breaks, re-insert below
        if part in ends:
            out.append(part)
            continue
        out.append(_wrap_words(part, width, nl))
    return "".join(out)


# ---------------------------------------------------------------------------
# Rebuilders
# ---------------------------------------------------------------------------

def apply_splices(data: bytes, splices: list[tuple[int, int, bytes]]) -> bytes:
    out = bytearray()
    cur = 0
    for off, length, new in sorted(splices, key=lambda s: s[0]):
        if off < cur:
            raise ValueError(f"overlapping splice at {off:#x}")
        out += data[cur:off]
        out += new
        cur = off + length
    out += data[cur:]
    return bytes(out)


def rebuild_format_a(orig: bytes, splices: list[tuple[int, int, bytes]]) -> bytes:
    """Rebuild a Format-A text table, keeping its header bytes intact.

    Layout: ``u16 table_bytes``, ``u16 offsets[count]``, optional prefix, records.
    The original header (including the possibly-zero last offset) is preserved
    verbatim; only the offset values are rewritten.
    """
    offsets = corpus_mod.parse_format_a(orig)
    # Some tables end with a 0xFFFF sentinel followed by another structure;
    # keep only the monotonic run of real offsets.
    valid: list[int] = []
    for o in offsets:
        if o >= 0xFFFF or (valid and o < valid[-1]):
            break
        valid.append(o)
    offsets = valid
    count = len(offsets)
    header = bytearray(orig[: offsets[0]])
    new_offsets: list[int] = []
    parts: list[bytes] = []
    cur = offsets[0]
    for i in range(count):
        start = offsets[i]
        end = offsets[i + 1] if i + 1 < count else len(orig)
        rel = [(o - start, ln, nb) for (o, ln, nb) in splices if start <= o < end]
        record = apply_splices(orig[start:end], rel)
        new_offsets.append(cur)
        parts.append(record)
        cur += len(record)
    if cur > 0xFFFF:
        raise OverflowError(f"Format A table would be {cur} bytes (>65535)")
    struct.pack_into(f"<{count}H", header, 2, *new_offsets)
    return bytes(header) + b"".join(parts)


def rebuild_battle(orig: bytes, splices: list[tuple[int, int, bytes]]) -> bytes:
    return apply_splices(orig, splices)


def rebuild_event(blob: bytes, texts_by_bin: dict[str, dict[int, str]]) -> tuple[bytes, dict[str, int], list[str]]:
    """Rebuild every requested ``.bin`` entry inside one container.

    Returns ``(new_blob, applied_per_bin, errors)``. A ``.bin`` whose opcode walk
    fails is left untouched and reported; the other entries are still rebuilt.
    """
    payloads = {e.name: p for e, p in iter_container_payloads(blob)}
    entries_meta = {e.name: e for e, _ in iter_container_payloads(blob)}
    replacements: dict[str, bytes] = {}
    applied: dict[str, int] = {}
    errors: list[str] = []
    for bin_name, texts in texts_by_bin.items():
        entry = entries_meta.get(bin_name)
        if entry is None:
            errors.append(f"{bin_name}: not in container")
            continue
        payload = payloads[bin_name]
        script = decompress_entry(payload) if entry.compressed else payload
        hdr = script_mod.parse_header(script)
        items = script_mod.extract_text(script, hdr)
        bad = [e for e in items if "_error" in e]
        if bad:
            errors.append(f"{bin_name}: {len(bad)} walk errors, first: {bad[0]['_error']}")
            continue
        count = 0
        for e in items:
            for st in e.get("strings", []):
                new = texts.get(st["offset"])
                if new is not None:
                    st["text"] = new
                    count += 1
        if not count:
            applied[bin_name] = 0
            continue
        rebuilt = script_mod.reinsert_text(script, items, allow_length_change=True)
        if rebuilt == script:
            applied[bin_name] = 0
            continue
        replacements[bin_name] = compress_entry(rebuilt) if entry.compressed else rebuilt
        applied[bin_name] = count
    if not replacements:
        return blob, applied, errors
    return build_container(blob, replacements), applied, errors


# ---------------------------------------------------------------------------
# Grouping / build
# ---------------------------------------------------------------------------

def collect_splices(disc: int, data: dict, rewrap_on: bool):
    """Return (table_files, battle_files, event_files) of pending replacements."""
    tables: dict[str, list] = {}
    battles: dict[str, list] = {}
    events: dict[tuple[str, str], dict[int, str]] = {}
    stats = {"candidates": 0, "prose": 0, "rejected": 0}

    for kind in KIND_KEYS:
        for rec in data.get(kind, []):
            stats["candidates"] += 1
            new_text = choose_text(rec)
            if new_text is None:
                stats["rejected"] += 1
                continue
            stats["prose"] += 1
            if rewrap_on:
                width = {"event_strings": 40, "text_table_strings": 36,
                         "battle_strings": 28}[kind]
                new_text = rewrap(new_text, width)
            raw = bytes.fromhex(rec["raw_hex"])
            try:
                encoded = encode_segment(new_text, raw)
            except Exception:
                stats["rejected"] += 1
                continue
            if kind == "event_strings":
                events.setdefault(rec["container_path"], {}).setdefault(
                    rec["entry_name"], {}
                )[rec["offset"]] = new_text
            elif kind == "text_table_strings":
                tables.setdefault(rec["iso_path"], []).append((rec["offset"], len(raw), encoded))
            else:
                battles.setdefault(rec["iso_path"], []).append((rec["offset"], len(raw), encoded))
    return tables, battles, events, stats


def build_disc(disc: int, out_iso: Path | None, report_path: Path, rewrap_on: bool) -> dict:
    idx = load_index(disc)
    data = load_disc(disc)
    tables, battles, events, stats = collect_splices(disc, data, rewrap_on)

    out_dir = BUILD_DIR / f"disc{disc}"
    report = {"disc": disc, "stats": stats, "files": [], "skipped": []}
    replacements: dict[str, Path] = {}

    def record_result(iso_file: str, kind: str, ok: bool, detail: str = ""):
        item = {"path": iso_file, "kind": kind, "ok": ok}
        if detail:
            item["detail"] = detail
        report["files"].append(item)
        if not ok:
            report["skipped"].append(item)

    for iso_file, splices in sorted(tables.items()):
        try:
            orig = read_iso_file(disc, iso_file, idx)
            rebuilt = rebuild_format_a(orig, splices)
            dest = out_dir / iso_file.strip("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(rebuilt)
            replacements[iso_file] = dest
            record_result(iso_file, "text_table", True, f"{len(splices)} strings")
        except Exception as exc:
            record_result(iso_file, "text_table", False, str(exc))

    for iso_file, splices in sorted(battles.items()):
        try:
            orig = read_iso_file(disc, iso_file, idx)
            rebuilt = rebuild_battle(orig, splices)
            dest = out_dir / iso_file.strip("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(rebuilt)
            replacements[iso_file] = dest
            record_result(iso_file, "battle", True, f"{len(splices)} strings")
        except Exception as exc:
            record_result(iso_file, "battle", False, str(exc))

    for container, per_bin in sorted(events.items()):
        try:
            blob = read_iso_file(disc, container, idx)
            rebuilt, applied, errors = rebuild_event(blob, per_bin)
            for err in errors:
                record_result(container, "event", False, err)
            if rebuilt != blob:
                dest = out_dir / container.strip("/")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(rebuilt)
                replacements[container] = dest
            total = sum(applied.values())
            record_result(
                container, "event", True,
                f"{total} strings in {len(per_bin)} bin(s)",
            )
        except Exception as exc:
            record_result(container, "event", False, str(exc))

    report["rebuilt_files"] = len(replacements)
    if out_iso is not None and replacements:
        patch_iso_multi(iso_path(disc), replacements, out_iso)
        report["iso"] = str(out_iso)
        report["iso_sha256"] = hashlib.sha256(out_iso.read_bytes()).hexdigest()

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def patch_iso_multi(src: Path, replacements: dict[str, Path], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, out)
    with out.open("r+b") as fh:
        for target, repl in sorted(replacements.items()):
            rec = find_record(out, target)
            data = repl.read_bytes()
            fh.seek(0, 2)
            cur = fh.tell()
            new_lba = (cur + SECTOR - 1) // SECTOR
            pad = new_lba * SECTOR - cur
            fh.seek(0, 2)
            if pad:
                fh.write(b"\x00" * pad)
            fh.write(data)
            rem = (SECTOR - (len(data) % SECTOR)) % SECTOR
            if rem:
                fh.write(b"\x00" * rem)
            fh.seek(rec["rec_abs"] + 2)
            fh.write(struct.pack("<I", new_lba))
            fh.seek(rec["rec_abs"] + 6)
            fh.write(struct.pack(">I", new_lba))
            fh.seek(rec["rec_abs"] + 10)
            fh.write(struct.pack("<I", len(data)))
            fh.seek(rec["rec_abs"] + 14)
            fh.write(struct.pack(">I", len(data)))
        fh.seek(0, 2)
        total = fh.tell()
        sectors = total // SECTOR
        fh.seek(16 * SECTOR + 80)
        fh.write(struct.pack("<I", sectors))
        fh.seek(16 * SECTOR + 84)
        fh.write(struct.pack(">I", sectors))


# ---------------------------------------------------------------------------
# No-op verification
# ---------------------------------------------------------------------------

def verify_noop(disc: int) -> bool:
    """Rebuild every source file with no substitutions and compare bytes."""
    idx = load_index(disc)
    data = load_disc(disc)
    tables = sorted({r["iso_path"] for r in data.get("text_table_strings", [])})
    battles = sorted({r["iso_path"] for r in data.get("battle_strings", [])})
    events: dict[str, set[str]] = {}
    for r in data.get("event_strings", []):
        events.setdefault(r["container_path"], set()).add(r["entry_name"])

    ok = True
    for iso_file in tables:
        orig = read_iso_file(disc, iso_file, idx)
        try:
            same = rebuild_format_a(orig, []) == orig
        except Exception as exc:
            print(f"[FAIL] table {iso_file}: {exc}")
            ok = False
            continue
        if not same:
            print(f"[FAIL] table {iso_file} identical=False")
            ok = False
    print(f"[{'PASS' if ok else 'FAIL'}] disc{disc}: {len(tables)} text tables")

    bad_battles = 0
    for iso_file in battles:
        orig = read_iso_file(disc, iso_file, idx)
        try:
            same = rebuild_battle(orig, []) == orig
        except Exception as exc:
            print(f"[FAIL] battle {iso_file}: {exc}")
            same = False
        if not same:
            bad_battles += 1
    if bad_battles:
        ok = False
    print(f"[{'PASS' if not bad_battles else 'FAIL'}] disc{disc}: {len(battles)} battle files")

    bad_events = 0
    for container, bins in sorted(events.items()):
        orig = read_iso_file(disc, container, idx)
        try:
            rebuilt, _, _ = rebuild_event(orig, {b: {} for b in bins})
            same = rebuilt == orig
        except Exception as exc:
            print(f"[FAIL] event {container}: {exc}")
            same = False
        if not same:
            print(f"[FAIL] event {container} identical=False")
            bad_events += 1
    if bad_events:
        ok = False
    print(f"[{'PASS' if not bad_events else 'FAIL'}] disc{disc}: {len(events)} event containers")
    return ok


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--disc", default="all", choices=["1", "2", "all"])
    ap.add_argument("--verify-noop", action="store_true")
    ap.add_argument("--rewrap", action="store_true", help="re-insert explicit line breaks")
    ap.add_argument("--no-iso", action="store_true", help="only rebuild files, do not patch ISO")
    ap.add_argument("--out", default=None, help="output ISO path")
    ap.add_argument("--report", default=None, help="report JSON path")
    ap.add_argument("--working", default=None, help="override the working corpus JSON")
    args = ap.parse_args(argv)

    global WORKING_OVERRIDE
    if args.working:
        WORKING_OVERRIDE = Path(args.working)

    discs = DISCS if args.disc == "all" else [int(args.disc)]

    if args.verify_noop:
        ok = all(verify_noop(d) for d in discs)
        print("no-op verification", "PASSED" if ok else "FAILED")
        return 0 if ok else 1

    rc = 0
    for disc in discs:
        out_iso = Path(args.out) if args.out else WORK_DIR / f"SC_disc{disc}_es.iso"
        if args.no_iso:
            out_iso = None
        report_path = Path(args.report) if args.report else BUILD_DIR / f"disc{disc}" / "build_report.json"
        report = build_disc(disc, out_iso, report_path, args.rewrap)
        print(
            f"disc {disc}: rebuilt {report['rebuilt_files']} files, "
            f"skipped {len(report['skipped'])}, prose {report['stats']['prose']}/"
            f"{report['stats']['candidates']}"
        )
        for item in report["skipped"][:10]:
            print(f"  SKIP {item['path']}: {item.get('detail','')}")
        if report["skipped"]:
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
