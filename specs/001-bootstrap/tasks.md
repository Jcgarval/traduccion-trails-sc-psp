# Tasks 001 — Bootstrap

Legend: `[ ]` todo · `[x]` done · `[~]` in progress · `[!]` blocked.

## Reconnaissance

- [x] T1 — Index both ISOs (`tools/iso_index.py`, later folded into `tools/index_rom.py`).
- [x] T2 — Walk the tree; identify `data_sc/{text,battle,chr,map4,map5,system}` roles.
- [x] T3 — Extract samples: all `text/`, `map5/dt000*.dat`, `chr/`, `map4/c0500.*`,
      `battle2/30002d06.bcc`, `system/chrpt1.txt`.
- [x] T4 — Census container payload extensions on disc 1 (1,466 `.bcc` + all map containers).
- [x] T5 — Decode the `._dt` text tables; document Format A.
- [x] T6 — Find the `t_item2._dt` counter-example (offset table > 0xFFFF).

## Text location

- [x] T7 — Confirm `text/*._dt` is UI/menu/book/quest text, not story dialogue.
- [x] T8 — Confirm `battle/dat/dt3*._dt` holds battle barks (Format A, plaintext).
- [x] T9 — Scan ISO for `Bracer`: no hit outside the text tables (12k-file scan, no hit in
      payloads; the run produced no output file matches).
- [x] T10 — Inspect `map4/e0110.mc1`: `e0110.bin` decodes to `event` + `E0110.x`, compressed
      8,809 → 17,409 bytes. Prime suspect for story script.
- [x] T11 — Brute-force LZSS sweep (640 variants) against `psele.txt` — all failed; format is
      not stock LZSS. Recorded in `tools/research/brute_lzss.py`.
- [!] T12 — Locate plaintext story text — *blocked by T11; moves to spec 002.*

## Scaffolding

- [x] T13 — `AGENTS.md` (policy, repo map, standards, verification).
- [x] T14 — `MEMORY.md` (verified facts, decisions, open questions, next actions).
- [x] T15 — `docs/project/{charter,style-guide,glossary}.md`.
- [x] T16 — `docs/tech/{formats,toolchain}.md`.
- [x] T17 — `docs/research/prior-art.md`.
- [x] T18 — `tools/common.py`, `tools/index_rom.py`, refactor `extract.py`/`container.py`;
      move probes to `tools/research/`.
- [x] T19 — SDD templates and specs 001/002.
- [x] T20 — Agents, `/sdd/*` commands, `.gitignore`, git init.

## Notes

- The 12,329/12,692 file counts in early notes were later corrected to the index sizes above;
  always trust `index_rom.py --check`, not prose.
- `t_item2._dt` and the LZ format are the two open technical debts. Neither blocks writing the
  translation infrastructure, only the story corpus.
