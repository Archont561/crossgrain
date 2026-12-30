---
id: TASK-66
title: Add foreground workflow watch
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-60
  - TASK-64
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/tasks/task-57 - Reconcile-workflow-context-and-condition-semantics.md
  - backlog/tasks/task-60 - Design-local-workflow-trigger-lifecycle.md
  - backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: task
ordinal: 66000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Add explicit foreground `crossgrain workflow watch NAME` by reusing the existing WatchService and approved TASK-60 lifecycle contract. Keep it caller-controlled and preserve the existing `crossgrain run --watch` task-selector behavior. Do not add a daemon, service, IPC/event bus, or second scheduler.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define closed structural watch declarations for workflow selection and workspace-relative include/exclude paths; reject arbitrary expressions and implicit Git-state matching.
- [x] #2 Reuse existing watcher adapters, debounce/coalesce/reconcile behavior, cancellation, and task execution path; a reconciled burst causes at most one dispatch per workflow/invalidation window.
- [x] #3 Preserve renamed old/new paths and deleted paths as records; overflow or lost history causes conservative full invalidation/run or a clear failure, never a silent empty delta.
- [x] #4 Retain changes arriving during a run for a later reconciled dispatch; cancellation does not drop pending changes or report success.
- [x] #5 Add deterministic tests for burst coalescing, rename/delete, overflow, change-during-run, cancellation, no overlapping runs, and plan/run behavior.
- [x] #6 Keep watch explicitly opt-in and foreground; do not alter `crossgrain run --watch`, hooks, `tools/`, hosted CI, or add a trigger daemon.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-60's approved watch scope and TASK-64's explicit manual dispatch core.
- Use existing WatchService semantics and doc-13 context/provenance rules; fail closed when a safe full run is unavailable.
- Workflow watch declarations identify a workflow but do not create a general trigger registry or event bus.

## Completion Evidence

- Added the closed `watch` trigger declaration with workspace-relative POSIX include/exclude glob patterns and rejected unknown fields, expressions, absolute paths, traversal, and Windows drive paths.
- Added explicit foreground `crossgrain workflow watch NAME`; plan/dry-run share the normal compiled workflow plan, and dispatch executes the recompiled workflow through `execute_workflow` / the existing task executor.
- Reused `WatchService`, normalized watcher events, coalescing, debounce, polling/native reconciliation, overflow handling, and cancellation. Workflow dispatches are serial; snapshots taken before dispatch preserve changes arriving during execution. Native workflow watch reconciles periodically to catch lost event history.
- Watch events retain rename old/new paths; polling snapshots and deleted events preserve deleted path records. Overflow forces a conservative full workflow run. Cancellation returns failure, not success.
- Deterministic coverage exercises burst coalescing, rename/delete records, overflow, changes during execution, polling reconciliation, cancellation, serialized dispatch, structural declaration validation, and plan/run behavior. Existing task-watch tests remain unchanged and pass.
- Validation: Crossgrain tests `354 passed, 3 skipped`; Ruff check/format, rumdl on the updated package README, and `git diff --check` passed.
- No daemon, second task scheduler, hooks, root `tools/`, hosted CI, or existing `crossgrain run --watch` behavior was changed.
