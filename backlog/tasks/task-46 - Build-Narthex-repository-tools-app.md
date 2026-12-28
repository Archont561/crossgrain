---
id: TASK-46
title: Build Narthex repository-tools app
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-45
references:
  - backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md
  - backlog/tasks/task-26 - Implement-typed-Python-task-context-API.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
  - backlog/tasks/task-45 - Design-Narthex-adoption-for-CLI-and-tools.md
  - backlog/decisions/decision-9 - Give-repository-tools-a-distinct-entrypoint.md
type: task
ordinal: 46000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Create the repository-local Narthex app selected by TASK-45 under `tools/`, with a distinct `crossgrain-tools` executable. Establish the runtime/developer dependency split and migrate one representative artifact-aware Python automation command as a vertical-slice pilot. Inject Crossgrain's existing `TaskContext` through Narthex `Depends` only for commands that consume declared artifacts.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Add the `tools/` package/app and a uniquely named `crossgrain-tools` entrypoint that runs in the locked Pixi developer/CI environments; keep Narthex developer commands distinct.
- [x] #2 Add Narthex runtime and `narthex-tools` development dependencies in the locations selected by TASK-45; avoid adding developer tooling to Crossgrain's published runtime unless separately justified.
- [x] #3 Implement one representative command end to end through a Crossgrain task, retaining documented task behavior, arguments, exit codes, and output contract.
- [x] #4 For an artifact-aware command, inject `TaskContext.from_env()` using Narthex `Depends`; test dependency overrides and real executor-provided artifact metadata. Commands not requiring artifacts remain usable without task context.
- [x] #5 Revise the `no-root-tools-directory` alint rule and its regression test intentionally; update affected task inputs, CI, tests, and docs for the pilot.
- [x] #6 Keep shared logic in importable helper/service modules, not command handlers; preserve environment trust boundaries and do not expose secret values.
- [x] #7 Keep the app physically under the repository-root `tools/` directory. Do not move it into `packages/` or couple its Narthex commands to the future Crossgrain plugin loader.
<!-- AC:END -->

## Implementation Notes

- The artifact-aware `release-notes` command is the vertical-slice pilot; its Narthex `Depends` provider consumes the public `TaskContext` contract.
- The console entrypoint is `crossgrain-tools`; Crossgrain task declarations retain `python -m tools` to use the active task environment's interpreter.
- Narthex's developer CLI remains separate, and repository `tools/` remains at the root independently from TASK-49's capability-package design.
