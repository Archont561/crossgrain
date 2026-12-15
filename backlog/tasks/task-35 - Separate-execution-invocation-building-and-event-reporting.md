---
id: TASK-35
title: Separate execution invocation building and event reporting
status: Done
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
- [x] #1 Extract task invocation/environment construction into a focused builder/helper (value object or method seam) used by execution.
- [x] #2 Introduce a structured execution event/reporting seam (typed events or reporter interface) while preserving current CLI output behavior via an adapter/renderer.
- [x] #3 Keep scheduling, cache, failure/block propagation, and runtime-env behavior unchanged; existing execution tests remain green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Added `TaskInvocation` (frozen value object) and `TaskInvocationBuilder` in `crossgrain/src/crossgrain/services/execution.py` to own command construction and task process-environment assembly (including dependency/output JSON env wiring).
- `ExecutionService` now builds invocations through `TaskInvocationBuilder` while keeping the existing `TaskCommandInvoker` process-run seam and `_task_env` method compatibility.
- Added structured execution events (`TaskEventKind`, `TaskEvent`) plus `format_task_event`, `ExecutionReporter`, `NullReporter`, and `CallbackReporter`. `ExecutionService.run(...)` accepts an optional `reporter=` and still accepts the legacy `emit=` callback, which is adapted to the same CLI text.
- Added focused tests: `crossgrain/tests/crossgrain/services/test_execution_events.py` (builder env/invocation, event formatting/adapter, reporter-driven run).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented TASK-35 by separating execution invocation construction and status reporting from the scheduler loop. Execution now builds `TaskInvocation` objects via `TaskInvocationBuilder` and emits structured `TaskEvent`s through a reporter seam, with `CallbackReporter` preserving existing CLI string output and the legacy `emit=` API. Scheduling, cache invalidation/locking, failure/block propagation, and runtime env validation behavior remained unchanged. Verification: `ruff format`/`ruff check --select F821,F822,F823,E9,I001` clean for touched files; `pytest -q crossgrain/tests` passed (257 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
