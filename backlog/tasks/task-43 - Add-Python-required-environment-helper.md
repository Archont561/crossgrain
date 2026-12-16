---
id: TASK-43
title: Add Python required-environment helper
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-41
references:
  - backlog/docs/doc-23 - Generated-script-utilities-investigation.md
  - backlog/docs/doc-28 - Crossgrain-script-context-API-evolution-design.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
type: task
ordinal: 43000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Provide Python task scripts a small required-environment-variable helper aligned with the existing generated POSIX shell `cg_require_env` helper. Follow the public API placement and semantics decided in doc-28; keep access explicit and safe for standalone tests.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Implement the documented Python helper with a supplied environment mapping and deterministic behavior for missing, empty, and present values.
- [ ] #2 Raise a typed/actionable error that names the missing variable but never includes its value or dumps unrelated environment state.
- [ ] #3 Expose the helper through the appropriate public/generated Python API and align its contract with `cg_require_env` without breaking existing generated helpers.
- [ ] #4 Add unit and task-script integration tests; document standalone use and the no-secret-leak behavior.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-41's API and placement decision.
- Avoid adding broad environment enumeration or automatic secret handling.
