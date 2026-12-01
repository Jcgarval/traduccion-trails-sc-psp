# Spec 003 — Event script (`E####.x` / map `.bin`) layout

- **Status:** done
- **Owner:** rom-analyst
- **Depends on:** 002-falcom-lz

## Problem

Main story and NPC dialogue lives in BZip-compressed `*.bin` entries inside `data_sc/map4/*.mc1`
(and related map containers). We can decompress them, but we do not know the record layout:
where strings start/end, how they are referenced, what the surrounding opcodes mean, and which
bytes must be preserved when substituting Spanish text. Without that map, text replacement is
unsafe.

## Goal

Document the event-script format well enough to locate, extract, and re-insert dialogue strings
without corrupting script execution, proven by a round-trip on at least one script.

## Requirements

1. MUST describe the script header: magic/label, script name, function/offset table (or prove
   there is none), and any size/count fields. Mark each field `[verified]` or `[open]`.
2. MUST identify how dialogue/text blocks are encoded: opcode(s), speaker/portrait bytes, inline
   string boundaries, and control codes (`\x02\x00`, `\x02\x03`, `#200F` tags, etc.).
3. MUST produce a machine-readable extraction for at least one script (`e0110.bin`) that records
   file offset, raw bytes, decoded text, and enough context to reinsert safely.
4. MUST prove a no-op round-trip: extract → reinsert identical text → rebuilt container entry
   decompresses to byte-identical original script.
5. SHOULD sample at least 3 other scripts (different map types/sizes) to confirm the header and
   text-opcode pattern generalizes.
6. MAY map non-dialogue opcodes only as needed; full decompilation is out of scope.

## Out of scope

- Full Falcom bytecode decompiler/VM semantics.
- Translating text (spec 004+).
- Mode 3/4/21 compressed scripts (treat as blockers per file).
- Editing `.en2`, `.cl3`, `.eps`, or non-`.bin` script companions.

## Acceptance criteria

- [x] AC1 — `docs/tech/event-script.md` documents the header and text-block encoding with byte
      offsets from `e0110.bin` and marks each claim `[verified]`/`[open]`.
- [x] AC2 — `python tools/script.py extract <mc1> <bin> --out work/...json` extracts dialogue
      blocks from `e0110.bin` with offsets and raw bytes; reinsert of unchanged JSON yields
      byte-identical script. (`e0110.bin`: 168 entries, 0 errors, identical=True.)
- [x] AC3 — Same extract/reinsert round-trip passes on at least 3 additional mode-2 scripts.
      (c0500:22, c1104:157, c0303:135; all identical=True, 0 errors.)
- [x] AC4 — A rebuilt `e0110.mc1` with the round-tripped `e0110.bin` boots in PPSSPP to the
      affected scene or at least does not regress boot (evidence in `qa/003-event-script.md`).

## Risks / unknowns

- Strings may be inline in bytecode with relative/absolute offsets elsewhere; naive replacement
  can break jumps. Must identify every pointer to moved data.
- Some scripts may use mode 3 (seen: `c0101.mc1/c0101.bin`) — out of scope but must be detected.
- Text encoding is ASCII in the USA build, but control tags and Shift-JIS remnants must be
  preserved byte-for-byte.
- `#xxxF` speaker/face tags live inside the string payload; replacing text must not disturb them
  unless intentionally mapped.

## References

- `docs/tech/formats.md` §5
- `tools/lz.py`, `tools/container_build.py`
- `work/e0110.bin.dec` (decompressed sample)
- Prior art: EDDecompiler (Ouroboros/ZhenjianYang), FalcomToolsCollection, Trails-Research-Group/Doc
