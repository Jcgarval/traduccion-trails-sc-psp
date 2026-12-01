# Tasks 002 — Falcom LZ codec

Legend: `[ ]` todo · `[x]` done · `[~]` in progress · `[!]` blocked.

## Setup

- [x] T1 — Identified the format as Falcom BZip mode 2 (FALCOM2) via the `falcompress` crate
      (`docs.rs/falcompress`) and local probes (`tools/research/bzip_*.py`). Token layout and
      framing recorded in `docs/tech/formats.md` §3. Licence: falcompress is MIT/Apache-2.0;
      our implementation is a clean-room port of the documented semantics, not a code copy.
- [x] T2 — Known pair verified in place: `psele.txt` entry in
      `work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat` (661 stored → 984 plain)
      matches `work/extracted/disc1/PSP_GAME/USRDIR/data_sc/text/psele.txt`,
      sha256 `41db373e9fda09a10992d7e7e83fe93f71eadb8144a92b74f070000bee3fcc8e`.

## Implementation

- [x] T3 — `tools/lz.py::decompress_entry(payload)`; AC1 passes (sha256 match).
- [x] T4 — `tools/lz.py::compress_entry(plain)` + CLI `--check` (psele pair + two `.vag`
      entries + `e0110.bin` round-trip). `python tools/lz.py --check` → 5/5 PASS.
- [x] T5 — `tools/container_build.py`: substitute payloads, recompute 32-byte entries and
      offsets, preserve untouched entries byte-for-byte; re-parses output before writing.
- [x] T6 — Rebuilt `dt0001.dat` in `work/`, reparsed it, and verified every entry's plaintext
      is identical to the original (30 entries, names/order equal, all plain equal).

## Verification

- [x] T7 — `python tools/lz.py --check` → `5/5 ok` (psele exact + psele round-trip + 2× vag +
      e0110.bin round-trip).
- [x] T8 — Build a patched ISO containing the rebuilt container; boot in PPSSPP; check the
      save/load menu. Evidence in `qa/002-save-menu.md`. User-confirmed 2026-12-01: title,
      load/new game, new game start, first text, menu and movement OK.

## Documentation

- [x] T9 — `docs/tech/formats.md` §3 → `[verified]` with algorithm, framing and evidence.
- [x] T10 — `docs/tech/toolchain.md` rows for `lz.py` and `container_build.py`; `MEMORY.md`
      next actions updated.

## Notes

- Do not attempt `map4/*.bin` until AC1–AC3 pass on this smaller pair. (AC1–AC3 pass.)
- `start.dat` has 16 entries with mode 3/4/21 (other codecs) — out of scope, tracked in formats §3b.
- `container_build.py --replace` takes a *stored payload*; for compressed entries, compress the
  plain text with `tools/lz.py compress` first.
