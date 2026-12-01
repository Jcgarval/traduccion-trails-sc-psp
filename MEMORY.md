# MEMORY.md — Project memory

> Living document. The **archivist** agent owns it; anyone may propose changes via a spec.
> Keep it factual: state what is *verified* (with evidence) separately from what is *believed*.
> Last updated: 2026-12-01

## 0. One-paragraph status

Project bootstrapped and the compression question is **solved**. The two source ISOs are indexed and
unencrypted; Falcom containers parse cleanly; the UI/menu/item/book text tables are readable; and
compressed payloads use **Falcom BZip mode 2**, which now decompresses correctly. Decompressing
`map4/e0110.mc1`'s `e0110.bin` yields the event script `E0110.x` with the full English dialogue in
plain sight, so the main story corpus is reachable. Spec 002 (codec/rebuild) is done; spec 003
(event-script layout) is **done** (AC1-AC4): header/opcodes mapped, `tools/script.py`
extract/reinsert passes no-op round-trip on 4 fixtures, and length-changing reinsertion with
offset fixup (`--allow-length-change`) is implemented and fuzz-validated. Spec 004 (corpus
extraction) is **done**: `tools/extract_corpus.py` produces `translation/corpus/disc{1,2}.json` +
`manifest.json` (disc1: 28,606 event + 5,883 text-table + 27,056 battle strings; 54 blockers).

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
- `data_sc/map4/e####.mc1` / `t####.mc1`: per-map bundles. `e0110.bin` = `event` + `E0110.x` script,
  BZip mode 2 compressed; decompressed it contains the English story dialogue. **Verified** main-story
  location.
- `data_sc/map5/dt0000.dat`: save slot illustrations (`.itp`). `dt0001.dat`: voice lines + `psele.txt`
  + `psele` menu image. `dt0002.dat`: save template assets (icons, fonts).
- `data_sc/joutyu.dat`: resident audio/fonts. `data_sc/start.dat`: boot assets + text tables + font.
- `data_sc/map4/*.mc1|mc2|mc3|mcc|mcl|mcp|mce|mcz`: geometry, collision, textures, plates, effects,
  cutscene voice. Not text.

### Toolchain / environment
- Python 3.14.6, Node 24.17.0, git 2.53. `numpy` installed.
- PPSSPP: `C:\Program Files\PPSSPP\PPSSPPWindows64.exe`.
- Git initialized at bootstrap; `work/`, `build/` and `*.iso` are ignored.
- `tools/script.py` supports `extract`, `reinsert [--allow-length-change]`, `--check`; no-op
  round-trip verified on e0110/c0500/c1104/c0303 (0 errors).
- `tools/patch_iso.py` patches one file in an ISO9660 image by appending replacement bytes and
  updating the file's directory record (LBA + size, both endians). Used for patch003/patch009.

## 2. Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| D1 | Work in `work/`, patch source ISOs from a script, never edit them in place | Reversibility |
| D2 | Track translation as committed JSON/CSV keyed by `(disc, container, entry, string_index)` | Diffable, reviewable, tool-friendly |
| D3 | Spanish variant = **castellano (España)** | Consistent with Malakito's FC translation; user decision pending final confirmation |
| D4 | Use SDD (spec → plan → tasks → implement → review) for every milestone | Keeps a 2-disc ROM hack auditable |
| D5 | Reuse upstream research/tools where licenses allow (EDDecompiler, Liberl News tooling) instead of re-inventing | Big time saver; must be credited |

## 3. Open questions / unknowns

1. ~~**Falcom LZ format**~~ **SOLVED 2026-12-01**: it is Falcom BZip **mode 2**, not LZSS.
   Entry payload framing and the 16-bit flag word are documented in `docs/tech/formats.md` §3.
   `psele.txt` (661 → 984) reproduces `data_sc/text/psele.txt` exactly. Story text confirmed
   readable inside `map4` event scripts.
2. ~~Event-script layout (`E####.x` / `e0110.bin`).~~ **Mostly solved 2026-12-01** (spec 003 done):
   header, ScnInfo, function table, StringTable, text opcodes (ChrTalk/NpcTalk/AnonymousTalk/Menu/
   SetChrName) and ScpString control codes mapped and verified on 4 fixtures. Offset fixup for
   length-changing text replacement implemented (`--allow-length-change`) and fuzz-validated
   (0 errors). **[open]**: exhaustive proof that no other absolute file offsets exist in code
   (NewScene/Call targets); PPSSPP visual confirmation that a length-changed line renders
   (boot ok/no crash obtained, visual modified-line not). See `docs/tech/event-script.md`.
3. Codecs with `mode` 3, 4 and 21 in `start.dat` (`t_item._dt`, `item2`, `pspfont.dat`): unknown.
   Does the game read those copies or the uncompressed `data_sc/text/` ones?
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

1. ~~Land `tools/lz.py` + `tools/container_build.py` (spec 002) and prove the round trip on
   `dt0001.dat` and `e0110.mc1`.~~ **Done 2026-12-01**: `lz.py --check` 5/5 PASS; `dt0001.dat`
   rebuild round-trips all 30 entries; AC4 PPSSPP smoke test passed (`qa/002-save-menu.md`).
2. ~~Map `E####.x` record layout (spec 003).~~ **Done 2026-12-01**: header/opcodes mapped;
   `tools/script.py` extract/reinsert no-op round-trip passes on e0110 (168)/c0500 (22)/
   c1104 (157)/c0303 (135), 0 errors; length-changing reinsertion with offset fixup
   (`--allow-length-change`) implemented and fuzz-validated; PPSSPP boot ok/no crash
   (patch003 no-op, patch009 length-changed). Evidence `qa/003-event-script.md`.
3. ~~Build `tools/extract_corpus.py` producing `translation/corpus/disc{N}.json` + a manifest
   (event scripts + text tables).~~ **Done 2026-12-01**: corpus extracted; 117,152 unique IDs
   across both discs; determinism verified (`--check`). Next: spec 005 translation.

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
# #   S p e c   0 0 5   p r o g r e s s   ( 2 0 2 6 - 1 2 - 0 1 )  
 -   t r a n s l a t e . p y   c r e a d o   c o n   C L I   - - c o r p u s ,   - - o u t - d i r ,   - - l a n g ,   - - d r y - r u n  
 -   T 1 - T 3   i m p l e m e n t a d a s :   e s q u e l e t o   C L I ,   e x t r a c c i � n   d e   p r o s e ,   c h e c k   d e   l o n g i t u d   p o r   c a t e g o r � a  
 -   R e s u l t a d o :   6 1 , 5 4 5   s t r i n g s   d i s c   1   ( 2 0 , 2 6 1   v i o l a t i o n s ) ,   5 5 , 6 0 7   s t r i n g s   d i s c   2   ( 1 5 , 7 0 5   v i o l a t i o n s )  
 -   T 4   e j e c u t a d a :   t r a n s l a t e . p y   - - d i s c   a l l   p r o d u j o   c o r p u s   c o n   l a n g u a g e :   ' e s '   y   s t a t u s :   ' t r a n s l a t e d ' / ' l e n g t h _ v i o l a t i o n '  
 -   P e n d i e n t e s :   T 5   ( a c t u a l i z a r   m a n i f e s t ) ,   T 6   ( v e r i f i c a r   r e i n s e r c i � n ) ,   T 7   ( i n d e x _ r o m . p y   - - c h e c k )  
 