---
id: TASK-47
title: Migrate repository Python scripts to Narthex commands
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-46
references:
  - backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md
  - backlog/tasks/task-45 - Design-Narthex-adoption-for-CLI-and-tools.md
  - backlog/tasks/task-46 - Build-Narthex-repository-tools-app.md
type: task
ordinal: 47000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Gradually replace eligible executable Python automation entrypoints in `scripts/` with named commands and command groups in the Narthex `tools/` app. Preserve Crossgrain as the task orchestrator and retain ordinary shared helper modules, tests, shell hooks, and scripts that should not become Python app commands.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Migrate each eligible Python script according to the TASK-45 inventory and command map; explicitly document scripts retained as helpers, tests, shell tools, or external-tool entrypoints.
- [ ] #2 Update `crossgrain.toml`, `crossgrain/crossgrain.toml`, hooks, and CI to invoke the new app commands while preserving Crossgrain task names, dependencies, inputs, outputs, and failure behavior.
- [ ] #3 Keep artifact-consuming commands on the public `crossgrain.task_context` API injected through Narthex `Depends`; do not parse Crossgrain JSON environment variables ad hoc.
- [ ] #4 Relocate or update tests with migrated commands and cover direct command invocation, dependency overrides, Crossgrain task integration, and declared artifact paths.
- [ ] #5 Remove obsolete Python entrypoints only after all callers and task input declarations are updated; ensure caching observes the new command/helper sources.
- [ ] #6 Update contributor docs, agent guidance, and repository policy to describe `tools/` as the automation app and the remaining purpose of `scripts/`.
- [ ] #7 Keep `tools/` at the repository root. Do not migrate these repository-specific commands into `packages/crossgrain-*`; classify candidate reusable Crossgrain capabilities under TASK-49 instead.
<!-- AC:END -->

## Implementation Notes

- Depends on the Narthex app pilot in TASK-46.
- Do not mechanically turn every file under `scripts/` into a command. Shared `_utils` modules remain library code; tests and shell hooks remain in appropriate locations.
- Reusable Crossgrain features such as release/version and template generation are a separate package/plugin design concern (TASK-49), not a reason to move root `tools/`.
