---
id: TASK-18
title: Design incremental file-scoped task execution
status: Done
assignee: []
created_date: '2026-12-10T13:10:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-17
references:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - >-
    backlog/docs/doc-12 -
    Safe-task-argv-and-placeholders-design.md
  - >-
    backlog/docs/doc-13 -
    Incremental-file-scoped-task-execution-design.md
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
- [x] #1 Specify first-run and no-baseline full runs, file fingerprints, atomic last-success updates, concurrent runs, failure and changes during execution.
- [x] #2 Define Git base, staged index and working-tree contexts separately, with conservative full-run or explicit failure when comparisons are unavailable.
- [x] #3 Handle added, modified, deleted and renamed paths; include global dependencies that trigger full runs and define behavior for config changes and empty matches.
- [x] #4 Define safe cleanup of deleted outputs and when cross-file tasks must run in full; ensure watch and --fresh semantics are explicit.
- [x] #5 Prototype tests for Ruff-style per-file linting, untracked files, failures, unusual paths and invalid state without changing existing task semantics.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md` defining opt-in incremental execution contexts (git-base, git-index, working-tree, explicit), normalized change records, first-run/no-baseline full-run rules, atomic last-success baselines, concurrency/change-during-execution behavior, full-run triggers, deleted-output cleanup constraints, cross-file safety boundaries, watch/`--fresh`/baseline-reset semantics, argv integration, and a test plan including Ruff-style per-file linting. Design-only; no runtime implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
