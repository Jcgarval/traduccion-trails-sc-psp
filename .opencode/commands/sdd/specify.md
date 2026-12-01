---
description: Turn a milestone into spec.md + plan.md + tasks.md (SDD step 1)
agent: planner
subagent: true
---

Milestone to specify:

$ARGUMENTS

Read `AGENTS.md`, `MEMORY.md`, `docs/tech/formats.md`, `docs/project/style-guide.md` and
`docs/project/glossary.md`. Pick the next free `specs/NNN-slug/` number.

Write, using `specs/_templates/`:

1. `spec.md` — problem, goal, numbered MUST/SHOULD requirements, out of scope, acceptance
   criteria each tied to a command or a screenshot, risks.
2. `plan.md` — approach with the rejected alternative, files and interfaces, ordered steps,
   a verification table (`check | command | expected`), rollback.
3. `tasks.md` — small ordered tasks with stable IDs.

Then print the paths, the acceptance criteria, and any question that must be answered before
implementation can start. Do not write code.
