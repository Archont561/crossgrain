---
id: TASK-30
title: Implement static import boundary checks
status: To Do
assignee: []
created_date: '2026-12-15T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-6 - Crossgrain-roadmap-and-integration-boundaries.md
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/doc-24 - Static-cross-language-import-boundary-checks-design.md
  - backlog/tasks/task-6 - Design-static-cross-language-import-boundary-checks.md
type: task
ordinal: 30000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement a narrow first version of static cross-language import boundary checks as designed in doc-24. Keep policy/check semantics in alint/external checkers and use Crossgrain for orchestration and reporting.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Implement a static (non-runtime) import-boundary check for an initial supported language/form set (at least Python static imports), with explicit unsupported-form behavior.
- [ ] #2 Define and validate rule configuration for source/target scopes, covered languages/forms, and rule identity/messages; do not treat dynamic/computed imports as static matches.
- [ ] #3 Integrate execution through Crossgrain task/check orchestration and produce actionable findings (file, line, import, rule, scope) compatible with existing policy reporting.
- [ ] #4 Handle unknown/unresolvable imports with explicit configured behavior (ignore/warn/fail) and clear diagnostics.
- [ ] #5 Add fixture-based tests for allowed/denied imports, dynamic-import exclusion, scope resolution, and Crossgrain-run reporting.
<!-- AC:END -->
