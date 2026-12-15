---
id: TASK-34
title: Split workspace loading into builder and validators
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - crossgrain/src/crossgrain/services/workspace.py
type: task
ordinal: 34000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`Workspace.__init__` currently combines manifest loading, project discovery, task normalization/validation, output-overlap checks, dependency resolution, and graph validation. Split loading/build responsibilities from the runtime workspace data model so each step is focused and testable.

Pattern fit: Builder/Factory for workspace construction, Repository/adapter seam for manifest reads, small validator collaborators.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Extract workspace loading/build steps from `Workspace.__init__` into focused collaborators (discovery, task normalization/validation, overlap validation, dependency resolution) while keeping a stable `WorkspaceService.load()` entry point.
- [x] #2 Keep `Workspace`/`WorkspaceView` behavior and manifest validation semantics compatible (same errors for invalid workspaces where practical).
- [x] #3 Add/adjust focused tests for extracted validation/build units only where behavior surface changes; existing workspace tests remain green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Added `WorkspaceBuilder` in `crossgrain/src/crossgrain/services/workspace.py` as the explicit loader/builder. It owns manifest load, root task registration, exclude resolution, project discovery, project loading, dependency/source validation, overlap validation, project-cycle validation, and task dependency resolution.
- Extracted focused module-level validators: `validate_output_overlaps`, `validate_project_cycles`, and `resolve_and_validate_dependencies` (reusing `GraphService` via a minimal structural view for cycle/order checks).
- `Workspace.__init__` now delegates to `WorkspaceBuilder().load(root)` and preserves existing attributes/methods (`select/order/affected/ontology/effective_settings` and private validation delegate methods) for compatibility.
- `WorkspaceService.load()` and manifest helpers (`read_toml`/`validate_manifest`/`find_root`) remain stable.
- Added focused tests: `crossgrain/tests/crossgrain/services/test_workspace_builder.py`.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented TASK-34 by splitting workspace construction into `WorkspaceBuilder` plus focused validation helpers, while keeping `Workspace(root)` and `WorkspaceService.load()` behavior compatible. Workspace loading is now staged through explicit builder steps (discovery/normalization/validation) instead of a monolithic constructor body. Verification: `ruff format` and `ruff check --select F821,F822,F823,E9,I001` clean for touched files; `pytest -q crossgrain/tests` passed (253 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
