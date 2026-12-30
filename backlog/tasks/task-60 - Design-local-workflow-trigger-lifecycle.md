---
id: TASK-60
title: Design local workflow trigger lifecycle
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-21
  - TASK-56
  - TASK-57
references:
  - backlog/milestones/milestone-3 - Workflow-extensions-and-local-dispatch.md
  - backlog/tasks/task-55 - Reconcile-native-workflow-trigger-and-context-designs.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-9 - Native-Git-hook-integration-proposal.md
  - backlog/docs/doc-15 - Native-Git-hook-integration-design.md
  - backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md
type: spike
ordinal: 60000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design local workflow dispatch and lifecycle as a separate concern from workflow discovery and graph planning. Reuse existing watch and hook mechanisms; do not implement a trigger registry, daemon, or hook installer. This task separates low-risk manual/watch decisions from the doc-15-gated Git-hook path.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define explicit manual CLI dispatch and distinguish discovery, validation, planning, and execution; discovery or repository opening never dispatches work.
- [x] #2 Decide whether existing foreground filesystem watch is in the first approved scope; define coalescing, overflow, cancellation, and plan/run behavior by reuse of existing watcher semantics.
- [x] #3 Specify Git-hook event mapping only as opt-in dispatch through the existing hook manager; preserve exact staged-index snapshot requirements and doc-15 install/rollback/Lefthook parity gates.
- [x] #4 Record timer-via-external-CLI as a possible caller and keep daemon/IPC, process/service event listeners, GitHub webhooks, and hosted triggers explicitly deferred.
- [x] #5 Define trigger request/lifecycle observations, deterministic matching, failure propagation, and test scenarios without adding a second event bus or scheduler.
- [x] #6 Update doc-31 and record trigger choices as proposed until maintainer review; no hook installer or trigger registry is implemented here.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-21/doc-15 for hook lifecycle and on TASK-56/TASK-57 for workflow dispatch and context semantics.
- A pre-commit workflow must consume the exact staged index or fail clearly; it must never silently substitute unstaged working-tree bytes.
- Watch and hook scope are independent decisions: approving manual/watch does not approve hook installation or replacement.

## Completion Evidence

- Defined explicit manual dispatch and foreground watch reuse, request/lifecycle observations, deterministic matching, failure/cancellation propagation, overflow/coalescing/pending-change behavior, and deferred external timer/daemon/webhook boundaries in doc-31.
- Preserved opt-in existing hook-manager mapping and doc-15's separate exact staged-index, install/rollback, Lefthook parity, cross-platform, and maintainer-approval gates; no working-tree fallback is permitted for pre-commit.
- Recorded adversarial scenarios for discovery without dispatch, preflight/no-side-effect behavior, watch races/overflow/cancellation, ambiguous matching, staged-index partial staging, and deferred triggers.
- Design-only: no trigger registry, second scheduler/event bus, daemon, hook installer/replacement, or implementation ticket was created. Manual/watch approval cannot waive the outstanding TASK-55/doc-15 review.
