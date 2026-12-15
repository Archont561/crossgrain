---
id: TASK-32
title: Implement optional backlog integration adapter
status: To Do
assignee: []
created_date: '2026-12-15T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-6 - Crossgrain-roadmap-and-integration-boundaries.md
  - backlog/docs/doc-26 - Optional-backlog-integration-investigation.md
  - backlog/tasks/task-10 - Explore-optional-backlog-integration.md
type: task
ordinal: 32000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement an optional external adapter/script for Backlog.md-style planning records as investigated in doc-26. The adapter may map backlog items to Crossgrain selectors/commands but must not make backlog state a core Crossgrain runtime dependency.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Provide an optional adapter/script that resolves a backlog item to an explicit Crossgrain selector/project/command mapping without modifying Crossgrain core task graph semantics.
- [ ] #2 Keep ownership boundaries clear: Backlog.md remains planning record owner; Crossgrain remains orchestration owner; no backlog fields required in `crossgrain.toml`.
- [ ] #3 Support local filesystem backlog records with no network/auth requirements; any future external mode is explicitly opt-in and keeps credentials out of Crossgrain config/lock/cache.
- [ ] #4 Fail clearly on missing/unknown backlog items or mappings; no implicit backlog-task dependencies.
- [ ] #5 Add tests for mapping resolution, missing-item errors, and core Crossgrain behavior remaining unchanged when no backlog adapter is used.
<!-- AC:END -->
