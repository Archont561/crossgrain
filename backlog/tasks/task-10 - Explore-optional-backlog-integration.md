---
id: TASK-10
title: Explore optional backlog integration
status: Done
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-14T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-6 - Crossgrain-roadmap-and-integration-boundaries.md
  - backlog/docs/doc-26 - Optional-backlog-integration-investigation.md
type: spike
ordinal: 10000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Explore whether a separate adapter or script can link backlog items to projects and orchestrate checks without making Crossgrain own the backlog.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Document ownership, storage and any synchronization or authentication boundaries.
- [x] #2 Keep the integration optional and avoid introducing backlog items as implicit task dependencies.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-26 - Optional-backlog-integration-investigation.md`
defining an optional, adapter-based backlog integration model. The doc assigns
ownership (Crossgrain owns orchestration/graph; Backlog.md owns planning
records), limits storage to local filesystem reads, requires no auth/network for
the local mode, and keeps any hosted sync out of core scope. Integration is
explicit (separate script/adapter mapping backlog item -> Crossgrain selector),
with no backlog fields in `crossgrain.toml` and no implicit backlog-task
dependencies. Investigation only; no runtime implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
