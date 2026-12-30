---
id: TASK-52
title: Declare runtime and development dependencies honestly
status: To Do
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
- [ ] #1 Declare PyYAML as a direct core runtime dependency with the repository's normal major-version constraint; remove lazy-import-only assumptions where core services use it.
- [ ] #2 Add a shared safe YAML loader that rejects duplicate mapping keys and preserves the literal `on` key rather than applying YAML 1.1 boolean coercion; use it consistently in GitHub-template parsing/rendering and test malformed inputs.
- [ ] #3 Declare watchdog only in a `watch` extra (not the default runtime); verify native/hybrid watch still falls back clearly when the extra is absent and behaves as expected when installed.
- [ ] #4 Add deptry as a development-only tool and a repository task that checks package imports against declared runtime/development dependencies; scope and document any intentional exclusions.
- [ ] #5 Update workspace lock/configuration and run package metadata, YAML-loader, watch fallback/native, dependency-check, and relevant core test suites on supported platforms or record unavailable coverage.
<!-- AC:END -->

## Implementation Notes

- Keep `simpleeval`, `pathspec`, and `filelock` out of scope here; their use is gated separately by the condition, trigger, and cache-lock designs.
- Do not weaken template destination allowlists, preview/dry-run behavior, or safe-write rules while changing YAML imports.
- Keep runtime dependencies in `packages/crossgrain/pyproject.toml`; developer checks belong in the repository development environment, not the installed CLI.
