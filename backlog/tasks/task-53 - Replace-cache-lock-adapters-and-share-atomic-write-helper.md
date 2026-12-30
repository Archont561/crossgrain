---
id: TASK-53
title: Replace cache lock adapters and share atomic-write helper
status: Done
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
- [x] #1 Record the chosen `filelock` version range against supported Python/platforms and the current lockfile; do not copy a proposal constraint that conflicts with the resolved package version.
- [x] #2 Replace platform-specific lock adapters only if timeout, release-on-exception, process contention, and cross-platform behavior remain equivalent; preserve test seams for injected locks where useful.
- [x] #3 Consolidate cache and project-mutation atomic writes behind one helper with the current safety/replace semantics; keep generation safety planning separate.
- [x] #4 Retain or strengthen tests for concurrent processes, lock timeout, exceptional exits, interrupted/failed writes, and existing cache fingerprint behavior.
- [x] #5 Update direct dependency and lock metadata, then run cache, project-mutation, integration, and supported-platform checks; document any platform not exercised.
<!-- AC:END -->

## Implementation Notes

- The package requires Python `>=3.11`; `filelock>=4.4.2,<5` is the selected compatible range. The previous lock resolved 4.4.2, and its API was checked directly; the current `pixi.lock` resolves the direct PyPI dependency to 4.7.0. Both are compatible with the project's Python floor. `filelock` 4.x supports the project's Linux, macOS, and Windows targets. The new direct dependency is locked independently rather than forcing the old shared conda version.
- Linux/Python 3.13 was exercised, including subprocess contention, timeout, and exceptional release. macOS and Windows were not available in this environment and remain unexercised.
- Cache and project mutations now share `services.atomic_write.atomic_write_bytes`; cache fingerprint commit checks, project no-clobber creation, mode preservation, same-directory temporary writes, fsync, replacement, and cleanup remain covered.
- Dependency ownership and general dependency auditing are tracked by TASK-52.
- No cache keys, cache formats, or generation/project mutation policy were changed.
- Preserve the explicit cache-correctness requirements in TASK-8.
