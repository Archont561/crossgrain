---
id: TASK-18
title: Design incremental file-scoped task execution
status: To Do
assignee: []
created_date: '2026-12-10T13:10:00Z'
labels: []
dependencies:
  - TASK-17
references:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - >-
    backlog/tasks/task-8 -
    Strengthen-cache-correctness-and-concurrency-guarantees.md
type: spike
ordinal: 18000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Explore opt-in per-file runs and passing changed files to external tools. Keep Git affected selection distinct from local last-success baselines and ordinary full runs; correctness comes before skipping work.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Specify first-run and no-baseline full runs, file fingerprints, atomic last-success updates, concurrent runs, failure and changes during execution.
- [ ] #2 Define Git base, staged index and working-tree contexts separately, with conservative full-run or explicit failure when comparisons are unavailable.
- [ ] #3 Handle added, modified, deleted and renamed paths; include global dependencies that trigger full runs and define behavior for config changes and empty matches.
- [ ] #4 Define safe cleanup of deleted outputs and when cross-file tasks must run in full; ensure watch and --fresh semantics are explicit.
- [ ] #5 Prototype tests for Ruff-style per-file linting, untracked files, failures, unusual paths and invalid state without changing existing task semantics.
<!-- AC:END -->
