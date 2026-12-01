# Tasks 002 — Falcom LZ codec

Legend: `[ ]` todo · `[x]` done · `[~]` in progress · `[!]` blocked.

## Setup

- [ ] T1 — Obtain the reference codec (EDDecompiler / falcom-dumps) and write down the token
      layout in `docs/tech/formats.md` §3 (as `[assumed]` until T2 passes). Note the licence.
- [ ] T2 — Extract the known pair into `work/lz/`: `psele.txt.lz` (661 B, entry 0 of
      `map5/dt0001.dat`) and the expected `psele.txt` (984 B). Record both hashes.

## Implementation

- [ ] T3 — `tools/lz.py::decompress(data, plain_size)`; AC1 must pass before moving on.
- [ ] T4 — `tools/lz.py::compress(data)` + CLI `--check` (known pair + two `.vag` entries).
- [ ] T5 — `tools/container_build.py`: substitute payloads, recompute the 32-byte entries and
      offsets, preserve untouched entries byte-for-byte.
- [ ] T6 — Rebuild `dt0001.dat`, reparse it, and diff every entry's plaintext against the original.

## Verification

- [ ] T7 — `python tools/lz.py --check` → `3/3 ok`.
- [ ] T8 — Build a patched ISO containing the rebuilt container; boot in PPSSPP; check the
      save/load menu. Evidence in `qa/002-save-menu.md`.

## Documentation

- [ ] T9 — `docs/tech/formats.md` §3 → `[verified]` with algorithm and commands.
- [ ] T10 — `docs/tech/toolchain.md` rows for `lz.py` and `container_build.py`; `MEMORY.md`
      next actions updated by `archivist`.

## Notes

- Do not attempt `map4/*.bin` until AC1–AC3 pass on this smaller pair.
- If the ported decoder produces plausible-looking but shifted text, suspect a 16-bit flag word
  rather than an offset bug.
