---
id: TASK-36
title: Refactor watch backend selection into strategies and adapters
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/docs/doc-25 - Real-time-repository-policy-guarding-investigation.md
  - backlog/tasks/task-31 - Prototype-hybrid-watch-policy-guarding.md
  - crossgrain/src/crossgrain/services/watch.py
  - crossgrain/src/crossgrain/adapters/watch_events.py
type: task
ordinal: 36000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`WatchService` currently owns poll loop, native/hybrid event loop, fallback policy, and the watchdog-backed event source implementation. Split backend selection and event-source integration so new backends can be added without growing one class.

Pattern fit: Strategy for poll/event loop backends, Adapter/Protocol for event sources, Factory for backend selection/fallback.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define an event-source adapter protocol (`start`/`drain`/`stop` or equivalent) and move watchdog-specific implementation out of `services/watch.py` behind that seam.
- [x] #2 Extract poll and native/hybrid watch loops into focused strategies/runners selected by a backend factory; keep `--watch-backend` semantics (`poll|hybrid|native`) and fallback behavior.
- [x] #3 Preserve conservative overflow/missed-event rerun behavior, bounded backoff, and CLI/watch contracts; existing watch tests remain green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Added `crossgrain/src/crossgrain/adapters/watch_events.py` with normalized watch event types (`WatchEventKind`, `WatchEvent`), the `EventSource` protocol (`start`/`drain`/`stop`), `WatchdogEventSource`, and shared drain/path helpers. This keeps watchdog-specific integration in the adapter layer.
- Refactored `crossgrain/src/crossgrain/services/watch.py` into a facade plus focused runners: `PollWatchRunner` and `EventWatchRunner` (native/hybrid) selected by `select_watch_runner(...)`.
- Preserved backend/config semantics and fallback behavior (`unknown -> poll` warning, native/hybrid source startup failure -> polling fallback with existing warning text), conservative overflow reruns, bounded backoff, and existing `WatchService`/snapshot contracts. `services.watch` re-exports the moved event symbols for compatibility.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented TASK-36 by moving watchdog event-source integration behind an adapter/protocol seam and splitting watch execution into poll and event-driven runner strategies selected by a backend factory. `WatchService` remains the stable facade used by the CLI/tests, while `services.watch` re-exports moved watch-event symbols for compatibility. Watch backend semantics (`poll|hybrid|native`), fallback warnings, overflow/conservative rerun behavior, and bounded backoff were preserved. Verification: `ruff format`/`ruff check --select F821,F822,F823,E9,I001` clean for touched files; `pytest -q crossgrain/tests` passed (257 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
