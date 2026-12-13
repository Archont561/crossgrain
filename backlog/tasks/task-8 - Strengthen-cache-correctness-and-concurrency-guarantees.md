---
id: TASK-8
title: Strengthen cache correctness and concurrency guarantees
status: Done
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-10T18:05:00Z'
labels: []
dependencies: []
type: enhancement
ordinal: 8000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The current cache is local and non-hermetic: tools, inherited environment and network are not fully fingerprinted; cache records are not a cross-process locking protocol.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Document an explicit cache completeness contract and environment/tool inputs.
- [x] #2 Test concurrent runs, interrupted writes, stale outputs and cross-process behavior.
- [x] #3 Retain an explicit no-cache path for tasks with untracked state.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Documented the non-hermetic cache contract and cache=false escape hatch. Cacheable executions serialize per task across processes with OS-managed locks, refresh fingerprints after lock acquisition, verify inputs stayed stable, and atomically replace records. Tests cover concurrent processes, interrupted replacement, changed/missing outputs, mid-run input changes, and the no-cache path.
<!-- SECTION:FINAL_SUMMARY:END -->
