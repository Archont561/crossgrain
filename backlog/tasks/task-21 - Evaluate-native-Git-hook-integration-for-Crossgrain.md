---
id: TASK-21
title: Evaluate native Git hook integration for Crossgrain
status: To Do
assignee: []
created_date: '2026-12-10T13:27:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-9 - Native-Git-hook-integration-proposal.md
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/tasks/task-17 - Design-safe-task-argv-and-placeholders.md
  - backlog/tasks/task-18 - Design-incremental-file-scoped-task-execution.md
type: spike
ordinal: 21000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate whether an explicitly enabled Crossgrain integration could register and dispatch existing Crossgrain tasks as Git hooks, including the costs and tradeoffs of replacing Lefthook. This is a design investigation, not approval to install hooks or remove the existing integration.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design explicit hook registration, preview, install, status, update and uninstall behavior; never install automatically or overwrite existing hooks without consent.
- [ ] #2 Investigate Git hook paths, worktrees, shared repositories, existing managers, executable dispatchers, interrupted writes and safe rollback on supported platforms.
- [ ] #3 Specify safe preservation of Git arguments, environment and standard input, including commit messages and multiple pre-push ref records, and reliable failure and cancellation handling.
- [ ] #4 Specify staged-index content isolation, added, modified, deleted and renamed paths, unusual filenames, safe argument handling and partial staging without relying on unsafe shell interpolation.
- [ ] #5 Preserve Crossgrain task graph, environment guard, skip and cache semantics; define hook ordering, parallelism, recursion prevention and tool availability without implicitly installing tools or activating Pixi.
- [ ] #6 Plan CI migration and evaluate existing staged lint, secret scanning, commit message checks and non-slow pre-push tests; keep Lefthook until a migration is explicitly approved and verified.
- [ ] #7 Test positive, negative and compatibility scenarios in disposable Git repositories, including worktrees, existing hooks and both Windows and Unix systems; document hook bypass and security limitations.
<!-- AC:END -->
