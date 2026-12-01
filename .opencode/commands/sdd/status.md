---
description: Summarise project state: active spec, task progress, blockers
agent: coordinator
subagent: false
---

Give a status report. Read, in this order: `MEMORY.md` §0 and §5, every `specs/*/tasks.md`
(status flags and unchecked tasks), and `git status`/`git log --oneline -5`.

Also run `python tools/index_rom.py --check` and report whether both indexes are current.

Output, briefly:

1. Current milestone and its completion count (`done/total` tasks).
2. Blockers, with the task ID and reason.
3. Anything in the working tree that is not part of an active spec.
4. The single next action, with the exact command or `/sdd/*` invocation to start it.

Reply in Spanish. Do not start work.
