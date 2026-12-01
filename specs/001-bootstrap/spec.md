# Spec 001 — Bootstrap: reconnaissance and project scaffolding

- **Status:** done
- **Owner:** planner
- **Depends on:** none

## Problem

The repository starts with two untouched ISOs and nothing else. Before any translation work
can be estimated or planned, we need to know whether the data is encrypted, where the text
lives, which tools exist, and how work will be organised and verified.

## Goal

A documented, reproducible starting point: indexed ISOs, a working extraction/inspection
toolchain, an agreed methodology, and written knowledge of what is known and unknown.

## Requirements

1. MUST index every file on both discs with location and size, reproducibly.
2. MUST extract and identify the text-bearing files, with a first-approximation format for each.
3. MUST document environment, methodology, style rules and glossary before translation begins.
4. MUST keep the source ISOs read-only and out of version control.
5. SHOULD locate the main story text or narrow down where it is.

## Out of scope

- Decoding the compressed script payloads (spec 002).
- Translating any string.
- Building a patch.

## Acceptance criteria

- [x] AC1 — `python tools/index_rom.py --check` reports both discs `ok` — run 2026-12-01.
- [x] AC2 — Every file extension inside the Falcom containers is enumerated and counted
      (`docs/tech/formats.md` §2).
- [x] AC3 — The `.dat`/`.bcc`/`.mc*` container layout is documented and implemented in
      `tools/common.py`, validated on >1,500 files.
- [x] AC4 — `data_sc/text/*._dt` is confirmed readable English and its offset-table format is
      documented, including the `t_item2._dt` counter-example.
- [x] AC5 — Main story text is **not** in plaintext anywhere trivially reachable; the evidence
      points to compressed `map4` event scripts (`docs/tech/formats.md` §3, §5).
- [x] AC6 — `AGENTS.md`, `MEMORY.md`, `docs/project/{charter,style-guide,glossary}.md`,
      `docs/research/prior-art.md` exist and agree with each other.
- [x] AC7 — SDD workflow, agent roster and `/sdd/*` commands exist and are usable.

## Risks / unknowns

- The "no plaintext story" conclusion rests on one aborted full-ISO scan plus container census.
  Spec 002 will confirm or refute it as soon as the decompressor works.

## References

- `docs/tech/formats.md`, `docs/tech/toolchain.md`, `docs/research/prior-art.md`
- `tools/index_disc1.json`, `tools/index_disc2.json`
