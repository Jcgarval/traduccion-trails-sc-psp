# Tasks 005 — Spanish (castellano) translation planning

Legend: `[ ]` todo · `[x]` done · `[~]` in progress · `[!]` blocked (append reason).

## Setup

- [ ] **T1** — Create `tools/translate.py` skeleton with CLI (`--disc`, `--corpus`, `--out-dir`, `--check`).
  - Loads `translation/corpus/disc{disc}.json`; iterates every string record.
  - Outputs new JSON with `spanish`, `status`, and `language: "es"` fields added.
  - Does not modify `text`; only adds fields.
- [ ] **T2** — Implement prose extraction from English `text`: strip control tags
  (`#16C`, `#F`, `\x07`, `\n`, etc.), translate the remaining plain text,
  re‑insert tags at original positions. Use a simple state-machine parser that
  identifies `#\d+F` and `\x07` / `\n` patterns as tags and leaves the interleaved
  prose for manual translation.
- [ ] **T3** — Implement length‑constraint check: compute Spanish display length
  (count printable characters only; control tags are zero‑width), flag if > category
  limit. Category limits (provisional): UI text 32 chars, dialogue 45 chars, battle
  20 chars. Record `length_violation: true` and store `english_length`, `spanish_length`,
  and `category` on each record.
- [ ] **T4** — Run `python tools/translate.py --disc all` on both discs; produce
  `translation/corpus/disc1.json` and `translation/corpus/disc2.json` with
  `language: "es"` and `status: "translated"` or `status: "length_violation"`.
- [ ] **T5** — Update `translation/corpus/manifest.json` with a
  `translation_status` field containing counts of `translated`,
  `length_violation`, and `untranslated` strings across both discs.
- [ ] **T6** — Verify that the translated JSON is valid input for
  `python tools/script.py --reinsert` (same ID format, reinsertion produces a
  bootable ISO in PPSSPP). Record date, build, and screenshot path in `qa/005-translation-planning.md`.
- [ ] **T7** — Run `python tools/index_rom.py --check` and confirm it passes (AC6).

## Implementation

- [ ] T1 — skeleton CLI and JSON round‑trip.
- [ ] T2 — tag‑stripping parser and prose extraction.
- [ ] T3 — length‑check with category limits.
- [ ] T4 — corpus generation on both discs.
- [ ] T5 — manifest update.
- [ ] T6 — reinsertion test + PPSSPP screenshot.
- [ ] T7 — index check.

## Verification

- [ ] T1 — `python tools/translate.py --help` displays CLI options; running without `--disc` defaults to all.
- [ ] T2 — After running the tool on a test string like `"Hello #16F\nWorld"`, the output JSON has `spanish: "Hola #16F\nMundo"` with tags preserved.
- [ ] T3 — A string English 30 chars long translated to Spanish 40 chars shows `length_violation: true` if its category limit is 35; a string translated to 25 chars shows `length_violation: false`.
- [ ] T6 — `python tools/script.py --reinsert --corpus translation/corpus/disc1.json` produces an ISO that boots in PPSSPP to a scene with Spanish dialogue; screenshot recorded.
- [ ] T7 — `python tools/index_rom.py --check` exits 0.

## Documentation

- [ ] Update `specs/005-translation-planning/spec.md` with any decisions made during task execution.
- [ ] Add notes to `docs/project/glossary.md` if new terminology is confirmed.
- [ ] Record length‑limit measurements in `docs/tech/formats.md` if they affect other specs.

## Notes

- The tool in T1–T3 is designed for human‑in‑the‑loop use: it outputs the Spanish text and flags violations, a reviewer then fills in the `spanish` field or shortens the text manually.
- Control‑tag preservation is the highest‑priority parser requirement; any bug that drops or reorders `#16C`, `#F`, `\x07`, `\n` will block the milestone.
- Spanish expansion of 15–25% means roughly 1 in 4 English strings may hit a length violation; the tool must flag all of them without crashing.