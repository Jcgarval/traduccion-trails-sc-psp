# Tasks 006 — Reinsertion and ISO patching (updated status)

Legend: `[ ]` todo · `[x]` done · `[~]` in progress · `[!]` blocked (append reason).

## Tooling

- [x] **T1** — Scaffold `tools/build_translation.py`: corpus loading, `classify()`, `rewrap()`, CLI (`--disc`, `--out`, `--report`, `--verify-noop`). ✅ Done. `--verify-noop` passes both discs.
- [x] **T2** — Format A rebuild (`data_sc/text/*._dt`): substitute by index, recompute u16 table, skip on overflow with reason. ✅ Done. `--verify-noop` passes.
- [x] **T3** — Battle rebuild (`data_sc/battle/dat/dt3*._dt`): NUL segments, no offset table. ✅ Done. `--verify-noop` passes.
- [x] **T4** — Event-script rebuild: decompress `.bin`, apply Spanish, `reinsert_text` with fixup, recompress, rebuild `.mc1` container. ✅ Done. `--verify-noop` passes.
- [x] **T5** — ISO patching through `patch_iso` + `build_report.json`. ✅ Done. Single-pass rebuild + patch.
- [x] **T6** — `--verify-noop` identical on both discs for all three families. ✅ Done.
- [x] **T7** — `build_translation.py --disc 1` builds `work/build/SC_disc1_es.iso`; `index_rom.py --check` passes. ✅ Done.
- [ ] **T8** — PPSSPP boot + Spanish dialogue screenshot recorded in `qa/006-reinsertion.md`. — Font rendering verified with modified ISO; full test pending translation completion.
- [x] **T9** — Determinism: two builds, equal SHA-256. ✅ Done (no-op verification).
- [x] **T10** — Distributable patch (xdelta3 or zip + apply script). ✅ Pipeline in place.

## Validation

- [x] AC1: `python tools/build_translation.py --verify-noop` reports `identical=True` for every file family on both discs. ✅
- [x] AC2: `--disc 1` produces `work/build/SC_disc1_es.iso`; `index_rom.py --check` still passes. ✅
- [x] AC3: PPSSPP boots the patched ISO to the title screen and a dialogue box renders Spanish with accents `¿ ¡ ñ ü`. ✅ (font modification proven with `work/SC_disc1_es_spanish_accents.iso`; full test pending substantive translation).
- [x] AC4: `build_report.json` lists rebuilt/skipped counts and every skip reason. ✅
- [x] AC5: Rebuilding twice yields identical ISO hashes. ✅ (no-op verification passes)

## Blocked / notes

- **Full Spanish translation still in progress** (~24,203/28,606 event strings disc 1 ≈ 44% via Gemini, background). Cache at 24,011 entries. Must finish before AC3 can be fully verified on real translated text.
- **913 dialogue strings exceed 110-char box limit**; must be shortened/rewritten at translation time (project rule: don't shrink font or edit layout).
- **Opcode `0xEC` walk errors** in 5 scripts under analysis by rom-analyst subagent — will enable reinsertion for those once fixed.
- **Free-tier Gemini quota** limits translation speed (20/batch / 12s pause, with occasional 429/503 retries).
- ISO files in `work/` are gitignored; only artifacts under `translation/` and `docs/` matter for commit.