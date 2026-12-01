# AGENTS.md

Fan translation of **The Legend of Heroes: Trails in the Sky Second Chapter** (PSP, USA/PSN,
2 discs) from English to **Spanish (castellano)**, delivered as an ISO patch and verified on
PPSSPP. Read `MEMORY.md` and the active `specs/NNN-*/` before acting.

## Non-negotiables

- `Legend of Heroes .../*.iso` is read-only. Everything happens on copies in `work/` (git-ignored).
  Never commit ROM data, extracted assets or rebuilt ISOs.
- Every generated file comes from a committed script. No manual hex edits; if you must, write the
  procedure in `docs/` in the same change.
- Player-facing text: Spanish. Code, docs, specs, commit messages: English.
- "Done" requires round-trip proof: extract → rebuild → re-extract, then boot in PPSSPP.

## Environment gotchas

- Windows + PowerShell. **Heredocs (`<<EOF`) do not work**; write a `.py` file instead of trying a
  multi-line `python -c`.
- Run tools from the repo root as `python tools/foo.py`. Scripts do `from common import ...`
  (`tools/` is on `sys.path`), so `python -m tools.foo` fails.
- PPSSPP: `C:\Program Files\PPSSPP\PPSSPPWindows64.exe`.

## Commands

```powershell
python tools/index_rom.py --check    # both indexes current? (run before trusting the tree)
python tools/index_rom.py            # rebuild tools/index_disc<N>.json
python tools/extract.py 1 --prefix /PSP_GAME/USRDIR/data_sc/text/
python tools/container.py "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"
```

## Where the truth is

- `docs/tech/formats.md` — file formats tagged `[verified]` / `[assumed]` / `[open]`. Do not
  contradict it without evidence, and never upgrade a status without a command that shows it.
- `MEMORY.md` — verified facts, decisions, open questions, next three actions.
- `docs/project/style-guide.md` + `docs/project/glossary.md` — binding for any translation.
- `docs/research/prior-art.md` — read before building tooling or choosing terminology.

## Hard-won technical facts

- Data is unencrypted ISO9660. Every `.dat`, `.bcc`, `.mc*` and `map4/*.bin` is a Falcom container:
  `u32 count` repeated 4×, then 32-byte entries (`name[16]`, offset, stored size, plain size,
  8 pad). Use `common.parse_container_header`; it validates offsets and sizes.
- Compression is **not** stock LZSS. 640 parameter variants already failed
  (`tools/research/brute_lzss.py`); do not brute-force again — port a reference instead (spec 002).
- `data_sc/text/*._dt` is `u16 table_size`, `u16 offsets`, NUL-terminated ASCII. `t_item2._dt` is
  the >64 KiB exception that breaks this layout.
- Story dialogue is **not** in plaintext anywhere obvious; the candidate is compressed
  `map4/*.bin` event scripts (`event` + `E####.x`). Do not assume a scan found it.
- Spanish runs 15–25% longer than English and boxes are fixed-width. Shorten the text; never
  shrink the font or edit layout to fit.
- `#16C`, `#F`, `\x07`, `\n` are markup. Copy them verbatim, never translate or reorder them.

## Workflow (SDD)

`/sdd/specify <milestone>` → `/sdd/plan <NNN>` → `/sdd/tasks <NNN>` → `/sdd/implement <NNN>` →
`/sdd/review <NNN>`, plus `/sdd/status`. One spec = one reviewable milestone; `tasks.md` is the
progress record (`[x]` done, `[~]` in progress, `[!] reason` blocked).

Delegate to the right agent rather than doing everything inline: `rom-analyst` for formats,
`implementer` for tools/build, `translator` for text, `reviewer` for audits (read-only),
`qa-tester` for PPSSPP, `archivist` for `MEMORY.md` and `docs/`. `coordinator` is the default
primary agent and drives milestones.

## Verification bar

`python tools/index_rom.py --check` passes; a patched ISO boots to a dialogue box; accents and
`¿ ¡ ñ ü` render; no overflow or leaked `#`/`\xNN`; disc swap still works. Record date, build and
screenshot path in `qa/`.
