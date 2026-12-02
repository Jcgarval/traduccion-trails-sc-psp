# Spec 006 — Reinsertion and ISO patching

- **Status:** in progress
- **Owner:** coordinator
- **Depends on:** 003 (event-script layout), 004 (corpus extraction), 005 (translation pipeline)

## Problem

The corpus is extracted and partially translated, but nothing writes Spanish back into the
game files. `tools/script.py reinsert` works per script, yet there is no pipeline that maps
corpus IDs to files, rebuilds containers/text tables/battle lists, and produces a patched ISO.

## Goal

`python tools/build_translation.py --disc N` turns `translation/working/discN.json` into a
bootable patched ISO whose dialogue and UI read in Spanish, with a machine-readable report of
every file rebuilt, skipped or failed.

## Requirements

1. MUST rebuild all three source families from the corpus:
   - event scripts: `.bin` inside `data_sc/map4/*.mc1` via `script.reinsert_text`
     (`--allow-length-change` semantics with offset fixup);
   - text tables: `data_sc/text/*._dt` Format A (u16 table size, u16 offsets, NUL segments);
   - battle text: `data_sc/battle/dat/dt3*._dt` (NUL-separated segments, no offset table).
2. MUST only substitute strings classified as **prose**. A string is prose when, after
   removing control tags, it has at least one ASCII letter, a printable ratio of at least
   0.9, and does not look like a path (`\`, `/`, `.eff`, `.x`) or pure hex noise.
   Non-prose strings MUST be left byte-identical.
3. MUST preserve every control token (`#NNNF`, `#NNC`, `<0xHH:HHHH>`, `\xNN`, `\n`) and
   rewrap dialogue: inside each message (split by `<0x02>`/`<0x03>`) drop existing `<0x01>`
   breaks and re-insert them so no visual line exceeds the category width
   (dialogue 38, UI 34, battle 24 printable chars), never splitting a control token.
4. MUST fail loudly and skip a file when rebuilding would overflow a u16 offset table
   (text tables > 65535 bytes) or a 16-bit script offset; skipped files are recorded with
   the reason, never silently truncated.
5. MUST be deterministic: two runs produce byte-identical files and ISO.
6. MUST verify itself: a no-op rebuild (Spanish == English) reproduces each source file
   byte-for-byte; the patched ISO boots in PPSSPP and shows Spanish text.
7. SHOULD emit a distributable patch (xdelta3 if available, otherwise a zip of replacement
   files plus `apply.ps1`) next to the patched ISO.

## Acceptance criteria

- AC1: `python tools/build_translation.py --verify-noop` reports `identical=True` for every
  rebuilt file family on both discs.
- AC2: `--disc 1` produces `work/build/SC_disc1_es.iso`; `index_rom.py --check` still passes.
- AC3: PPSSPP boots the patched ISO to the title screen and a dialogue box renders Spanish
  with accents `¿ ¡ ñ ü` and no leaked `#`/`\xNN`.
- AC4: `build_report.json` lists rebuilt/skipped counts and every skip reason.
- AC5: Rebuilding twice yields identical ISO hashes.
