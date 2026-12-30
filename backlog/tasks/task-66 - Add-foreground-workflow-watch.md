---
id: TASK-66
title: Add foreground workflow watch
status: To Do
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
- [ ] #1 Define closed structural watch declarations for workflow selection and workspace-relative include/exclude paths; reject arbitrary expressions and implicit Git-state matching.
- [ ] #2 Reuse existing watcher adapters, debounce/coalesce/reconcile behavior, cancellation, and task execution path; a reconciled burst causes at most one dispatch per workflow/invalidation window.
- [ ] #3 Preserve renamed old/new paths and deleted paths as records; overflow or lost history causes conservative full invalidation/run or a clear failure, never a silent empty delta.
- [ ] #4 Retain changes arriving during a run for a later reconciled dispatch; cancellation does not drop pending changes or report success.
- [ ] #5 Add deterministic tests for burst coalescing, rename/delete, overflow, change-during-run, cancellation, no overlapping runs, and plan/run behavior.
- [ ] #6 Keep watch explicitly opt-in and foreground; do not alter `crossgrain run --watch`, hooks, `tools/`, hosted CI, or add a trigger daemon.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-60's approved watch scope and TASK-64's explicit manual dispatch core.
- Use existing WatchService semantics and doc-13 context/provenance rules; fail closed when a safe full run is unavailable.
- Workflow watch declarations identify a workflow but do not create a general trigger registry or event bus.

## Completion Evidence

_Not started._
