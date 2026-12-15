---
id: TASK-39
title: Introduce task key and run config value objects
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - crossgrain/src/crossgrain/domain.py
  - crossgrain/src/crossgrain/services/selectors.py
  - crossgrain/src/crossgrain/cli/tasks.py
type: task
ordinal: 39000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Task identity and execution options are currently passed as raw strings/booleans across services and CLI (`project:name` / `:name` parsing, selector strings, jobs/cache/watch/fresh/backend flags). Introduce small value objects where they reduce duplication and parameter surface without changing external CLI contracts.

Pattern fit: Value Object (`TaskKey`/`RunConfig`), Factory/Parser for task key/selector normalization.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Add a focused task-key/value object (or equivalent parser/formatter) to centralize `project:name` / root-task resolution rules used across workspace/selector/graph paths.
- [x] #2 Add a run/watch config value object for CLI-to-service execution options where it reduces long parameter lists and duplicated config plumbing.
- [x] #3 Preserve existing selector syntax, CLI flags, and runtime behavior; add/adjust tests only for touched parsing/config surfaces.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Added `TaskKey` value object in `crossgrain/src/crossgrain/domain.py` to centralize task identity formatting/parsing (`for_task`, `split`, `parse`, `resolve_dependency`) for `name` / `project:name` / `:name` forms.
- Wired `TaskKey` into `crossgrain/src/crossgrain/services/workspace.py` for task key construction and dependency resolution, and into `crossgrain/src/crossgrain/services/selectors.py` for shared selector reference splitting while preserving selector semantics (`:name` remains any-project scope).
- Added `RunOptions` in `crossgrain/src/crossgrain/services/execution.py` and `WatchOptions` in `crossgrain/src/crossgrain/services/watch.py`; CLI run/affected watch paths now build these options from resolved settings. `ExecutionService.run()`/`run()` accept `RunOptions`, and watch accepts watch config objects with compatible `fresh` handling.
- Also removed dead deprecated compat aliases encountered during this session (`_task_env` in execution, `_drain_events` in watch) and recorded watch smoke behavior in `backlog/docs/doc-27 - Watch-mode-behavior-smoke-record.md` (no malfunction observed).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented TASK-39 by introducing `TaskKey` to centralize task-key parsing/formatting and dependency-resolution rules, and by adding `RunOptions`/`WatchOptions` to reduce duplicated CLI-to-service execution/watch config plumbing. Existing selector syntax, CLI flags, and runtime behavior were preserved; tests were added/adjusted only for touched parsing/config surfaces. Verification: `ruff format`/`ruff check --select I001` on touched files, targeted pytest for domain/selectors/workspace/graph/execution/watch/CLI checks, and full `PYTHONPATH=crossgrain/src python -m pytest -q crossgrain/tests` (275 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
