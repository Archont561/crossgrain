---
id: TASK-33
title: Add composition root for service wiring
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - crossgrain/src/crossgrain/cli/common.py
  - crossgrain/src/crossgrain/services/planning.py
  - crossgrain/src/crossgrain/services/execution.py
type: task
ordinal: 33000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Introduce a small composition root/factory for building the standard service graph for a loaded workspace (e.g. an `AppContext`/factory that provides shared `GraphService`, `SelectorService`, and `PlanningService`). CLI commands and watch currently construct services ad hoc, which duplicates wiring and makes cross-cutting policy injection harder.

No DI framework; keep construction explicit and behavior-preserving.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Add a small composition root/factory that builds shared workspace-scoped services (graph/selector/planning at minimum) once per loaded workspace.
- [x] #2 Update CLI command wiring (and watch where applicable) to use the composition root instead of repeated inline service construction.
- [x] #3 Preserve existing CLI behavior/output and tests; add focused tests only if the new seam changes executable behavior.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Added `crossgrain/src/crossgrain/services/context.py` with `AppContext.for_workspace(...)` as the explicit composition root; it builds shared `GraphService`, `SelectorService`, and `PlanningService` (planning wired with the same graph/selectors) and exposes `affected()` sharing the graph.
- Extended `PlanningService` to accept an optional injected `SelectorService` (backward compatible) so the context can share one selector instance.
- Added `app_context()` in `crossgrain/src/crossgrain/cli/common.py` and switched graph/task-planning/affected CLI wiring (`cli/graph.py`, `cli/tasks.py`, `cli/impact.py`) to use the context.
- `services/impact.py` now accepts an optional graph and reuses it for affected/project-prerequisite analysis (behavior-preserving).
- `services/watch.py` now accepts an optional planning factory (`planning=`) and uses it for plan/snapshot lookups; `snapshot(...)` remains static-call compatible (added optional `planning=` keyword) to preserve existing tests/callers while allowing context injection from CLI watch.
- Added focused tests: `crossgrain/tests/crossgrain/services/test_context.py`.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented TASK-33 by adding `AppContext` as a small, explicit workspace-scoped composition root (graph/selector/planning shared; affected built from shared graph) and routing CLI graph/plan/run/affected/impact wiring through it. Watch gained an optional planning-factory seam (and `snapshot` kept static-call compatibility) so watch planning can be composed via the same context. No DI framework and no CLI behavior changes; verification: `ruff format`/`ruff check --select F821,F822,F823,E9,I001` clean for touched files, `alint check` passed (78 rules), and `pytest -q crossgrain/tests` passed (250 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
