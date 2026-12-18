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
Add a Crossgrain Python required-environment helper only if TASK-41 concludes it provides value beyond Narthex typed `Option(env=...)`/dependency providers and the existing POSIX shell `cg_require_env`. Follow the approved public API placement and keep access explicit and safe for standalone tests; close this follow-up as not needed if the existing surfaces suffice.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 If TASK-41 approves a Crossgrain helper, implement it with a supplied environment mapping and deterministic behavior for missing, empty, and present values.
- [ ] #2 Raise a typed/actionable error that names the missing variable but never includes its value or dumps unrelated environment state.
- [ ] #3 Expose it through the approved public/generated Python API and align it with `cg_require_env` without breaking existing helpers; otherwise close as not needed.
- [ ] #4 Add unit and task-script integration tests; document standalone use and the no-secret-leak behavior.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-41's API and placement decision.
- Avoid adding broad environment enumeration or automatic secret handling.
