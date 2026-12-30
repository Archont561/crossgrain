---
id: TASK-51
title: Implement the Crossgrain plugin contract and GitHub capability pilot
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-50
references:
  - backlog/milestones/milestone-1 - Plugin-foundation.md
  - backlog/decisions/decision-11 - Stage-core-package-move-and-github-capability-scaffold.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/decisions/decision-10 - Use-Narthex-at-Crossgrain-application-boundaries.md
type: task
ordinal: 51000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Turn the `crossgrain-github` scaffold into the first opt-in capability plugin after establishing the public extension contract. Resolve the review findings before extraction: make the plugin context and settings genuinely immutable, and define host/plugin API compatibility and lifecycle behavior. Keep Narthex as the CLI framework rather than a plugin loader, retain Crossgrain as the only task orchestrator, and preserve current GitHub-template safety behavior and command compatibility.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define and test host/plugin API version negotiation, deterministic entry-point identity, duplicate IDs, missing/broken enabled plugins, command namespace collisions, and disabled-plugin no-import behavior.
- [x] #2 Provide an immutable public plugin context and immutable per-plugin settings; expose only documented read-only workspace snapshots and narrow registration APIs, not mutable `WorkspaceView` dictionaries/entities or private core services.
- [x] #3 Read enabled plugin IDs and plugin-owned settings from the consuming workspace's root `crossgrain.toml`; validate plugin settings only when enabled and keep package-local manifests distinct from consumer activation configuration.
- [x] #4 Integrate plugin command groups through the supported Narthex public API without exposing Crossgrain's private Narthex app object or importing plugin modules that are not enabled.
- [x] #5 Extract GitHub contribution-template commands, service, and resources into `packages/crossgrain-github`; import only stable public core facilities and preserve allowlisted destinations, preview/dry-run, overwrite protection, and atomic/safe writes.
- [x] #6 Preserve existing command behavior with explicit aliases and a documented compatibility/deprecation policy; prove the plugin remains optional for a core-only install.
- [x] #7 Add behavior tests for disabled, enabled, incompatible, missing, duplicate, and broken plugins plus end-to-end GitHub generation and existing core CLI behavior.
<!-- AC:END -->

## Implementation Notes

- Do not add dynamic task-graph contributions in this pilot. Commands remain distinct from graph tasks.
- Do not treat entry-point plugins or `PluginContext` as a security sandbox.
- Keep `crossgrain-tools` and the installed `crossgrain` Narthex applications distinct; do not move root `tools/`.
- Follow the migration sequence in doc-30. Documentation and release/version extraction remain later decisions.

## Completion Evidence

- Added a consuming-workspace CLI end-to-end test covering activation from root `crossgrain.toml`, namespaced commands, legacy aliases, dry-run/no-write behavior, generated allowlisted files, overwrite protection, and `--force`.
- Added coverage that disabled plugin configuration is not validated or imported and verified the core CLI remains available without activation.
- Full package tests: 329 passed, 3 skipped. Core and GitHub wheels build separately; the core wheel has no `crossgrain-github` dependency, while the GitHub wheel carries its plugin entry point and template resources.
- Core/GitHub import-boundary checks, PyProject validation, Ruff, and Markdown lint passed.
