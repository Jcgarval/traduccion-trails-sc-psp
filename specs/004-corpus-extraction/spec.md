# Spec 004 - Corpus extraction

- **Status:** done
- **Owner:** implementer
- **Depends on:** 003-event-script

## Problem

Translation cannot start until all player-facing text is extracted into a
reviewable, diffable format with stable identifiers. Text is scattered across
Falcom containers: event scripts (`map4/*.mc1` -> `*.bin`), UI/item/quest text
tables (`data_sc/text/*._dt`), and battle text (`data_sc/battle/dat/dt3*._dt`).
Some of those containers use compression modes we do not yet decode (3, 4, 21).

## Goal

Produce `translation/corpus/disc{1,2}.json` plus `translation/corpus/manifest.json`
by running one committed script, `tools/extract_corpus.py`, with stable IDs,
offsets, raw bytes, decoded text, and reinsertion metadata.

## Requirements

1. MUST extract dialogue strings from mode-2 event scripts (`*.bin` entries in
   `data_sc/map4/*.mc1`) using the `tools/script.py` walker, recording block id,
   opcode, speaker tag, file offset, raw bytes, decoded text, and markup verbatim.
2. MUST extract strings from `data_sc/text/*._dt` text tables. Format A is assumed:
   a `u16` byte size, then `u16` offsets, then NUL-terminated segments; records
   are delimited by consecutive offsets. Extract every NUL-terminated segment
   that contains a letter.
3. MUST extract strings from `data_sc/battle/dat/dt3*._dt` using the same
   NUL-terminated segment rule, skipping obvious non-text runs (filenames, pure
   binary).
4. MUST assign a stable ID to every extracted string:
   `d{disc}:{container_path}:{entry_name}:b{block_id}:s{string_index}` for event
   scripts and `d{disc}:{iso_path}:{string_index}` for loose tables.
5. MUST record mode-3/4/21 (or otherwise undecodable) entries as blockers in the
   corpus and manifest instead of crashing.
6. MUST be deterministic: sorted output, no timestamps, stable JSON formatting.
7. MUST write a manifest with source paths, sizes, SHA-256 hashes, statuses, and
   string counts.
8. MUST NOT translate any text; extraction only.

## Out of scope

- Translating text (spec 005+).
- Decoding compression modes 3, 4, 21.
- Editing `.en2`, `.cl3`, `.eps`, or non-`.bin` companions.
- Image/font extraction.

## Acceptance criteria

- [x] AC1 - `python tools/extract_corpus.py` exits 0 and creates
      `translation/corpus/disc1.json`, `disc2.json`, and `manifest.json`.
- [x] AC2 - `disc1.json` reports `event_strings > 0` and `text_table_strings > 0`.
- [x] AC3 - Every string ID is unique within and across both discs.
- [x] AC4 - Running the tool twice yields byte-identical output files.
- [x] AC5 - Blockers (mode 3/4/21 entries) are recorded with reasons.
- [x] AC6 - `python tools/index_rom.py --check` still passes.

## Risks / unknowns

- Text-table "Format A" is a simplification; records may contain multiple
  strings and binary fields. Extraction uses a heuristic (NUL-delimited segments
  containing a letter) that may need refinement.
- Event-script walker is pragmatic and may fail on unseen scripts; failures are
  recorded as blockers rather than aborting the run.
- Shared files exist on both discs; corpus is per-disc, so duplicates are expected.

## References

- `docs/tech/event-script.md`
- `docs/tech/formats.md`
- `tools/script.py`, `tools/lz.py`, `tools/common.py`
- `specs/003-event-script/`
