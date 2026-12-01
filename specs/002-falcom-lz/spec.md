# Spec 002 — Falcom LZ codec (decompress + recompress)

- **Status:** done
- **Owner:** planner
- **Depends on:** 001-bootstrap

## Problem

Every interesting payload in this game — story scripts (`map4/*.bin`), voice, textures — is
stored with a Falcom LZ variant that we cannot decode. 640 brute-forced LZSS variants failed
(`tools/research/brute_lzss.py`), so the format must be implemented from a reference rather than
guessed. Until it works, no story text can be read, let alone translated.

## Goal

A `tools/lz.py` module that decompresses and recompresses container payloads losslessly, proven
against a known plaintext/compressed pair and a full container rebuild.

## Requirements

1. MUST decompress a compressed container entry to exactly `plain_size` bytes.
2. MUST reproduce `data_sc/text/psele.txt` byte-for-byte from `psele.txt` inside
   `data_sc/map5/dt0001.dat` (661 stored → 984 plain). This is the known pair.
3. MUST recompress: `decompress(compress(x)) == x` for the known pair and for at least two
   `.vag` entries from the same container.
4. MUST expose a CLI: `python tools/lz.py decompress IN OUT --size N`, `--check` mode that
   prints pass/fail instead of writing.
5. MUST rebuild a container: parse table, replace payloads, recompute offsets and stored sizes,
   keep untouched entries byte-identical.
6. SHOULD match the game's own compression on re-encode (same output bytes) where feasible; if
   not, the rebuilt container MUST still load in PPSSPP.
7. MUST fail loudly on truncated input, invalid back-references, or output-size mismatch.

## Out of scope

- Decoding the `E####.x` script bytecode (spec 003).
- Any translation.
- `.itp` image re-encoding.

## Acceptance criteria

- [x] AC1 — `python tools/lz.py decompress "<entry>" out.bin --size 984` applied to entry 0 of
      `dt0001.dat` produces a SHA-256 equal to `data_sc/text/psele.txt`. Verified via
      `python tools/lz.py --check` (sha256 `41db373e9fda09a1…`).
- [x] AC2 — round-trip of that pair and two `.vag` entries passes in `--check` mode.
      (`python tools/lz.py --check` → 5/5 PASS, includes `e0110.bin` too.)
- [x] AC3 — a rebuilt `dt0001.dat` re-parses with `tools/container.py`, has identical entry
      names/counts, and every entry decompresses to the same plaintext as the original. Verified
      by rebuilding in `work/` with `container_build.build_container` and comparing all plaintexts.
- [x] AC4 — PPSSPP boots a patched ISO built from the rebuilt container (save-menu data) and the
      save/load screens still work. Evidence: `qa/002-save-menu.md`, user-confirmed 2026-12-01.
- [x] AC5 — `docs/tech/formats.md` §3 is updated from `[open]` to `[verified]` with the
      algorithm description and the evidence commands.

## Risks / unknowns

- The variant may be a non-standard bit packing (e.g. 16-bit flags). If the reference
  implementation does not match, compare control-byte cadence on the known pair before changing
  the model.
- Recompression may be size-unstable; if the rebuilt container grows, offsets shift and the
  rebuild tool must handle it (planned), not the codec.

## References

- `docs/tech/formats.md` §2–§3
- `tools/research/brute_lzss.py`, `tools/research/align.py`
- Upstream: `github.com/ZhenjianYang/EDDecompiler`, `ghpages.uyjulian.pw/falcom-dumps/tools`
