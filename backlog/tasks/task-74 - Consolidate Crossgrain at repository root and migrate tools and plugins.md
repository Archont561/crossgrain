---
id: TASK-74
title: Consolidate Crossgrain at repository root and migrate tools and plugins
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T12:00:00Z'
labels: []
dependencies:
  - TASK-70
  - TASK-73
  - TASK-72
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/docs/doc-32 - Repository tools workflow and plugin feasibility review.md
  - backlog/docs/doc-33 - Lua workflow steps and tools replacement feasibility.md
  - backlog/docs/doc-30 - Crossgrain capability packages and plugin architecture design.md
type: task
ordinal: 74000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Make the repository's Crossgrain implementation self-contained at the repository root. Migrate the behavior currently owned by `tools/` and optional plugin packages into Crossgrain tasks, workflow steps, and built-in local-development capabilities; remove the plugin loader and `packages/crossgrain` layout after parity is established. Keep hosted GitHub workflow files as thin Pixi callers of Crossgrain commands and preserve native Crossgrain local hooks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Relocate the Crossgrain Python project from `packages/crossgrain` to the repository root while preserving the `crossgrain` import, distribution/CLI identity, supported APIs, task behavior, and clean package builds.
- [x] #2 Inventory and migrate every supported `tools/` and plugin-owned command/caller to a Crossgrain-owned task, workflow step, or focused core CLI capability with command-by-command parity evidence; preserve exact Git index, commit-message, changed-file, release, artifact, and error semantics.
- [x] #3 Remove plugin discovery/configuration/APIs and plugin packages only after their user-facing behavior has a Crossgrain-owned replacement and tests; no optional plugin dependency or second extension loader remains.
- [x] #4 Reduce `.github/workflows/*` to runner setup, permissions/context, and `pixi run ... crossgrain ...` invocations; preserve hosted platform responsibilities and ensure Crossgrain checks still run all task prerequisites.
- [x] #5 Remove `tools/`, `packages/crossgrain`, and obsolete imports/configuration only after all direct callers, scripts, tests, docs, hooks, CI/release workflows, and package builds pass parity gates; no caller silently disappears.
- [x] #6 Keep the complete local hook set owned by Crossgrain (no Lefthook), installed only through explicit Crossgrain lifecycle commands; CI remains independent of local hook installation.
- [x] #7 Final repository checks validate all relevant TOML, workflow YAML, Lua, shell, and task references. All complex local orchestration lives in Crossgrain; user-shareable extensions are copyable workflow presets, not plugins.
<!-- AC:END -->

## Implementation Notes

- The user's latest target supersedes the earlier staged assumption that `tools/`, plugins, and the package path remain long-term.
- Preserve existing public command behavior through parity-tested migration or explicit deprecation; do not delete an entry point simply because a workflow can invoke a replacement.
- GitHub-hosted credentials, permissions, runner setup, and artifact protocols remain host responsibilities; Crossgrain supplies the commands and local workflow graph.
- `tools/`, plugin packages, and the former `packages/crossgrain` directory have been removed after migration and parity checks. Crossgrain, its tests, features, scripts, benchmarks, and Python packaging metadata now live at the repository root; do not reintroduce a nested Crossgrain package.

## Completion Evidence

Initial dogfood baseline (2026-12-13):

- `pixi run --locked crossgrain plan check` showed the live DAG still includes `crossgrain-github:check-boundaries`, `crossgrain-github:test`, and `tools/`-backed repository commands; project tests and manifests still assume `packages/crossgrain`.
- Ran the complete `crossgrain check` against this repository after installing the locked docs environment. It passed: repository policy (118 tests), Crossgrain core (520 passed, 3 skipped), GitHub capability (19 passed), and the full configured check DAG.
- Dogfooding exposed generated Isolock cache content being scanned by shell/Jinja discovery. Added `.isolock` and other generated caches to the discovery exclusions; targeted shell/Jinja tests pass.
- This is only a passing baseline and discovery fix. It does not establish command-by-command migration parity; `tools/`, `packages/crossgrain`, and the GitHub capability remain in place. Do not remove them until the remaining TASK-72/TASK-73 gates and this task's migration/rollback criteria are satisfied.

## Migration checkpoint (2026-12-13)

- Repository automation implementations live in `packages/crossgrain/src/crossgrain/repository/` and are registered as built-in `crossgrain` commands. Repository task callers continue to use Crossgrain's core commands; `tools/` and its compatibility entry point have now been removed.
- The command surface migrated from the legacy app is covered by Crossgrain CLI tests for `restore-isolock-profiles`, `release-notes`, `backlog-config-check`, `tox-config-check`, `lint-repo`, `commit-message`, `lint-changed`, `lint-staged`, `check-links`, `lint-jinja`, `json-schema-check`, and `release-ci`. The former tools tests were moved into Crossgrain and passed before their duplicate directory was deleted. Git-index, commit-message, changed-file, release artifact and error-path tests remain in the Crossgrain test tree.
- Added the manual `.crossgrain/workflows/repository-check.yaml`, which calls the existing root `check` task through Crossgrain's workflow runtime. Its plan matches direct `check`; both `crossgrain workflow plan repository-check` and `crossgrain --dry-run workflow run repository-check` passed. The established CI/release local workflow definitions remain in place and hosted GitHub responsibilities stay hosted.
- `.alint.yml` now rejects a root `tools/` directory. Final-state validation passed: `PATH="$PWD/.isolock/bin:$PATH" ./.isolock/bin/pixi run --locked crossgrain run check` completed successfully with policy 114 tests, Crossgrain core 530 passed/3 skipped, GitHub capability 19 tests, and all configured schema, lint, workflow, docs, and configuration checks. After removal, `PATH="$PWD/.isolock/bin:$PATH" ./.isolock/bin/pixi run --locked -e release crossgrain run crossgrain:build` also passed (530 passed, 3 skipped; wheel and sdist built).
- Root project relocation is now complete. The former GitHub capability package's template generator was moved into `crossgrain.services.github_templates`, packaged templates now live in core, and `crossgrain github template` plus `crossgrain generate github-templates` are built-in commands. The root `generate-github-templates` task and `.crossgrain/workflows/github-contribution-templates.yaml` provide the replacement task/workflow path; the workflow stays manual. Focused parity tests passed for service and CLI behavior (16 tests). The plugin activation model, dynamic entry-point loader, public plugin API, workflow plugin-action support, plugin dependencies, and `packages/crossgrain-github` were removed; hosted GitHub credentials, permissions, runners, and artifact protocols remain owned by hosted workflows. The final full test suite passed (526 passed, 3 skipped), repo policy/schema checks passed, the complete `crossgrain run check` passed, and the migrated Crossgrain package built successfully as a wheel and sdist. `crossgrain workflow plan github-contribution-templates` and its dry-run both selected only the replacement generation task.

## Final root-layout validation (2026-12-13)

- Relocated Crossgrain source, tests, feature specifications, scripts, benchmarks, and packaging metadata to the repository root. Moved the distribution-facing README and project guidance to `docs/crossgrain/`; removed the obsolete `packages/crossgrain` directory and updated root project task paths, repository policy rules, schemas, docs, and package configuration. Generic multi-project examples that use `packages/*` remain intentionally unchanged.
- Updated the editable local PyPI path in `pixi.lock` to `.`. `PATH="$PWD/.isolock/bin:$PATH" pixi lock --check` passed without network solving.
- `crossgrain validate` reported `Valid: 2 projects, 47 tasks`. The full `crossgrain run check` completed successfully: repository policy tests (113 passed), Crossgrain tests (526 passed, 3 skipped), all configured schemas/lints/docs checks, and the overall check task.
- `PATH="$PWD/.isolock/bin:$PATH" pixi run --locked -e release crossgrain run crossgrain:build` completed successfully and produced `crossgrain-0.2.0.tar.gz` and `crossgrain-0.2.0-py3-none-any.whl` in the ignored release artifact directory.
