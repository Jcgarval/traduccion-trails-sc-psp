# Spec 005 — Spanish (castellano) translation planning

- **Status:** in progress
- **Owner:** translator
- **Depends on:** 004-corpus-extraction

## Problem

Player-facing text is extracted into `translation/corpus/disc{1,2}.json` with stable IDs, but no Spanish versions exist yet. Starting translation directly from raw JSON without a plan risks inconsistent terminology, broken markup, and unhandled length constraints (Spanish is 15–25% longer than English, and fixed-width boxes cannot be expanded).

## Goal

Produce a translation-ready corpus (`translation/corpus/`) with Spanish text and a mechanism to build a patched ISO that boots in PPSSPP with Spanish dialogue, using the existing extraction infrastructure and respecting control tags and length limits.

## Requirements

1. **MUST** read `translation/corpus/disc{1,2}.json` (produced by spec 004) as the source of English strings to translate; never re-extract from ISO.
2. **MUST** translate every extracted string into Spanish (castellano, España), copying control tags (`#16C`, `#F`, `\x07`, `\n`, etc.) verbatim without translating or reordering them.
3. **MUST** enforce length constraints: Spanish text must be shortened to fit fixed-width boxes; if a string exceeds the maximum allowed length after translation, flag it as a length constraint violation rather than silently truncating.
4. **MUST** produce `translation/corpus/disc{1,2}.json` with Spanish text alongside the original English `text` field, plus a `language` field set to `"es"` and a `status` field set to `"translated"`.
5. **MUST** integrate with `tools/script.py` reinsertion: the produced translation JSON must be valid input for the script.py reinsertor (i.e., same ID format, same structure).
6. **MUST** record every string whose Spanish length exceeds the allowed box width as a length‑constraint blocker in the corpus manifest, with the field `length_violation: true` and the original English length and proposed Spanish length recorded.
7. **SHOULD** use the glossary from `docs/project/glossary.md` for consistent terminology; any glossary entry must be used verbatim when present.
8. **SHOULD** produce a `translation/corpus/manifest.json` updated with translation status fields.

## Out of scope

- Full ISO patching and PPSSPP verification (that is the next milestone after this one has a translatable corpus).
- Decoding compression modes 3, 4, 21 (blockers from spec 004 remain as‑is).
- Changing font sizes, layout, or box dimensions.
- Translating UI strings that consist solely of control tags and no prose.
- Creating a final playable ISO image.

## Acceptance criteria

- [ ] **AC1** — `python tools/translate.py --disc all` runs successfully and produces `translation/corpus/disc1.json` and `translation/corpus/disc2.json` with `language: "es"` and `status` fields (`"translated"` or `"length_violation"`) on every string.
- [ ] **AC2** — Every string in the translated corpus has its control tags copied verbatim (verified by a diff against the English original showing only text content changed).
- [ ] **AC3** — No string has `length_violation: false` when the Spanish text exceeds the category box-width limit (UI 32 chars, dialogue 45 chars, battle 20 chars). The corpus must report exactly which strings violate.
- [ ] **AC4** — `translation/corpus/manifest.json` contains a `translation_status` field with counts of `translated`, `length_violation`, and `untranslated` strings across both discs.
- [ ] **AC5** — The translated JSON is valid input for `python tools/script.py --reinsert` (same ID format, reinsertion produces a bootable ISO in PPSSPP — verified by screenshot in `qa/`).
- [ ] **AC6** — Running `python tools/index_rom.py --check` still passes after the translation corpus is produced.

## Risks / unknowns

- Spanish expansion (15–25%) may exceed fixed-width box limits for many strings, causing a high rate of `length_violation` flags that require manual shortening.
- Control tags (`#16C`, `#F`, `\x07`, `\n`) must be preserved exactly; any regex or parser bug could strip or reorder them.
- Glossary coverage is incomplete; unknown terms may have inconsistent translations across the corpus.
- The reinsertion tool (`script.py`) may not handle length‑changing substitution; this spec assumes no-op/replacement-only mode first, with relocations deferred.

## References

- `docs/project/style-guide.md` — binding for any translation.
- `docs/project/glossary.md` — terminology decisions.
- `docs/tech/formats.md` §3 (Falcom container), §3c (battle text).
- `tools/extract_corpus.py` — source of the corpus JSON.
- `tools/script.py` — reinsertion interface.
- `specs/003-event-script/` — event-script format documentation.
- `specs/004-corpus-extraction/` — extraction infrastructure.