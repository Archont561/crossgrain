---
id: TASK-48
title: Pilot Narthex for the installed Crossgrain CLI
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-45
references:
  - backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md
  - backlog/tasks/task-33 - Add-composition-root-for-service-wiring.md
  - backlog/tasks/task-39 - Introduce-task-key-and-run-config-value-objects.md
  - backlog/tasks/task-45 - Design-Narthex-adoption-for-CLI-and-tools.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/tasks/task-49 - Design-Crossgrain-capability-packages-and-plugin-architecture.md
type: spike
ordinal: 48000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Pilot Narthex at the installed `crossgrain` CLI boundary with a read-only command, using Narthex dependency injection to supply Crossgrain's existing workspace-scoped context. Determine whether Narthex improves command declaration, test seams, and structured output enough to justify a broader migration and a new production runtime dependency.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Select and migrate one small read-only command (for example `validate` or `project list`) while preserving the `crossgrain` executable and public command path.
- [x] #2 Inject a Crossgrain `AppContext` or dedicated CLI context through Narthex `Depends`; test with dependency overrides rather than patching global workspace helpers.
- [x] #3 Compare help, typed arguments/options, terminal and JSON/pipe output, error translation, exit codes, shell completion, and testability against current Typer behavior.
- [x] #4 Keep Crossgrain core services independent of Narthex; translate `CrossgrainError` intentionally and ensure unexpected failures remain failures.
- [x] #5 Record dependency/runtime cost, pinned prototype-version risks, compatibility findings, and a go/no-go recommendation for broader migration in doc-29.
- [x] #6 Keep MCP disabled or expose no commands in this pilot; task execution, release/publish, and workspace-mutation commands require a separate authorization design.
- [x] #7 Keep plugin discovery and capability extraction out of this pilot; record any Narthex/plugin composition findings for TASK-49 without coupling core services to Narthex.
<!-- AC:END -->

## Implementation Notes

- Doc-29 records the GO decision, runtime trade-off, compatibility comparison, and direct Narthex implementation. Core services remain framework-independent.
- Separate from TASK-46's repository-tools app and TASK-47's script migration; Narthex app adoption is not Crossgrain plugin discovery.
- MCP remains disabled; release/publish and workspace-mutation commands are not exposed over MCP.
