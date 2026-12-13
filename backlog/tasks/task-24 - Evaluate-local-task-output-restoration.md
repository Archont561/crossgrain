---
id: TASK-24
title: Evaluate local task output restoration
status: To Do
assignee: []
created_date: '2026-12-08T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/explanation/caching.mdx
  - backlog/tasks/task-8 - Strengthen-cache-correctness-and-concurrency-guarantees.md
type: spike
ordinal: 24000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate whether restoring declared task outputs from the local Crossgrain cache provides useful build and check speedups. Current cache behavior validates output fingerprints but does not restore missing outputs. Design local restoration and its safety contract before considering remote caching. This task does not authorize implementation or a cache format change by itself.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Measure representative tasks with declared outputs and compare recomputation cost against local snapshot/restore cost, including cold and warm runs.
- [ ] #2 Specify archive or snapshot format, content integrity, cache-key compatibility/versioning, and behavior for missing, corrupt, partial, or stale entries.
- [ ] #3 Define safe workspace-relative output boundaries, symlink and special-file handling, path traversal rejection, permissions, and platform-specific behavior; restoration must not write outside the workspace.
- [ ] #4 Define atomic restore semantics, interruption recovery, overlapping output ownership, concurrent tasks/processes, and interactions with existing per-task cache locks.
- [ ] #5 Specify behavior for user-modified outputs, deleted outputs, undeclared side effects, task failures, `--fresh`, `--no-cache`, and output verification after restoration.
- [ ] #6 Prototype in disposable workspaces and test correctness, corruption, unusual paths, concurrent access, interruption, and comparison with a fresh full execution.
- [ ] #7 Recommend whether to implement, with quantified benefit and explicit non-goals; keep remote cache storage, distributed coordination, and signing out of scope unless a separate decision approves them.
<!-- AC:END -->
