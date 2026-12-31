---
id: TASK-49
title: Design Crossgrain capability packages and plugin architecture
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-41
  - TASK-45
references:
  - backlog/docs/doc-28 - Crossgrain-script-context-API-evolution-design.md
  - backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/tasks/task-41 - Design-script-execution-context-API-evolution.md
  - backlog/tasks/task-45 - Design-Narthex-adoption-for-CLI-and-tools.md
type: spike
ordinal: 49000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design how Crossgrain's optional existing capabilities could become independently distributed `crossgrain-*` packages and opt-in plugins, while the core remains responsible for workspace/task orchestration. Reconcile this direction with Narthex without conflating a command-app framework with a plugin system. Keep the repository-local Narthex app in the root `tools/` directory; do not move it into `packages/` or treat it as an automatic plugin.<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Inventory current Crossgrain feature boundaries and dependencies; recommend what stays core versus moves, including release/version, docs generation, GitHub templates, shared template rendering, project mutation, and generated script utilities.
- [x] #2 Specify a target `packages/crossgrain` plus only justified `packages/crossgrain-*` projects, each with `pyproject.toml`, `crossgrain.toml`, `pyproject.toml` with import-linter contracts, source, tests, and independent build/test tasks; retain the root workspace coordinator.
- [x] #3 Keep the Narthex repository tools app at root `tools/`; distinguish its repository-specific lint, validation, Pixi/Isolock and CI/release commands from reusable Crossgrain capabilities.
- [x] #4 Define entry-point discovery, explicit per-repository activation, command namespaces/collision handling, plugin API compatibility, load-error behavior, and plugin configuration location. Load only enabled plugin code.
- [x] #5 Define the smallest stable public plugin context and import boundaries. Keep artifact `TaskContext` distinct from general plugin context and avoid exposing private core services as plugin API.
- [x] #6 Specify how plugins may contribute explicit task declarations to Crossgrain's existing graph without introducing a second executor; distinguish CLI commands from graph tasks.
- [x] #7 Choose a migration pilot and sequence, preserving existing CLI compatibility and separating the core path move from optional-feature extraction. Record no-go decisions where splitting creates needless package coupling.
- [x] #8 Update doc-30 with the recommendation and create implementation follow-ups only for accepted package/API boundaries.
<!-- AC:END -->

## Implementation Notes

- Design only: do not move directories, introduce entry points, or extract services in this spike.
- The package-local `crossgrain.toml` files describe monorepo project tasks; the consuming repository's plugin activation/config is a separate decision.
- The root `tools/` location is an explicit constraint. `crossgrain-tools` may remain a distribution/app under that directory without becoming a `packages/crossgrain-*` plugin.
- Release models are currently embedded in core models; docs and GitHub-template services share a renderer; script utilities depend on the artifact context contract. Treat these as migration seams, not trivial file moves.
- The recommendations and migration sequence are recorded in doc-30. No implementation follow-ups were created because these proposed boundaries have not yet been approved; this spike made no code or package changes.
- TASK-41 and TASK-45 are complete; doc-30 is reconciled with their decisions: artifact `TaskContext` stays narrow, Narthex remains an app framework rather than a plugin loader, and root `tools/` stays in place. The package/plugin recommendations remain design-only pending approval; no implementation follow-ups were created.
