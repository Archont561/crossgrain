---
id: TASK-50
title: Move Crossgrain core into packages and scaffold the GitHub capability
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-49
references:
  - backlog/decisions/decision-11 - Stage-core-package-move-and-github-capability-scaffold.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/decisions/decision-10 - Use-Narthex-at-Crossgrain-application-boundaries.md
type: task
ordinal: 50000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Begin the approved staged package migration: move the existing `crossgrain` Python project to `packages/crossgrain`, create a minimal independently buildable `crossgrain-github` Python project scaffold, and wire both package projects into the root Crossgrain workspace. Keep root `tools/` unchanged and preserve the `crossgrain` import/distribution/CLI identities. This task establishes package layout and workspace metadata; it does not yet extract GitHub-template behavior or enable plugin discovery.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Move the core project under `packages/crossgrain` without changing its Python import package, distribution name, or CLI command.
- [x] #2 Create a buildable `packages/crossgrain-github` scaffold with its own Python metadata, Crossgrain project manifest, import boundary config, source package, tests, and README.
- [x] #3 Configure the root workspace and repository tasks to discover, check, and test the package projects; keep `tools/` at the root.
- [x] #4 Update development, CI, release, coverage, policy, and documentation paths for the new core location; keep generated task-helper paths such as `scripts/crossgrain/` unchanged.
- [x] #5 Verify workspace validation, package metadata/builds, boundary checks, targeted tests, and repository path-policy tests; record any unavailable checks.
<!-- AC:END -->

## Implementation Notes

- Follow TASK-49's staged sequence: core relocation first, GitHub templates as the first capability candidate, docs evaluated later, and release/versioning last.
- Do not create placeholder docs/release/template-rendering distributions. The GitHub scaffold is the only initial capability project.
- The GitHub project remains a scaffold until the immutable public context and plugin API compatibility/lifecycle contract are implemented in a follow-up task.
- The Narthex repository tools app remains in root `tools/` and is not a Crossgrain plugin.
- Verification recorded: workspace validation found 3 projects and 50 tasks; both distributions built; both import-boundary contracts passed; targeted core/release tests passed (79 passed) and GitHub scaffold tests passed (1 passed); repository policy tests passed (115 passed, with two tests requiring unavailable external scanners deselected); `alint check`, JSON Schema checks, metadata validation, Ruff error checks, and format checks passed. Pixi is unavailable, so `pixi.lock` was path-updated but could not be checked/regenerated with `pixi lock --check`. The full suite also has environment-only failures where required command-line linters/hooks are absent.
