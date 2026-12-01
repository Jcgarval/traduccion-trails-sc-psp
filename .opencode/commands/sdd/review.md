---
description: Adversarial review of a spec's implementation (SDD step 5)
agent: reviewer
subagent: true
---

Review spec $ARGUMENTS.

Read `specs/$ARGUMENTS-*/{spec,plan,tasks}.md`, the change itself, and the docs that should
have been updated. Run the plan's verification commands where you can.

Report findings in severity order (data loss/corruption, correctness, spec compliance, Spanish
quality, doc drift), each with file:line, why it matters and the minimal fix. Finish with
`BLOCKING: <n>` and, when zero, `APPROVED`.

Do not edit files. Do not restate the diff.
