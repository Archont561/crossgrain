---
id: TASK-33
title: Add composition root for service wiring
status: To Do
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
- [ ] #1 Add a small composition root/factory that builds shared workspace-scoped services (graph/selector/planning at minimum) once per loaded workspace.
- [ ] #2 Update CLI command wiring (and watch where applicable) to use the composition root instead of repeated inline service construction.
- [ ] #3 Preserve existing CLI behavior/output and tests; add focused tests only if the new seam changes executable behavior.
<!-- AC:END -->
