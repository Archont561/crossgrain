---
id: TASK-57
title: Reconcile workflow context and condition semantics
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-18
  - TASK-19
  - TASK-56
references:
  - backlog/milestones/milestone-2 - Workflow-core-design.md
  - backlog/tasks/task-55 - Reconcile-native-workflow-trigger-and-context-designs.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md
  - backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md
  - backlog/docs/doc-14 - Declarative-task-conditions-design.md
type: spike
ordinal: 57000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Define how workflow inputs and steps consume file/change contexts and structured conditions without weakening existing task, argv, incremental, or cache contracts. This is a focused design task; it does not implement context execution or add a condition language.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Preserve the distinctions among `task.inputs`, `affected_tasks`, `affected_files`, `git-base`, `git-merge-base`, `git-index`, `working-tree`, and `explicit` contexts, including source/content provenance and unavailable-data behavior.
- [x] #2 Define workflow binding syntax and safe argv representation, empty-list policy, deleted/renamed path handling, workspace containment, snapshot isolation, and context-specific cache identity.
- [x] #3 Keep doc-14's structured conditions normative; explicitly reject `simpleeval`/arbitrary expression evaluation and define any workflow-condition boundary, typing, validation, timing, and skip/block behavior.
- [x] #4 Record adversarial and regression scenarios for partial staging, dirty checkouts, missing Git objects, unusual paths, empty deltas, cache separation, and condition timing.
- [x] #5 Update doc-31 and cross-reference docs 12–14; do not change existing task behavior or implementation scope in this design task.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-56 for the workflow input/job/step vocabulary and on TASK-18/doc-13 plus TASK-19/doc-14 for existing semantics.
- Exact `git-index` execution remains gated on staged snapshot isolation. Never substitute worktree bytes or cache identity for index content.

## Completion Evidence

- Reconciled doc-31 with docs 12–14: explicit source/content semantics, safe typed bindings, empty-list policy, deletion/rename handling, workspace containment, exact index-snapshot requirements, and context-specific cache identity.
- Kept doc-14 task-local structured conditions normative; workflow v1 adds no job/step expression language, and preserves post-prerequisite/pre-cache evaluation plus skipped/blocked propagation.
- Added adversarial/regression scenarios for partial staging, dirty checkouts, missing Git objects/index snapshots, unusual paths, empty deltas, context cache separation, and condition timing.
- Validation: Vale, Markdown lint, offline local-link checking, YAML front matter parsing, and `git diff --check` passed.
- Design-only: no existing task behavior or implementation scope changed; maintainer disposition remains gated by TASK-55.
