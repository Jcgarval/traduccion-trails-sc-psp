# Toolchain

Python 3.14, standard library only (numpy already installed for research scripts).
All commands run from the repository root and never write to the source ISOs.

## Stable tools (`tools/`)

| Script | Purpose |
|--------|---------|
| `common.py` | Shared constants, ISO access, index loading, container parser. Import this; never re-hardcode paths. |
| `index_rom.py` | Rebuild `tools/index_disc{1,2}.json`. `--check` verifies they are current; `1`/`2` limits to one disc. |
| `extract.py` | Copy files out of an ISO into `work/extracted/disc<N>/`. Supports exact paths, `--prefix`, `--dry-run`. |
| `container.py` | Print a container's entry table; `--unpack DIR` dumps payloads (compressed entries get a `.lz` suffix). |
| `lz.py` | Falcom BZip mode-2 codec: `decompress IN OUT`, `compress IN OUT`, `--check` (known pair + `.vag` + `e0110.bin` round-trips). |
| `container_build.py` | Rebuild a container with `--replace NAME=PATH` (or `--replace-dir`/`--replace-json`); recomputes offsets/sizes, preserves untouched payloads byte-for-byte. |
| `script.py` | ED6 SC scena text extractor/reinserter: `extract MC1 BIN --out JSON`, `reinsert MC1 BIN JSON [--out-script OUT] [--allow-length-change]` (offset fixup), `--check` (no-op round-trip on fixtures). |
| `extract_corpus.py` | Extracts the translatable corpus from a disc: event scripts (`map4/*.mc1`), text tables (`data_sc/text/*._dt`), battle text (`data_sc/battle/dat/dt3*._dt`). Writes `translation/corpus/disc{N}.json` + `manifest.json`; `--check` verifies determinism. |
| `patch_iso.py` | Patch one file in an ISO9660 image by appending replacement bytes and updating the file's directory record (LBA + size, both endians): `patch_iso SOURCE.iso /PSP_GAME/.../file.mc1 replacement.bin OUTPUT.iso`. |
```powershell
python tools/index_rom.py --check
python tools/container.py "work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat"
python tools/extract.py 1 --prefix /PSP_GAME/USRDIR/data_sc/text/
```

## Research scripts (`tools/research/`)

Scratch probes kept for provenance. They are **not** part of the build and may be stale.

| Script | What it does |
|--------|--------------|
| `find_str.py` | Chunky scan of a whole ISO for a byte pattern, reports the containing files. |
| `ascii_runs.py` | Ranks files by readable ASCII runs (text triage). |
| `grep_extracted.py` | Greps `work/extracted`. |
| `hexdump.py`, `ctx.py`, `peek.py` | Hex views around offsets. |
| `container.py` (older copy is gone; use the stable one) | — |
| `all_containers.py`, `bcc_entries.py`, `mc1_entries.py` | Container/extension census. |
| `align.py`, `brute_lzss.py`, `try_lzss.py` | Failed/partial attempts at the Falcom LZ format; keep as evidence of what does **not** work. |

## Adding a tool

1. Put reusable logic in `common.py`, CLI in a thin `tools/<name>.py`.
2. Import with `from common import ...` (scripts run from `tools/` on `sys.path`).
3. Fail loudly with context; no bare `except`.
4. Stream large binaries; never `read()` an ISO.
5. Add a row to this table in the same commit.
