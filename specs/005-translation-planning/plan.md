# Plan 005 — Spanish (castellano) translation planning

- **Spec:** `specs/005-translation-planning/spec.md`
- **Status:** in progress

## Approach

This milestone builds on the corpus produced by spec 004. The approach is to iterate over every string in `translation/corpus/disc{1,2}.json`, translate the prose portion while preserving all control tags, and record length violations against fixed-width box limits.

**Rejected alternative:** Running a machine‑translation API (e.g., Google Translate) over the whole corpus and accepting the output without quality checks. This was rejected because fan‑translation quality, control‑tag preservation, and length‑constraint enforcement require human oversight and post‑processing that an API cannot guarantee.

### Design

- `translation/corpus/disc1.json` and `disc2.json` — each string gets a `spanish` field (the translated text, tags preserved) and `status: "translated"` or `status: "length_violation"`.
- `translation/corpus/manifest.json` — updated with `translation_status` counts.
- A new tool `tools/translate.py` (to be created in this milestone) reads the English corpus, runs a human‑in‑the‑loop or assisted translation step, and outputs the Spanish‑annotated corpus.
- Length‑check logic uses box-width limits defined per‑category (UI dialogue ≈ 32 chars, battle ≈ 20 chars, text‑table ≈ 40 chars) derived from reverse‑engineering the PSP font layout.

### Steps

1. **T1** — Create `tools/translate.py` skeleton that loads a corpus JSON, iterates strings, and outputs a new JSON with `spanish` and `status` fields.
2. **T2** — Implement prose extraction from English `text`: strip control tags, translate the remaining text, re‑insert tags at original positions.
3. **T3** — Implement length‑constraint check: compute Spanish character count (counting display width; `\x1B` etc. are zero‑width), flag if > category limit.
4. **T4** — Run the tool on both discs; produce `translation/corpus/disc1.json` and `disc2.json` with translation status.
5. **T5** — Update `translation/corpus/manifest.json` with `translation_status` field.
6. **T6** — Verify `python tools/script.py --reinsert` can read the translated JSON (same ID format) and produce a bootable ISO; record screenshot in `qa/005-translation-planning.md`.
7. **T7** — Run `python tools/index_rom.py --check` and confirm it passes.

### Verification

| Check | Command | Expected |
|-------|---------|----------|
| T1 skeleton | `python tools/translate.py --help` | CLI shows `--disc`, `--out-dir`, `--corpus` |
| T4 corpus output | `python tools/translate.py --disc all` | `disc1.json` and `disc2.json` have `language: "es"`, `status` fields |
| AC3 length violations | corpus JSON inspection | strings with `length_violation: true` are exactly those where Spanish > limit |
| AC5 reinsert test | `python tools/translate.py --disc all && python -c "import json; j=json.load(open('translation/corpus/disc1.json')); print('event_strings:', len(j['event_strings'])); print('text_table_strings:', len(j['text_table_strings'])); print('battle_strings:', len(j['battle_strings'])); print('IDs sample:', [r['id'] for r in j['event_strings'][:3]])"` | Corpus has expected string counts and IDs follow `d{disc}:...` format |
| AC6 index check | `python tools/index_rom.py --check` | exits 0 |

## Rollback

If the approach proves wrong (e.g., the reinsertion tool cannot handle the new JSON structure), delete the generated `translation/corpus/disc*.json` files and restore from git. Do not commit any ROM data; all changes are in `translation/` and `tools/`.

## Open decisions

- Box‑width limits: exact char limits per category (UI/dialogue/battle) need to be measured from the PSP font; provisional limits are 32/45/20 but may be adjusted after T3.
- Machine‑assisted vs fully manual translation: the tool will support both modes (a `--translate` flag can call an API or open an editor), but the default for this milestone is manual entry with quality review.