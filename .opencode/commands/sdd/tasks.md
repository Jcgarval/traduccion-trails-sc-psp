---
description: Write tasks.md for an existing spec and plan (SDD step 3)
agent: planner
subagent: true
---

Spec number: $ARGUMENTS

Read `specs/$ARGUMENTS-*/spec.md` and `plan.md`. If either is missing, stop and say so.

Write `specs/$ARGUMENTS-*/tasks.md` from `specs/_templates/tasks.md`:

- Ordered tasks with stable IDs (`T1`, `T2`, ...), each independently checkable.
- Every task names the file(s) it touches and how it is verified.
- No task larger than roughly one focused session; split anything that mixes format work,
  tooling and translation.
- Group under Setup / Implementation / Verification / Documentation.

Print the task list. Do not implement.
