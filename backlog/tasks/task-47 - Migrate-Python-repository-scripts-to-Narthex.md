---
id: TASK-47
title: Migrate repository Python scripts to Narthex commands
status: Done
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
Replace eligible executable Python automation entrypoints from the former root `scripts/` tree with named commands and command groups in the Narthex `tools/` app. Preserve Crossgrain as the task orchestrator and keep shared helpers, tests, shell infrastructure, and non-command assets in their appropriate locations.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Migrate each eligible Python script according to the TASK-45 inventory and command map; explicitly document scripts retained as helpers, tests, shell tools, or external-tool entrypoints.
- [x] #2 Update `crossgrain.toml`, `crossgrain/crossgrain.toml`, hooks, and CI to invoke the new app commands while preserving Crossgrain task names, dependencies, inputs, outputs, and failure behavior.
- [x] #3 Keep artifact-consuming commands on the public `crossgrain.task_context` API injected through Narthex `Depends`; do not parse Crossgrain JSON environment variables ad hoc.
- [x] #4 Relocate or update tests with migrated commands and cover direct command invocation, dependency overrides, Crossgrain task integration, and declared artifact paths.
- [x] #5 Remove obsolete Python entrypoints only after all callers and task input declarations are updated; ensure caching observes the new command/helper sources.
- [x] #6 Update contributor docs, agent guidance, and repository policy to describe `tools/` as the automation app and the remaining purpose of `scripts/`.
- [x] #7 Keep `tools/` at the repository root. Do not migrate these repository-specific commands into `packages/crossgrain-*`; classify candidate reusable Crossgrain capabilities under TASK-49 instead.
<!-- AC:END -->

## Implementation Notes

- Doc-29 contains the historical script classification and current command/helper/test mapping. The former root `scripts/` directory has been removed; policy prevents its reintroduction.
- Shared logic remains under `tools/src/tools/_utils/`, tests under `tools/tests/`, and shell bootstrap infrastructure remains shell-native.
- Crossgrain remains the sole task orchestrator, and `tools/` remains physically at repository root.
