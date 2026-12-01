---
description: Write plan.md for an existing spec (SDD step 2)
agent: planner
subagent: true
---

Spec number: $ARGUMENTS

Read `specs/$ARGUMENTS-*/spec.md` and everything it references. If the spec does not exist,
stop and say which specs do exist.

Write `specs/$ARGUMENTS-*/plan.md` from `specs/_templates/plan.md`:

- Approach, plus the alternative you rejected and why.
- Files to add or change, data structures, CLI surface.
- Ordered steps that map to the acceptance criteria.
- A verification table where every row is a real command on this machine and its expected
  output, not a description.
- Rollback, open decisions.

Do not implement. Flag any requirement that cannot be verified with a command.
