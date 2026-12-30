---
id: MILESTONE-3
title: Workflow extensions and local dispatch
status: Done
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 3000
---

## Goal

Design the optional plugin-action and data-only macro contracts, plus explicit local trigger lifecycle, within the established workflow core.

## Included tasks

- [x] [TASK-58](../tasks/task-58%20-%20Design-workflow-plugin-action-contract.md)
- [x] [TASK-59](../tasks/task-59%20-%20Design-data-only-workflow-macros.md)
- [x] [TASK-60](../tasks/task-60%20-%20Design-local-workflow-trigger-lifecycle.md)

## Dependencies and sequencing

TASK-58 requires TASK-51 and TASK-56; TASK-59 requires TASK-58; TASK-60 requires TASK-56 and TASK-57 (and TASK-21, which is complete). These slices may proceed in parallel when their prerequisites are met.

## Exit criteria

- TASK-58, TASK-59, and TASK-60 design acceptance criteria are complete, with their distinct plugin, macro, manual/watch, and Git-hook boundaries documented.
- No trigger registry, hook installer, macro execution engine, or second scheduler is implemented or implicitly authorized.

## Completion evidence

TASK-58, TASK-59, and TASK-60 are complete as design-only slices in doc-30/doc-31. The action and macro extensions remain proposed pending TASK-55 maintainer disposition; local manual/watch decisions do not authorize hook installation or replacement. Doc-15's exact staged-index, parity, rollback, and approval gates remain binding. No runtime behavior, trigger registry, hook installer, macro engine, second scheduler/event bus, or implementation tickets were added.
