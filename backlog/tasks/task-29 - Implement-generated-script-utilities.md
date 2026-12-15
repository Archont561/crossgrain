---
id: TASK-29
title: Implement generated script utilities
status: Done
assignee: []
created_date: '2026-12-15T00:00:00Z'
updated_date: '2026-12-15T00:00:00Z'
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
- [x] #1 Add an explicit command/flow to generate versioned Python and POSIX shell helper files into a workspace-selected location with dry-run and overwrite protection.
- [x] #2 Provide a minimal helper interface for named artifact input/output lookup, missing-name/env errors, and safe common operations (e.g. output parent creation) without shell interpolation.
- [x] #3 Python helper delegates to or aligns with the TASK-26 task-context API/contract; shell helper supports the flat env contract without requiring JSON tooling for the minimal path.
- [x] #4 Document explicit import/sourcing, interpreter/runtime requirements, and cache-input guidance for tasks using generated helpers.
- [x] #5 Add tests for generation/dry-run/force behavior, helper parsing/error cases, and a task-script integration using generated helpers.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `crossgrain generate script-utils --dir <dir>` (`--lang python|shell|all`,
`--dry-run`, `--force`) to generate versioned (`crossgrain-script-utils v1`)
workspace helper files with the existing plan/diff/atomic-write/overwrite-protection
pattern. The Python helper (`task_context.py`) is a thin wrapper that delegates to
the TASK-26 `crossgrain.task_context` API and provides `load()`/path/`ensure_output_parent()`
convenience helpers. The POSIX shell helper (`task_context.sh`) resolves flat
`CROSSGRAIN_INPUT_<TOKEN>` / `CROSSGRAIN_OUTPUT_<TOKEN>` vars (no JSON tooling
required), reports missing names/env vars with available vars, and creates output
parent dirs without shell interpolation. Added service/CLI tests for
generation, dry-run/force/unchanged/symlink safety, helper parsing/error cases,
and Python/shell task-script integration; documented usage, runtime requirements,
and cache-input guidance in the docs.
<!-- SECTION:FINAL_SUMMARY:END -->
