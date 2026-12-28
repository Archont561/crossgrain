---
id: TASK-43
title: Add Python required-environment helper
status: Done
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
Closed as not needed by TASK-41. Crossgrain will not add a public Python helper for checking arbitrary environment variables: ordinary Python scripts can use standard environment access and explicit validation, Narthex app commands can use typed options/providers, and generated POSIX helpers already provide `cg_require_env`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Record the TASK-41 no-go decision in doc-28; do not add a Python API or change generated helper v1 absent a demonstrated cross-language need.
<!-- AC:END -->

## Implementation Notes

- No code was added. Keep diagnostics for any future variable checks value-free; reopen only for a concrete Python task-script use-case not served by standard environment access or Narthex providers.
