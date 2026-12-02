# Plan 006 — Reinsertion and ISO patching

- **Spec:** `specs/006-reinsertion-and-patching/spec.md`
- **Status:** in progress

## Approach

One new tool, `tools/build_translation.py`, does the whole job in a single pass per disc so
the corpus stays the only source of truth:

1. Load `translation/working/discN.json` and index every record by `id`.
2. Group records by source file (`container_path` for event scripts, `iso_path` otherwise).
3. For each file, rebuild bytes:
   - event script: decompress the `.bin`, `extract_text`, copy Spanish into matching
     `strings[i]["text"]` by offset, `reinsert_text(..., allow_length_change=True)`,
     recompress, rebuild the `.mc1` container;
   - Format A: rebuild the offset table and NUL segments from the translated records;
   - battle: join translated NUL segments.
4. Write rebuilt files under `work/build/discN/<iso_path>` and patch them into a copy of the
   ISO with `patch_iso`.
5. Emit `build_report.json` with per-file status and skip reasons.

Rejected alternative: patching the ISO in place per string. ISO9660 file records are fixed
size, so any growth forces a full file rewrite plus directory update — exactly what
`patch_iso` already does, but doing it per string would rewrite the image hundreds of times.

## Design

```
tools/build_translation.py
  load_corpus(disc) -> {id: record}
  classify(record) -> "prose" | "noise" | "path"
  rewrap(text, width) -> text            # control-token aware
  rebuild_event_script(mc1_path, bin_name, records) -> bytes
  rebuild_format_a(original_bytes, records) -> bytes
  rebuild_battle(original_bytes, records) -> bytes
  build_disc(disc, iso, out_iso) -> report
  --verify-noop / --disc / --out / --report
```

Text-table rebuild detail: original layout is `u16 table_bytes`, `u16 offsets[count]`, then
records. We rebuild records from the original segment list, substituting translated segments
by index, then recompute the table. Total size must stay ≤ 65535 or the file is skipped.

## Steps

1. Scaffold `tools/build_translation.py` with corpus loading, classification and rewrap.
2. Implement Format A and battle rebuilds; validate with `--verify-noop`.
3. Implement event-script rebuild (container + LZ + reinsert) and validate no-op on fixtures.
4. Implement ISO patching and `build_report.json`.
5. Run `--disc 1`, boot in PPSSPP, record QA evidence; repeat for disc 2.
6. Emit distributable patch.

## Verification

| Check | Command | Expected |
|-------|---------|----------|
| No-op round trip | `python tools/build_translation.py --verify-noop` | `identical=True` for every file |
| Disc build | `python tools/build_translation.py --disc 1` | ISO written, report has 0 fatal |
| Index intact | `python tools/index_rom.py --check` | both discs ok |
| Determinism | build twice, compare SHA-256 | equal hashes |
| Boot | PPSSPP on `work/build/SC_disc1_es.iso` | title + Spanish dialogue |

## Rollback

Delete `work/build/` and `tools/build_translation.py`; nothing outside `work/` is touched
until a build is explicitly requested. The source ISOs are never modified.

## Open decisions

- Whether to widen boxes or rely on engine wrapping when a message cannot be wrapped to
  width. Default: keep the engine's wrapping, only re-insert `<0x01>` between words.
- Patch format: xdelta3 if present, else zip + script.
