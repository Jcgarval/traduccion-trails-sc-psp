# MEMORY.md — Project memory

> Living document. The **archivist** agent owns it; anyone may propose changes via a spec.
> Keep it factual: state what is *verified* (with evidence) separately from what is *believed*.
> Last updated: 2026-12-01

## 0. One-paragraph status

Project bootstrapped. The two source ISOs were indexed and inspected. Game data is **unencrypted**:
Falcom containers parse cleanly, and the UI/menu/item/book text tables are readable and understood
at a first-approximation level. The **main story dialogue has not been located in plaintext**; evidence
points to per-map compressed script bundles (`data_sc/map4/*.bin` containing `event` + `E####.x`
entries), compressed with a Falcom LZ variant that is **not yet implemented**. The immediate goal is a
decompressor + round-trip proof on one scene, then a full corpus extraction.

## 1. Verified facts (with evidence)

### ROM layout
- Both ISOs are ISO9660 with `PSP GAME` system id; standard `PSP_GAME/{SYSDIR,USRDIR}` layout.
- Files are **not encrypted**. Container headers and text tables read directly from the ISO.
- `tools/index_disc1.json`: 12,329 entries; `index_disc2.json`: 12,692 (files + directories).
  Always re-check with `python tools/index_rom.py --check` rather than trusting prose.
- `data_sc` media (text tables, battle text, character models, `text/`) is **duplicated on both discs**;
  disc 2 adds later maps and movies. Shared files must be patched identically on both discs.

### Falcom container format (verified on `.dat`, `.bcc`, `.mcc`, `.mce`, `.mcp`, `.mcl`, `.mc1`, `.mc2`,
### `.mc3`, `.mcz`, and `map4/*.bin`)
```
u32 count            (repeated 4 times)
entry[count]:        name[16] NUL-padded ASCII
                     u32 offset
                     u32 size1        (compressed size)
                     u32 size2        (uncompressed size; 0 => stored raw)
                     u8  pad[8]
payload...
```
- Entries with `size2 == 0` are raw (images: `.itp`).
- Entries with `size2 > 0` are compressed (see §3 open question).
- Evidence: parsed 1,466 `.bcc` + all map containers; `e0110.bin` header decodes to
  `"event" + "E0110.x"` and sizes (8809 → 17409).
- Known compression pair for testing: entry `psele.txt` in `map5/dt0001.dat` (661 stored) must
  decompress to the 984-byte `data_sc/text/psele.txt`. See `specs/002-falcom-lz/`.

### Text tables (`data_sc/text/*._dt`) — menus, items, quests, books, tutorials
- Format A (verified on `t_book01._dt`, `t_quest._dt`, `t_magic._dt`, `t_name._dt`):
  `u16[0]` = byte size of the offset table; `count = u16[0] / 2`; then `count` absolute `u16` offsets;
  each entry is a NUL-terminated string.
- Encoding is ASCII for the USA build. Inline control bytes appear (`0x01`, `0x05`, `0x07`, `0x0A`,
  `0x0D`, `0x8A`, ...) plus literal tags such as `#16C`, `#F`, `#12x#162y`.
- **Counter-example:** `t_item2._dt` (67,220 bytes) does *not* follow Format A (offset table exceeds
  0xFFFF); a u32 variant is suspected. Not yet solved.
- String content is real English prose: books, quest descriptions, item descriptions, magic, names.

### Where text lives (map)
- `data_sc/text/` (53 files): menus, items, magic, quests, books, tutorials. **Not** main story.
- `data_sc/battle/dat/dt3*. _dt` (701 files): battle barks, craft/enemy lines.
- `data_sc/map4/e####.mc1` / `t####.mc1`: per-map bundles. `e0110.bin` = `event` + `E0110.x` script.
  These are the main-story / NPC dialogue candidates.
- `data_sc/map5/dt0000.dat`: save slot illustrations (`.itp`). `dt0001.dat`: voice lines + `psele.txt`
  + `psele` menu image. `dt0002.dat`: save template assets (icons, fonts).
- `data_sc/joutyu.dat`: resident audio/fonts. `data_sc/start.dat`: boot assets + text tables + font.
- `data_sc/map4/*.mc1|mc2|mc3|mcc|mcl|mcp|mce|mcz`: geometry, collision, textures, plates, effects,
  cutscene voice. Not text.

### Toolchain / environment
- Python 3.14.6, Node 24.17.0, git 2.53. `numpy` installed.
- PPSSPP: `C:\Program Files\PPSSPP\PPSSPPWindows64.exe`.
- Git initialized at bootstrap; `work/`, `build/` and `*.iso` are ignored.

## 2. Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| D1 | Work in `work/`, patch source ISOs from a script, never edit them in place | Reversibility |
| D2 | Track translation as committed JSON/CSV keyed by `(disc, container, entry, string_index)` | Diffable, reviewable, tool-friendly |
| D3 | Spanish variant = **castellano (España)** | Consistent with Malakito's FC translation; user decision pending final confirmation |
| D4 | Use SDD (spec → plan → tasks → implement → review) for every milestone | Keeps a 2-disc ROM hack auditable |
| D5 | Reuse upstream research/tools where licenses allow (EDDecompiler, Liberl News tooling) instead of re-inventing | Big time saver; must be credited |

## 3. Open questions / unknowns

1. **Falcom LZ format**: compressed entries are not decoded yet. Not classic 8-flag LZSS.
   Have a known pair (`psele.txt`: 661 compressed bytes → 984 bytes plaintext) for verification.
2. Is the story text inside `map4/*.bin` bundles (as `E####.x` bytecode), and what is that bytecode?
3. Does a full-disk plaintext scan confirm no uncompressed story text elsewhere? (First attempt was
   aborted; not conclusive.)
4. `t_item2._dt` variant (>64 KiB string table).
5. Are `.itp` images re-encodable, or do we need PPSSPP texture replacement (as the 3rd-patch author
   concluded)?
6. Disc 1/disc 2 shared-file strategy for the patch (patch both, or delta-encode).
7. Legal/credits: attribution line for upstream tools and prior translations.

## 4. Prior art (do not duplicate blindly)

- **Liberl News / SoraNoKisekiFR (FR)**: SC PSP script fully translated and in testing (2026). Tooling
  credited to *Twn*, *A.isoce*, *SoftBrilliant*. Site: `leliberlnews.fr`.
- **Los Abuelos (ES-LatAm)**: announced an SC translation based on the XSEED English script (Reddit,
  Mar 2025). Check current status before committing effort; coordinate or differentiate (castellano).
- **EDDecompiler** (Ouroboros; fork ZhenjianYang): decompiles/recompiles Falcom scripts for PC Sky and
  PSP Zero/Ao. Reference for bytecode structure and custom encodings (`jis2ucs.bin`/`ucs2jis.bin`).
- **Trails in the Sky the 3rd EN patch (Oct 2026)**: confirms `.itp` images are hard to re-encode and
  that PPSSPP texture replacement is the pragmatic route for image-based UI.
- `ghpages.uyjulian.pw/falcom-dumps` — community modding tool index.

## 5. Next actions (max 3, keep current)

1. Solve the Falcom LZ decompressor against the `psele.txt` known pair; prove it on ≥3 entries.
2. Decompress `map4/e0110.bin`, inspect `E0110.x`, and document the script container/bytecode.
3. Build `tools/extract_corpus.py` producing `translation/corpus/disc{N}.json` + a manifest with counts.

## 6. Glossary (living; full list in `docs/project/glossary.md`)

| EN | ES | Notes |
|----|----|-------|
| Bracer / Bracer Guild | Bracer / Gremio de Bracers | Keep "Bracer" as a proper noun |
| orbment | orbment | Keep, genre term |
| quartz | cuarzo | |
| sepith | sepith | Keep |
| arts | artes | |
| craft | craft | Keep (genre convention in ES) |
| Liberl, Grancel, Ruan, Bose, Zeiss | sin traducir | Proper nouns |
