# Tasks 003 — Event script layout

Legend: `[ ]` todo · `[x]` done · `[~]` in progress · `[!]` blocked (append reason).

## Setup

- [x] T1 — Decompress sample scripts from disc 1/2; confirm common header and `#...F` text-tag
      pattern. (e0110, c0500, c1104, c0303 sampled; c0101.bin mode 3 noted.)
- [x] T2 — Map header/layout in `docs/tech/event-script.md` with byte offsets and cross-file
      evidence. e0110 layout fully mapped; chip/chipPat entry sizes still open.

## Implementation

- [x] T3 — Identify text-block opcode/format: preamble, speaker bytes, string boundaries,
      control codes, terminators. ChrTalk/NpcTalk/AnonymousTalk/Menu/SetChrName confirmed;
      ScpString control codes mapped (0x02/03/07/1F observed); round-trip extractor confirms
      string boundaries on 4 fixtures.
- [x] T4 — `tools/script.py extract`: emit JSON (offset, raw bytes, text, context).
- [x] T5 — `tools/script.py reinsert`: no-op round-trip produces byte-identical script.
- [x] T6 — Length-changing reinsertion with offset fixup (header/ScnInfo/StringTable/HeaderEnd/
      FuncTable + Jump/Jc/Switch, including lambdas and EXPR_EXEC_OP). Validated: fuzz re-extract
      0 errors on e0000/e0001/e0110/e0110 (±delta); PPSSPP boot with length-changed scripts
      (patch009) no crash/regression. Remaining open items tracked in docs/tech/event-script.md.

## Verification

- [x] T7 — `python tools/script.py --check` passes on e0110 + >=3 other mode-2 scripts.
      (e0110, c0500, c1104, c0303: 0 errors, identical=True.)
- [x] T8 — Rebuilt `e0110.mc1` boots/regresses-not in PPSSPP; evidence in `qa/003-event-script.md`.
      User-confirmed 2026-12-01: booted, advanced to Rolent, temp character joined, no regressions.

## Documentation

- [x] T9 — Update `docs/tech/event-script.md`, `docs/tech/formats.md` cross-ref, `MEMORY.md`.

## Notes

- c0101.bin (disc2) uses compression mode 3 — out of scope for codec; detect and report.
- e0110 header starts `event\0...E0110.x`; c0500/c1104 start with location names (`Rolent`,
  `Bose`) — same 10+? header layout, different label field.