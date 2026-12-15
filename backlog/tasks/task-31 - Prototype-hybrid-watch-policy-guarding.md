---
id: TASK-31
title: Prototype hybrid watch policy guarding
status: Done
assignee: []
created_date: '2026-12-15T00:00:00Z'
updated_date: '2026-12-15T00:00:00Z'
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
- [x] #1 Add an explicit opt-in watch backend/mode that supports hybrid native-event watching with polling reconciliation/fallback.
- [x] #2 Normalize change events (create/modify/delete/rename/overflow) and coalesce bursts; overflow or watcher loss triggers conservative rerun, not a silent pass.
- [x] #3 Keep policy ownership in configured tasks/checkers; watcher routes/selects tasks only and does not embed policy semantics.
- [x] #4 Handle reload/backend failures with clear warnings, bounded backoff/CPU, and no false "policy passed" claim after missed events.
- [x] #5 Add tests/bench notes for event coalescing, overflow fallback, polling parity, and portability constraints (Linux/macOS/Windows where available).
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Prototyped an opt-in watch backend mode (`--watch-backend poll|hybrid|native`,
`CROSSGRAIN_WATCH_BACKEND`, manifest `settings.watch_backend`; default `poll`).
`poll` keeps the existing snapshot-diff loop. `hybrid` uses a native event source
when available plus periodic polling reconciliation/fallback; `native` uses native
events and still falls back to polling with a warning when unavailable.

Added normalized watch events (`created/modified/deleted/renamed/overflow`) and
burst coalescing in `services/watch.py`. Overflow or event-source drain failures
are treated as conservative reruns (never a silent pass). The watcher only
observes/coalesces and reruns the selected task scope via the existing
planning/fingerprint path; no policy semantics are embedded in watcher code.

Failure handling includes warnings, bounded backoff on reload/watch errors, and
best-effort event-source stop. Tests cover event normalization/coalescing,
overflow conservative rerun, native-backend-unavailable fallback to polling,
polling parity, and the existing CLI watch integration; bench/portability notes
are recorded in `crossgrain/tests/crossgrain/services/test_watch.py`.
<!-- SECTION:FINAL_SUMMARY:END -->
