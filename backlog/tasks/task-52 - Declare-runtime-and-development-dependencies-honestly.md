---
id: TASK-52
title: Declare runtime and development dependencies honestly
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/decisions/decision-12 - Stage-workflow-proposal-and-preserve-existing-design-boundaries.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
type: task
ordinal: 52000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Make the core package's current dependency use explicit and prevent undeclared-import drift. The workflow proposal identified a real packaging risk around lazily imported YAML and optional filesystem watching; this bounded task does not implement workflows, hooks, or expression evaluation. Select dependency floors from supported Python/platform policy and current package metadata, not from unverified proposal pins.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Declare PyYAML as a direct core runtime dependency in package metadata and the conda recipe with the repository's normal major-version constraint; remove lazy-import-only assumptions where core services use it.
- [x] #2 Add a shared safe YAML loader that rejects duplicate mapping keys and preserves the literal `on` key rather than applying YAML 1.1 boolean coercion; use it consistently in GitHub-template parsing/rendering and test malformed inputs.
- [x] #3 Declare watchdog only in a `watch` extra (not the default runtime); verify native/hybrid watch still falls back clearly when the extra is absent and behaves as expected when installed.
- [x] #4 Add a development-only dependency checker and a repository task that checks package imports against declared runtime/development dependencies; scope and document any intentional exclusions.
- [x] #5 Update workspace lock/configuration and run package metadata, YAML-loader, watch fallback/native, dependency-check, and relevant core test suites on supported platforms or record unavailable coverage.
<!-- AC:END -->

## Implementation Notes

- Keep `simpleeval`, `pathspec`, and `filelock` out of scope here; their use is gated separately by the condition, trigger, and cache-lock designs.
- Do not weaken template destination allowlists, preview/dry-run behavior, or safe-write rules while changing YAML imports.
- Keep runtime dependencies in `packages/crossgrain/pyproject.toml`; developer checks belong in the repository development environment, not the installed CLI.
- The dependency audit exposed direct `pydantic` and `pydantic-settings` imports in `tools/`; those dependencies are now declared by the repository-tools app instead of being inherited accidentally from Crossgrain.

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Declared `PyYAML>=6,<7` directly in Crossgrain's package metadata and conda recipe, and added a shared safe YAML loader that rejects duplicate mapping keys and uses YAML 1.2 boolean resolution, keeping `on` as a string key. GitHub-template YAML validation now uses the strict loader; YAML imports are eager and consistent with package metadata. Added `crossgrain[watch]` with `watchdog>=4,<6`, documented how to install it, and improved the missing-extra diagnostic while preserving polling fallback. Added the dependency checker to the development policy environment and created a `dependency-check` task in the `check` graph. The audit also identified direct Pydantic imports in `tools/`; the tools app now declares those dependencies explicitly. Refreshed `pixi.lock`.

Validation: `pixi lock --check`, both affected `validate-pyproject` checks, the dependency-check task (all three projects pass), targeted YAML/template/watch tests (61 passed, 1 skipped), the full Crossgrain fast suite (308 passed, 3 skipped), and the optional-watchdog startup/stop test with watchdog 5.0.3 installed (1 passed). Linux was exercised; macOS and Windows were not available in this run.
<!-- SECTION:FINAL_SUMMARY:END -->
