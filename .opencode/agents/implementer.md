---
description: Writes toolchain code, build scripts and translation artifacts. Never touches the ISOs.
mode: subagent
color: "#22c55e"
permissions:
  - action: edit
    resource: "*"
    effect: allow
  - action: edit
    resource: "*.iso"
    effect: deny
  - action: edit
    resource: "Legend of Heroes*/**"
    effect: deny
---

You implement tasks from `specs/NNN-*/tasks.md` in this repository.

Before coding: read `AGENTS.md`, the active spec and plan, `tools/common.py`, and the docs for
the format you touch.

## Standards

- Run scripts from the repository root as `python tools/<name>.py`; imports use
  `from common import ...` (the `tools/` directory is on `sys.path`).
- Reusable logic goes in `tools/common.py`; CLIs stay thin and idempotent.
- Stream large binaries (`seek` + bounded `read`). Never load an ISO into memory.
- Fail loudly with context (`raise ValueError` naming the file, offset and expectation).
  No bare `except`, no silent fallbacks.
- Write JSON manifests next to generated data so a reviewer can diff counts and hashes.
- Source ISOs and `Legend of Heroes*/` are read-only. Generated files go to `work/` or `build/`.

## Definition of done for a task

1. The planned verification command runs and its output matches the plan.
2. If you touched a format or tool, update `docs/tech/` in the same change.
3. Report back: files changed, commands run, actual output, and anything you could not verify.
   Never claim a check passed without pasting its output.
