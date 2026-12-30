---
id: TASK-53
title: Replace cache lock adapters and share atomic-write helper
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-8
references:
  - backlog/decisions/decision-12 - Stage-workflow-proposal-and-preserve-existing-design-boundaries.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/tasks/task-8 - Strengthen-cache-correctness-and-concurrency-guarantees.md
type: task
ordinal: 53000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Reduce duplicated cache/mutation infrastructure while preserving the cache's existing cross-process correctness and timeout behavior. Replace the custom POSIX/Windows lock adapters with the maintained `filelock` package only after validating its supported versions and semantics; share one internal atomic-write helper between cache and project mutation code. This is infrastructure work, not approval for broader filesystem mutation or workflow features.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Record the chosen `filelock` version range against supported Python/platforms and the current lockfile; do not copy a proposal constraint that conflicts with the resolved package version.
- [ ] #2 Replace platform-specific lock adapters only if timeout, release-on-exception, process contention, and cross-platform behavior remain equivalent; preserve test seams for injected locks where useful.
- [ ] #3 Consolidate cache and project-mutation atomic writes behind one helper with the current safety/replace semantics; keep generation safety planning separate.
- [ ] #4 Retain or strengthen tests for concurrent processes, lock timeout, exceptional exits, interrupted/failed writes, and existing cache fingerprint behavior.
- [ ] #5 Update direct dependency and lock metadata, then run cache, project-mutation, integration, and supported-platform checks; document any platform not exercised.
<!-- AC:END -->

## Implementation Notes

- Dependency ownership and general dependency auditing are tracked by TASK-52.
- Do not change cache keys, cache formats, or generation/project mutation policy in this task.
- Preserve the explicit cache-correctness requirements in TASK-8.
