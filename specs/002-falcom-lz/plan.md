# Plan 002 — Falcom LZ codec

- **Spec:** `specs/002-falcom-lz/spec.md`
- **Status:** approved

## Approach

Port a proven implementation instead of re-deriving the format. The prior brute-force sweep
assumed a byte-oriented 8-flag LZSS; the control-byte cadence on the known pair suggests a
different token layout. Read the upstream decompiler's codec first, port the minimal decoder to
Python, and validate against `psele.txt` before touching anything else.

Rejected alternative: keep brute-forcing parameters. 640 combinations already failed; the search
space grows quadratically and each miss teaches nothing.

## Design

```
tools/lz.py
    decompress(data: bytes, plain_size: int) -> bytes
    compress(data: bytes) -> bytes            # deterministic, round-trip safe
    cli: decompress IN OUT --size N | --check
tools/container_build.py   (T5+: rebuild a container from a payload map)
```

- `lz.py` is pure and side-effect free; the CLI is a thin wrapper.
- Both functions raise `LzError` (subclass of `ValueError`) with offset context.
- `decompress` stops exactly at `plain_size` and asserts no trailing garbage.
- `compress` is only required to round-trip, not to byte-match the original encoder.

## Steps

1. Obtain and read the reference implementation; note the token/flag layout and any PSP-specific
   quirk.
2. Implement `decompress`, test against the known pair; iterate until the SHA matches.
3. Implement `compress`; verify `decompress(compress(x)) == x` on the pair and two `.vag` entries.
4. Add `--check` and a small self-test fixture list (no game data committed, paths only).
5. Implement container rebuild: parse, substitute, recompute offsets, write.
6. Rebuild `dt0001.dat`, re-extract, compare plaintext of every entry.
7. Build a test ISO with the rebuilt container and boot it in PPSSPP.
8. Update `docs/tech/formats.md` §3 and `docs/tech/toolchain.md`.

## Verification

| Check | Command | Expected |
|-------|---------|----------|
| Known pair | `python tools/lz.py decompress work/dt0001/psele.txt.lz out.bin --size 984` | 984 bytes; sha256 == `data_sc/text/psele.txt` |
| Round-trip | `python tools/lz.py --check` | `3/3 ok` |
| Container rebuild | `python tools/container_build.py ... --out work/dt0001.rebuilt.dat` | same entry names; all payloads inflate identically |
| Reparse | `python tools/container.py work/dt0001.rebuilt.dat` | 30 entries, sizes consistent |
| Game boot | PPSSPP on the patched ISO | title → save menu renders |

## Rollback

`work/` only. The source ISOs are never modified; delete `work/dt0001*` and rebuild.

## Open decisions

- Whether to reuse the upstream implementation's table/bit order verbatim or normalise it to a
  cleaner internal model. Prefer verbatim until AC1–AC3 pass.
- Licence/credit wording for the ported algorithm — resolve before committing the port.
