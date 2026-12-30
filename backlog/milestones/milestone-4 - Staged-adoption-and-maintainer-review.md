---
id: MILESTONE-4
title: Staged adoption plan and maintainer review
status: Done
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 4000
---

## Goal

Produce a parity-gated migration plan and one integrated, reviewable proposal; get explicit maintainer disposition before creating implementation tickets for the proposed workflow expansion.

## Included tasks

- [x] [TASK-61](../tasks/task-61%20-%20Design-staged-tools-workflow-migration.md)
- [x] [TASK-55](../tasks/task-55%20-%20Reconcile-native-workflow-trigger-and-context-designs.md)

## Dependencies and sequencing

TASK-61 requires TASK-56, TASK-58, and TASK-60. TASK-55 is the final synthesis and depends on TASK-56 through TASK-61.

## Exit criteria

- TASK-61 and TASK-55 acceptance criteria are complete, including the staged tools ownership/migration plan and reconciled design, open decisions, and test scenarios.
- The proposed v1 scope receives explicit maintainer disposition. Implementation tickets are created only for approved scope; hosted GitHub workflow execution, fleet migration, and unrelated deferred features remain out of scope.

## Completion evidence

TASK-61 and TASK-55 are complete as design-only work. The integrated doc-31 records the command inventory, staged pilot and parity gates, and the explicit maintainer disposition: local task/shell/manual core approved; watch staged after manual; plugin actions/macros approved as a later phase; opt-in hook mapping only through existing Lefthook with doc-15 gates intact; Lua via `mlua` deferred to a separate design-only review; and no hosted workflow/release migration. No implementation tickets, runtime changes, hook installer, or `tools/` migration were created.
