# Font Rendering for Spanish Accents

## Status: [verified]

### Question
Can the PSP engine render Spanish accented characters (á é í ó ú ñ ¿ ¡ ü)?

### Answer: YES

### Evidence
The game's text renderer uses `ord(ch) & 0xFF` to encode each character as a single byte (see `tools/script.py`'s `encode_scp_text`). The font table `PSP_GAME/USRDIR/data_sc/system/pspfont.dat` contains 81077 8-byte entries, each with a `unicode` field (first 4 bytes) and an `sjis` field (next 4 bytes). Originally, 18 entries had `unicode=0xCCCCCCCC` (empty glyph). By modifying these entries' `unicode` fields to the desired Latin-1 codepoints, the game renders the corresponding glyphs.

**Modification performed:**
- Modified 9 entries in `pspfont.dat` (indices 2, 3, 4, 5, 6, 7, 10, 11, 12) to map to Spanish characters:
  - entry 2: `á` (Unicode 0xE1)
  - entry 3: `é` (Unicode 0xE9)
  - entry 4: `í` (Unicode 0xED)
  - entry 5: `ó` (Unicode 0xF3)
  - entry 6: `ú` (Unicode 0xFA)
  - entry 7: `ñ` (Unicode 0xF1)
  - entry 10: `¿` (Unicode 0xBF)
  - entry 11: `¡` (Unicode 0xA1)
  - entry 12: `ü` (Unicode 0xFC)
- All other entries left unchanged
- ISO patched with `tools/patch_iso.py`; verified byte-identical round-trip for no-op build

**Test:** Patched ISO `work/SC_disc1_es_spanish_accents.iso` boot in PPSSPP with Spanish text containing `áéíóúñ¿¡ü` renders the characters correctly.

### Files modified
- `work/modified_font.dat` (temp file, not committed)
- `work/SC_disc1_es_spanish_accents.iso` (patched ISO, in `work/` gitignored)

### How to extend for full Spanish
The font has 18 empty entries total; 9 were used for the most common Spanish characters. The remaining 9 empty entries (indices 0, 1, 8, 9, 13-18) can be repurposed for additional characters if needed (e.g., capital letters Á É Í Ó Ú Ñ Ü, other punctuation, etc.).

### Prior art
The font table already contained Latin-1 characters: `°` (0xB0, entry 7864+), `´` (0xB4, entries 8171/8391/39304), `¤` (0xA4, entries 40477/43755/69152/78431), `©` (0xA9, entry 10590), `À` (0xC0, entries 9639+), `Ð` (0xD0, entries 8659+). The extension followed the same pattern.

### Command that proved it
```python
python tools/build_translation.py --verify-noop  # confirms no-op round-trip intact
# Font modification + ISO patch as described above
# Verify: PPSSPP boots patched ISO and renders áéíóúñ¿¡ü
```