---
id: TASK-31
title: Prototype hybrid watch policy guarding
status: To Do
assignee: []
created_date: '2026-12-15T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-6 - Crossgrain-roadmap-and-integration-boundaries.md
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/doc-25 - Real-time-repository-policy-guarding-investigation.md
  - backlog/tasks/task-7 - Explore-real-time-repository-policy-guarding.md
type: task
ordinal: 31000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prototype an optional hybrid (native events + polling fallback) watch mode for fast policy/check feedback, as investigated in doc-25. Crossgrain orchestrates watch/rerun; alint and external checkers remain policy owners.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Add an explicit opt-in watch backend/mode that supports hybrid native-event watching with polling reconciliation/fallback.
- [ ] #2 Normalize change events (create/modify/delete/rename/overflow) and coalesce bursts; overflow or watcher loss triggers conservative rerun, not a silent pass.
- [ ] #3 Keep policy ownership in configured tasks/checkers; watcher routes/selects tasks only and does not embed policy semantics.
- [ ] #4 Handle reload/backend failures with clear warnings, bounded backoff/CPU, and no false "policy passed" claim after missed events.
- [ ] #5 Add tests/bench notes for event coalescing, overflow fallback, polling parity, and portability constraints (Linux/macOS/Windows where available).
<!-- AC:END -->
