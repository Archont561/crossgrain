---
id: MILESTONE-3
title: Workflow extensions and local dispatch
status: To Do
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 3000
---

## Goal

Design the optional plugin-action and data-only macro contracts, plus explicit local trigger lifecycle, within the established workflow core.

## Included tasks

- [ ] [TASK-58](../tasks/task-58%20-%20Design-workflow-plugin-action-contract.md)
- [ ] [TASK-59](../tasks/task-59%20-%20Design-data-only-workflow-macros.md)
- [ ] [TASK-60](../tasks/task-60%20-%20Design-local-workflow-trigger-lifecycle.md)

## Dependencies and sequencing

TASK-58 requires TASK-51 and TASK-56; TASK-59 requires TASK-58; TASK-60 requires TASK-56 and TASK-57 (and TASK-21, which is complete). These slices may proceed in parallel when their prerequisites are met.

## Exit criteria

- TASK-58, TASK-59, and TASK-60 design acceptance criteria are complete, with their distinct plugin, macro, manual/watch, and Git-hook boundaries documented.
- No trigger registry, hook installer, macro execution engine, or second scheduler is implemented or implicitly authorized.
