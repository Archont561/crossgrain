---
id: TASK-41
title: Design script execution context API evolution
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - backlog/docs/doc-20 - Typed-Python-task-context-API-design.md
  - backlog/docs/doc-23 - Generated-script-utilities-investigation.md
  - backlog/docs/doc-28 - Crossgrain-script-context-API-evolution-design.md
  - backlog/tasks/task-26 - Implement-typed-Python-task-context-API.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
type: spike
ordinal: 41000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design the next increment of Crossgrain's script-facing API without changing its ordinary-command orchestration model. Focus on a backward-compatible task identity/context contract, Python environment requirements helper parity with the existing shell helper, and whether a cross-language logging convention is practical.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Specify task identity and path fields useful to task scripts, including workspace-root and project-scoped tasks, and choose a backward-compatible transport usable from Python and POSIX shell.
- [ ] #2 Define a Python `require_env`-style API with a supplied test environment and diagnostics that never reveal environment values; decide public module/helper placement and generated-helper versioning.
- [ ] #3 Specify API placement, compatibility, absent/malformed-context behavior, security boundaries, and migration/documentation requirements in doc-28.
- [ ] #4 Keep subprocess wrappers and in-memory task-output transport out of scope; declared files remain the task-to-task boundary.
- [ ] #5 Leave cross-language logging behavior to TASK-44; record any relevant context-identity constraints without committing to a logger.
<!-- AC:END -->

## Implementation Notes

- Existing behavior and artifacts: TASK-26 and TASK-29.
- The design should be additive; do not alter `CROSSGRAIN_INPUTS_JSON`, `CROSSGRAIN_OUTPUTS_JSON`, or the established flat artifact variables.
