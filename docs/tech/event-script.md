# Event script format (`map4/*.bin`, ED6 SC scena) — **[partially verified]**

Status: **[partially verified]**. Header layout and text opcodes match the ED6 SC PC scena
format (reference: ZhenjianYang/EDDecompiler `ED6SCScenarioScript.py` /
`ScenaOpTableED6SC.py`) and were verified against decompressed PSP USA bytes. Pointer/offset
fixup for length-changing text replacement is **[implemented, partially verified]** (see §4).

## 1. Where scripts live

- Container: `data_sc/map4/*.mc1` (and other map containers) — Falcom container, see `formats.md` §2.
- Entry: usually `<map>.bin` (compressed, BZip mode 2). Example: `e0110.mc1` → `e0110.bin`,
  8809 stored → 17409 plain.
- Decompress with `tools/lz.py decompress` after unpacking the container entry payload.

**[verified]** Decompressed `e0110.bin` contains readable English dialogue with `#200F`-style
speaker tags and control bytes.

## 2. File layout — **[verified]**

Verified on e0110/c0500/c1104 (disc1) and c0303 (disc2). Layout matches ED6SC PC scena.

### Header (0x00..0x63, 100 bytes)

| Offset | Type | Field | e0110 | Notes |
|--------|------|-------|-------|-------|
| 0x00 | char[10] | `MapName` | `event\0...` | Location label / place name |
| 0x0A | char[14] | `Location` | `E0110.x\0...` | Script filename |
| 0x18 | u16 | `MapIndex` | 1 | |
| 0x1A | u16 | `MapDefaultBGM` | 0x0057 | |
| 0x1C | u16 | `Flags` | 0 | |
| 0x1E | u16 | `EntryFunctionIndex` | 0xFFFF | |
| 0x20 | u32[8] | `IncludedScenario` | all FFFFFFFF | |
| 0x40 | u16 | `Reserved` | 0 | |
| 0x42 | (u16 off,u16 count)[6] | `ScnInfo` | see below | chip, chipPat, npc, monster, event, actor |
| 0x5A | u16 | `StringTableOffset` | 0x43A0 | |
| 0x5C | u32 | `HeaderEndOffset` | 0x1DE | also first function offset in e0110 |
| 0x60 | u16 | `ScenaFunctionTable.Offset` | 0x437A | |
| 0x62 | u16 | `ScenaFunctionTable.Size` | 0x0026 | bytes, count = Size/2 |

### Regions (e0110)

| Range | Content | Evidence |
|-------|---------|----------|
| 0x64..0xA7 | Entry points (1 × 0x44) | (ScnInfo[0].off - 0x64)/0x44 == 1 |
| 0xA8..0xC0 | ScnInfo[0] chips (6 entries) | next at 0xC1 |
| 0xC1..0xD9 | ScnInfo[1] chipPats (6 entries) | next at 0xDA |
| 0xDA..0x1B9 | ScnInfo[2] NPCs (7 × 0x20 = 0xE0) | ends exactly at 0x1BA |
| 0x1BA..0x1DD | ScnInfo[5] actor (1 × 0x24) | ends exactly at 0x1DE = HeaderEndOffset |
| 0x1DE..0x4379 | Code/instructions | function table points here |
| 0x437A..0x439F | Function table (19 × u16) | ends exactly at StringTableOffset |
| 0x43A0..end | String table | `@FileName\0Josette\0Don\0...` |

**[verified]** Boundary math checks out: NPCs end at actor offset, actor ends at HeaderEndOffset,
function table ends at StringTableOffset.

**[open]** Exact ScnInfo entry sizes for chip/chipPat/monster/event in this PSP variant (NPC=0x20
and Actor=0x24 match ED6SC PC). Chip/pat gaps suggest 4-byte entries or padding; confirm before
using for relocation.

## 3. Text encoding — **[verified]** (opcode identity), **[partially verified]** (full semantics)

Text is inline in the instruction stream. Relevant opcodes (ED6SC):

| Opcode | Name | Operands | Notes |
|--------|------|----------|-------|
| 0x54 | `AnonymousTalk` | `S` | |
| 0x58 | `CloseMessageWindow` | — | seen after dialogue blocks |
| 0x5B | `ChrTalk` | `W, S` | u16 char id, ScpString |
| 0x5C | `NpcTalk` | `W, S, S` | char id, name, text |
| 0x5D | `Menu` | `hhhcS` | includes string |
| 0x60 | `SetChrName` | `S` | |

**[verified]** In e0110.bin, `0x5B 0A 00 ...` appears before `#200FHey, you guys.` — matches
`ChrTalk(char=0x000A, string)`. 127 `#...F` tag occurrences found in e0110.bin.

### ScpString control codes (from ED6SC reference, observed in bytes)

| Code | Name | Meaning | Observed |
|------|------|---------|----------|
| 0x01 | LINE_FEED | line feed | [open] |
| 0x02 | ENTER | wait/next page | **[verified]** `\x02\x03`, `\x02\x00` seen |
| 0x03 | CLEAR | clear window | **[verified]** follows ENTER in some cases |
| 0x07 | COLOR | color + 1 byte | [open] |
| 0x1F | ITEM | item id u16 | [open] |

Strings terminate with `\x00` in the instruction encoding. `#xxxF` / `#xxxxF` are literal ASCII
bytes inside the string payload (speaker/face control), not separate opcodes.

## 4. Replacement safety — **[open]**

### Offset-bearing fields (must fix on length change)

**[verified present, fixup rules open]**

- Header: `ScnInfoOffset[i].Offset` (6×u16 at 0x42), `StringTableOffset` (u16 0x5A),
  `HeaderEndOffset` (u32 0x5C), `ScenaFunctionTable.Offset` (u16 0x60).
- Function table: every u16 entry at `ScenaFunctionTable.Offset`.
- Code: ED6SC uses absolute file offsets for `Jump` (0x03), `Jc` (0x02), `Switch` (0x04),
  `Call` (0x05), `NewScene` (0x06), and other branch targets — **[assumed from ED6SC PC, verify on PSP]**.
- ScnInfo internal offsets: NPC/monster/event/actor init/talk function indices are
  scena/function indices (not file offsets) — **[assumed, verify]**.

### Strategy

- **Same-length replacement**: **[verified]** no-op round-trip byte-identical on 4 fixtures
  (e0110: 168 entries, c0500: 22, c1104: 157, c0303: 135; 0 errors each).
- **Length-changing replacement**: **[implemented]** in `tools/script.py` with
  `--allow-length-change`. Fixes header offsets (ScnInfo[0..5].off, StringTableOffset,
  HeaderEndOffset, FuncTableOffset), FuncTable entries, and code absolute offsets for
  Jump (0x03), Jc (0x02), Switch (0x04) incl. lambda bodies (0x45/0x46) and EXPR_EXEC_OP
  (0x1C). Validated by fuzz re-extract (0 errors) on e0000/e0001/e0110 with ±1/±6 byte
  deltas. PPSSPP boot with length-changed scripts (patch009) completed without crash or
  regression; **[open]** visual confirmation that a modified line renders was not obtained.
  **[open]**: exhaustive proof that no other absolute file offsets exist in code (e.g.
  NewScene/Call targets if any).

## 5. Evidence

```powershell
python work/probe_e0110.py          # e0110 string/tag dump
python work/probe_scripts2.py       # cross-file header/tag sample (disc1+disc2)
python work/probe_hdrs.py           # header fields across 4 scripts
python tools/lz.py decompress ...   # produces work/e0110.bin.dec
python tools/script.py --check      # no-op round-trip: e0110/c0500/c1104/c0303 PASS
python tools/script.py extract work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/e0110.mc1 e0110.bin --out work/e0110_extract.json
```

Sampled scripts: `e0110.bin` (17409, 127 tags), `c0500.bin` (2595, 1), `c1104.bin` (21080, 155),
`c0303.bin` (17833, 127). `c0101.bin` (disc2) is **mode 3** compressed — not decodable by
current `tools/lz.py` (expected failure).

## 6. Next steps

1. ~~Map function table and all offset-bearing fields; build a complete offset fixup list.~~ Done (T6).
2. ~~Write `tools/script.py extract/reinsert --check` with no-op byte-identical round-trip.~~ Done (T7).
3. ~~Test length-changing reinsertion on a scratch copy.~~ Done (T6); fuzz-validated.
4. PPSSPP smoke test with rebuilt mc1 (no-op, patch003) done; length-changed (patch009) boot ok/no crash, visual modified-line confirmation pending.
5. Spec 004 corpus extraction (`tools/extract_corpus.py`) is the next milestone.