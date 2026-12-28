---
id: TASK-45
title: Design Narthex adoption for Crossgrain CLI and tools
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md
  - backlog/docs/doc-28 - Crossgrain-script-context-API-evolution-design.md
  - backlog/tasks/task-26 - Implement-typed-Python-task-context-API.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
  - backlog/tasks/task-41 - Design-script-execution-context-API-evolution.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/tasks/task-49 - Design-Crossgrain-capability-packages-and-plugin-architecture.md
type: spike
ordinal: 45000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate and finalize the proposed use of Narthex in two distinct places: as a possible replacement for Typer at the installed Crossgrain CLI boundary, and as a repository-local `tools/` app for developer/CI commands that gradually replaces executable Python scripts in `scripts/`. Define how the repository-tools app consumes the existing Crossgrain artifact API through Narthex `Depends` without conflating artifact context with arbitrary environment, identity, or security data.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify the Narthex runtime and `narthex-tools` package versions, Python/platform support, dependency boundaries, prototype status, and a reproducible pinning strategy.
- [x] #2 Specify separate runtime/development dependency placement and unique entrypoint names for the installed `crossgrain` CLI and repository-local `crossgrain-tools` app.
- [x] #3 Classify current `scripts/` files into executable Python commands, shared modules, tests, shell scripts, hooks, and exclusions; map eligible commands and task invocation changes.
- [x] #4 Specify a Narthex `Depends` provider for `crossgrain.task_context.TaskContext` on artifact-aware tools only; define standalone behavior and keep CI variables/secrets distinct from artifact metadata.
- [x] #5 Document root `tools/` policy changes, task input/cache updates, migration/test plan, CLI compatibility requirements, MCP safety exclusions, and a go/no-go recommendation for each of the two Narthex adoption tracks in doc-29.
- [x] #6 Record that `tools/` remains at the repository root and that Narthex app adoption is distinct from the Crossgrain capability-package/plugin design tracked by TASK-49; do not move repository tools into `packages/`.
<!-- AC:END -->

## Implementation Notes

- Design only; do not migrate scripts or replace Typer in this spike.
- The installed CLI migration and repository-tools app are separable. Either may proceed without requiring the other.
- The separate package/plugin architecture is TASK-49; this task must preserve root `tools/` and avoid treating Narthex as the Crossgrain plugin loader.
- The recommendation and current file/task migration inventory are recorded in doc-29. Both adoption tracks are GO with Narthex pinned at `0.1.0` as an Alpha prototype; keep package upgrades explicit and tested.
- No code was changed in this design spike. The dedicated `crossgrain-tools` console entrypoint remains an implementation acceptance item in TASK-46; current repository invocation is `python -m tools`.
