# Spec 004 - Plan

## Phase 1 - Text-table extraction (implementer)

1. Implement Format-A reader in `tools/extract_corpus.py` (or a helper in
   `common.py`): parse `u16` size, offsets, and NUL-delimited segments.
2. Add heuristic filter for prose-like segments.
3. Unit-test on `t_book01._dt`, `t_quest._dt`, `t_magic._dt`.

## Phase 2 - Event-script extraction (implementer)

1. Reuse `tools/script.py` parsing to walk `*.bin` entries.
2. Record mode for each entry via `lz.parse_entry_header`; skip non-mode-2 with
   blocker.
3. Flatten text blocks/strings with IDs, offsets, raw hex, decoded text.

## Phase 3 - Battle text (implementer)

1. Extract NUL-delimited segments from `dt3*._dt`.
2. Filter filenames/binary noise.

## Phase 4 - Manifest and determinism (implementer)

1. Write per-disc JSON with sorted keys and stable formatting.
2. Write manifest with hashes and counts.
3. Add `--check` mode comparing regenerated output to committed files.

## Phase 5 - Review (reviewer)

1. Audit ID uniqueness, determinism, blocker coverage.
2. Verify no ROM data committed.

## Phase 6 - Documentation (archivist)

1. Update MEMORY.md and toolchain.md.
