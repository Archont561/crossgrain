---
id: TASK-29
title: Implement generated script utilities
status: To Do
assignee: []
created_date: '2026-12-15T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-20 - Typed-Python-task-context-API-design.md
  - backlog/docs/doc-23 - Generated-script-utilities-investigation.md
  - backlog/tasks/task-4 - Investigate-generated-script-utilities.md
  - backlog/tasks/task-26 - Implement-typed-Python-task-context-API.md
type: task
ordinal: 29000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement explicit generation of script helper utilities as investigated in doc-23. Start with a narrow, versioned Python/POSIX helper set for reading Crossgrain task artifact metadata and common safe operations.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Add an explicit command/flow to generate versioned Python and POSIX shell helper files into a workspace-selected location with dry-run and overwrite protection.
- [ ] #2 Provide a minimal helper interface for named artifact input/output lookup, missing-name/env errors, and safe common operations (e.g. output parent creation) without shell interpolation.
- [ ] #3 Python helper delegates to or aligns with the TASK-26 task-context API/contract; shell helper supports the flat env contract without requiring JSON tooling for the minimal path.
- [ ] #4 Document explicit import/sourcing, interpreter/runtime requirements, and cache-input guidance for tasks using generated helpers.
- [ ] #5 Add tests for generation/dry-run/force behavior, helper parsing/error cases, and a task-script integration using generated helpers.
<!-- AC:END -->
