# Plan 003 — Event script layout

## Status
- **Status:** done

- **Spec:** `specs/003-event-script/spec.md`
- **Status:** in progress

## Approach

Reverse-engineer the format from decompressed `.bin` samples, starting with `e0110.bin` (known
dialogue, 127 `#...F` tags). Prefer observed byte patterns and cross-file comparison over
guessing. Use existing prior art (EDDecompiler / Falcom script docs) only as orientation; every
claim we rely on must be confirmed against our PSP SC USA bytes.

Rejected alternative: port EDDecompiler wholesale now. It's a large dependency with PC/PSP
variant differences; we only need safe text extraction/reinsertion for this project.

## Design

- `docs/tech/event-script.md` — living format note, `[verified]`/`[open]` per field.
- `tools/script.py` (later task) — `extract`/`reinsert`/`--check` CLI.
- `work/script/` — scratch decompressed samples and JSON extracts (gitignored).

Initial observations (to be verified):
- Header: 10-byte label + 10-byte script name + header fields/offset table.
- Dialogue appears inline, preceded by `0x5B XX YY` and containing `#...F` speaker tags.
- Strings use control bytes `\x02\x00`, `\x02\x03` etc. as separators/terminators.

## Steps

1. Sample multiple `.bin` scripts from disc 1/2; confirm common header and tag pattern.
2. Map header fields by comparing sizes, offsets, and known values across files.
3. Map text-block opcode(s): identify the bytes before `#...F`, string end, and any length/pointer.
4. Build a read-only extractor that emits JSON with offsets and raw bytes.
5. Build reinserter for no-op case (same-length) and verify byte-identical output.
6. Extend reinserter to handle length changes if offsets/pointers require it (may become spec 003b).
7. PPSSPP smoke test with rebuilt e0110.mc1.

## Verification

| Check | Command | Expected |
|-------|---------|----------|
| Header sample | `python work/probe_scripts*.py` | consistent header across sampled scripts |
| Extract | `python tools/script.py extract ...` | JSON with offsets, raw, text |
| No-op round-trip | `python tools/script.py --check` | byte-identical script after extract/reinsert |
| Rebuild | `python tools/container_build.py ...` + compare | identical entry payload |
| Boot | PPSSPP | no regression |

## Rollback

Analysis/docs only until tools land. Scratch in `work/`. No ROM writes.

## Open decisions

- Whether text replacement can be done as same-length/no-op-first only, or must support relocations
  immediately (depends on pointer table presence).
- How to represent control codes in translation JSON (raw bytes vs escaped tokens).