---
description: Execute the tasks of a spec by delegating to subagents (SDD step 4)
agent: coordinator
subagent: false
---

Implement spec $ARGUMENTS.

1. Read `specs/$ARGUMENTS-*/{spec,plan,tasks}.md`. Confirm the spec is approved; if not, stop
   and ask.
2. For each unchecked task in order: delegate to the right subagent (`rom-analyst` for format
   work, `implementer` for tools/build, `translator` for text), then verify the claimed result
   yourself against the plan's verification table.
3. Launch `reviewer` on the accumulated change. Send blocking findings back to the implementer
   until `APPROVED`.
4. Launch `qa-tester` if anything is player-visible.
5. Tick `tasks.md`, then launch `archivist`, then report status.

If a task is stuck after two attempts, mark it `[!]` with the reason and stop instead of looping.
