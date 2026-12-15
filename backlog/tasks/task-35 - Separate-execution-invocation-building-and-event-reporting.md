---
id: TASK-35
title: Separate execution invocation building and event reporting
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - crossgrain/src/crossgrain/services/execution.py
  - crossgrain/src/crossgrain/adapters/processes.py
type: task
ordinal: 35000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`ExecutionService` currently mixes DAG scheduling, cache protocol, task env/IO construction, process invocation, and human-readable status emission. Separate these concerns so execution can be reused by CLI/watch/API surfaces without coupling to string output.

Pattern fit: Builder/Command object for task invocation, Strategy/Adapter for process runner, Observer/Publisher (or reporter interface) for structured execution events.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Extract task invocation/environment construction into a focused builder/helper (value object or method seam) used by execution.
- [ ] #2 Introduce a structured execution event/reporting seam (typed events or reporter interface) while preserving current CLI output behavior via an adapter/renderer.
- [ ] #3 Keep scheduling, cache, failure/block propagation, and runtime-env behavior unchanged; existing execution tests remain green.
<!-- AC:END -->
