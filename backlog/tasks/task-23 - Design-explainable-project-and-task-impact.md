---
id: TASK-23
title: Design explainable project and task impact selection
status: To Do
assignee: []
created_date: '2026-12-08T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/doc-8 - Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/tasks/task-18 - Design-incremental-file-scoped-task-execution.md
type: spike
ordinal: 23000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design a conservative and explainable model for selecting policy and other tasks from workspace changes. Separate task fingerprint inputs from impact scope where their semantics differ, define explicit workspace-wide invalidation, and ensure a narrow affected run cannot silently omit required checks. This is a design and validation task, not approval to add an unrestricted policy DSL or enable aggressive skipping.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Specify project-level impact, task-level impact scope, task inputs used for cache correctness, project sources, workspace-level paths, and propagation through project and task dependency graphs.
- [ ] #2 Define invalidation for workspace/project manifests, policy configuration, lockfiles, shared tooling, unclassified paths, added/deleted/renamed files, and unavailable or shallow Git comparisons.
- [ ] #3 Specify conservative behavior for undeclared scopes, invalid configuration, unknown change kinds, and incomplete comparisons: broader selection or explicit error, never an unexplained empty success.
- [ ] #4 Define stable human and JSON explanations for directly affected tasks, policy reasons, shared-input invalidation, prerequisite closure, and excluded work; expose enough information to diagnose unexpectedly broad or narrow plans.
- [ ] #5 Build fixture-based parity tests comparing optimized selections with the full required-check set across representative workspace and project changes; document what equivalence can and cannot be proven.
- [ ] #6 Evaluate current `inputs`, project `sources`, selectors, tags, `affected`, `impact`, and `plan` behavior before proposing new fields or commands; minimize syntax and preserve existing full-run semantics.
- [ ] #7 Document the adoption and compatibility path, with task-level or file-level selection opt-in until parity tests establish safe defaults.
<!-- AC:END -->
