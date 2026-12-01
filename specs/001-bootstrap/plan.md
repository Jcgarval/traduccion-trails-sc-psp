# Plan 001 — Bootstrap

- **Spec:** `specs/001-bootstrap/spec.md`
- **Status:** done

## Approach

Read the ISOs directly instead of installing a ripping suite: no 7z was available, and a
20-line ISO9660 walker is enough for a fully readable image. Every finding was written down
immediately in `MEMORY.md`, then promoted to `docs/` once it had evidence from more than one
file. Machine-readable manifests (`index_disc*.json`) replace manual note-taking so later tools
never re-walk the tree.

## Design

```
tools/common.py        constants, ISO reader, container parser, error type
tools/index_rom.py     ISO9660 walker -> tools/index_disc<N>.json (--check mode)
tools/extract.py       ISO path / prefix -> work/extracted/disc<N>/...
tools/container.py     print entry table, --unpack payloads
tools/research/        throwaway probes kept for provenance
```

Disc identities are derived from `ISO_DIRNAME` + disc number, so a script never hardcodes a
filename. Containers are validated on parse (four equal counts, offsets inside the file) so a
wrong assumption fails loudly instead of producing silent garbage.

## Steps

1. Index both ISOs.
2. Map the directory tree; identify text-bearing directories by extracting samples.
3. Parse container headers across every `.dat`/`.bcc`/`.mc*` file and census their payloads.
4. Decode `data_sc/text/*._dt` as a u16 offset table + NUL-terminated strings; find the
   `t_item2._dt` counter-example.
5. Try to locate plaintext story text: scans, ASCII-run ranking, LZSS brute force against a
   known (compressed, plaintext) pair. All negative results recorded.
6. Survey prior art to avoid duplicating existing fan work.
7. Write the project scaffolding: AGENTS.md, MEMORY.md, docs, specs, agents, commands.

## Verification

| Check | Command | Expected |
|-------|---------|----------|
| Index valid | `python tools/index_rom.py --check` | both discs `ok` |
| Container parser | `python tools/container.py work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map5/dt0001.dat` | 30 entries, `psele.txt` 661→984 |
| Extraction | `python tools/extract.py 1 "/PSP_GAME/USRDIR/data_sc/text/t_item._dt" --dry-run` | 1 file, 40,284 bytes |

## Rollback

Nothing to roll back: the ISOs were never modified, and all discoveries are additive docs.

## Open decisions

- Whether `tools/index_disc*.json` stays committed (currently yes: ~1.2 MB each of pure
  path/offset metadata, regenerable, makes every other tool instant).
