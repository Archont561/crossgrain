---
id: TASK-36
title: Refactor watch backend selection into strategies and adapters
status: To Do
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
- [ ] #1 Define an event-source adapter protocol (`start`/`drain`/`stop` or equivalent) and move watchdog-specific implementation out of `services/watch.py` behind that seam.
- [ ] #2 Extract poll and native/hybrid watch loops into focused strategies/runners selected by a backend factory; keep `--watch-backend` semantics (`poll|hybrid|native`) and fallback behavior.
- [ ] #3 Preserve conservative overflow/missed-event rerun behavior, bounded backoff, and CLI/watch contracts; existing watch tests remain green.
<!-- AC:END -->
