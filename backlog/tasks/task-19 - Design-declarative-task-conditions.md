---
id: TASK-19
title: Design declarative task conditions
status: To Do
assignee: []
created_date: '2026-12-10T13:10:00Z'
labels: []
dependencies: []
references:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
type: spike
ordinal: 19000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Explore optional task conditions for file existence and environment values using structured configuration. Keep these gates distinct from task input globs, selectors, cache hits and affected-task selection; do not introduce an expression language.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Specify condition scope, glob resolution, boolean composition and deterministic diagnostics without executing arbitrary evaluators.
- [ ] #2 Define evaluation timing around prerequisite execution, output discovery, environment preflight, cache, selectors and watch mode.
- [ ] #3 Define skip propagation for dependents, including missing required artifacts and side-effect safety; test fail-closed cases.
- [ ] #4 If Git-change conditions are considered, specify deleted paths, explicit base and conservative behavior when comparison is unavailable.
<!-- AC:END -->
