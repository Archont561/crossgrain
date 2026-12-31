---
id: TASK-74
title: Consolidate Crossgrain at repository root and migrate tools and plugins
status: In Progress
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
- [ ] #1 Relocate the Crossgrain Python project from `packages/crossgrain` to the repository root while preserving the `crossgrain` import, distribution/CLI identity, supported APIs, task behavior, and clean package builds.
- [ ] #2 Inventory and migrate every supported `tools/` and plugin-owned command/caller to a Crossgrain-owned task, workflow step, or focused core CLI capability with command-by-command parity evidence; preserve exact Git index, commit-message, changed-file, release, artifact, and error semantics.
- [ ] #3 Remove plugin discovery/configuration/APIs and plugin packages only after their user-facing behavior has a Crossgrain-owned replacement and tests; no optional plugin dependency or second extension loader remains.
- [ ] #4 Reduce `.github/workflows/*` to runner setup, permissions/context, and `pixi run ... crossgrain ...` invocations; preserve hosted platform responsibilities and ensure Crossgrain checks still run all task prerequisites.
- [ ] #5 Remove `tools/`, `packages/crossgrain`, and obsolete imports/configuration only after all direct callers, scripts, tests, docs, hooks, CI/release workflows, and package builds pass parity gates; no caller silently disappears.
- [ ] #6 Keep the complete local hook set owned by Crossgrain (no Lefthook), installed only through explicit Crossgrain lifecycle commands; CI remains independent of local hook installation.
- [ ] #7 Final repository checks validate all relevant TOML, workflow YAML, Lua, shell, and task references. All complex local orchestration lives in Crossgrain; user-shareable extensions are copyable workflow presets, not plugins.
<!-- AC:END -->

## Implementation Notes

- The user's latest target supersedes the earlier staged assumption that `tools/`, plugins, and the package path remain long-term.
- Preserve existing public command behavior through parity-tested migration or explicit deprecation; do not delete an entry point simply because a workflow can invoke a replacement.
- GitHub-hosted credentials, permissions, runner setup, and artifact protocols remain host responsibilities; Crossgrain supplies the commands and local workflow graph.
- `tools/` remains present until this task's migration and parity gates are completed.

## Completion Evidence

Initial dogfood baseline (2026-12-13):

- `pixi run --locked crossgrain plan check` showed the live DAG still includes `crossgrain-github:check-boundaries`, `crossgrain-github:test`, and `tools/`-backed repository commands; project tests and manifests still assume `packages/crossgrain`.
- Ran the complete `crossgrain check` against this repository after installing the locked docs environment. It passed: repository policy (118 tests), Crossgrain core (520 passed, 3 skipped), GitHub capability (19 passed), and the full configured check DAG.
- Dogfooding exposed generated Isolock cache content being scanned by shell/Jinja discovery. Added `.isolock` and other generated caches to the discovery exclusions; targeted shell/Jinja tests pass.
- This is only a passing baseline and discovery fix. It does not establish command-by-command migration parity; `tools/`, `packages/crossgrain`, and the GitHub capability remain in place. Do not remove them until the remaining TASK-72/TASK-73 gates and this task's migration/rollback criteria are satisfied.
