---
id: MILESTONE-6
title: Self-contained Crossgrain workflow runtime and repository consolidation
status: In Progress
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 6000
---

## Goal

Make Crossgrain the self-contained local task and workflow runtime at the repository root. Complex local workflows are declared and executed by Crossgrain; typed Lua steps provide flexible data manipulation, while literal shell steps remain explicit. GitHub-hosted workflow files are thin Pixi callers of Crossgrain. The final repository has no plugin extension system, no `tools/` application, and no `packages/crossgrain` subdirectory. The full local hook set remains Crossgrain-owned; Lefthook is not reintroduced.

This is the new target acceptance for MILESTONE-6. Previously completed milestones/tasks remain historical implementation evidence; their architecture is transitional and does not satisfy this milestone until the new consolidation criteria below pass.

## Included tasks

- [x] [TASK-65](../tasks/task-65%20-%20Add-root-check-workflow-composition-parity-pilot.md)
- [x] [TASK-66](../tasks/task-66%20-%20Add-foreground-workflow-watch.md)
- [x] [TASK-67](../tasks/task-67%20-%20Add-opt-in-Lefthook-workflow-trigger-dispatch.md)
- [x] [TASK-68](../tasks/task-68%20-%20Implement-typed-workflow-plugin-actions.md)
- [x] [TASK-69](../tasks/task-69%20-%20Implement-static-data-only-workflow-macros.md)
- [x] [TASK-70](../tasks/task-70%20-%20Prepare-tools-migration-parity-review.md)
- [x] [TASK-71](../tasks/task-71%20-%20Review-Lua-workflow-action-runtime-design.md)
- [ ] [TASK-72](../tasks/task-72%20-%20Add-copyable-workflow-presets-for-documentation.md)
- [ ] [TASK-73](../tasks/task-73%20-%20Add-Lua-data-steps-and-unified-workflow-checks.md)
- [ ] [TASK-74](../tasks/task-74%20-%20Consolidate%20Crossgrain%20at%20repository%20root%20and%20migrate%20tools%20and%20plugins.md)

TASK-65 through TASK-71 are closed historical slices. TASK-69 is closed as superseded: do not build data-only macros in addition to Lua workflow steps. TASK-72 provides copyable workflow presets. TASK-73 adds the built-in Lua data step and unified preflight/check behavior. TASK-74 migrates command ownership, removes plugins and `tools/`, and returns the Python project to the repository root after parity gates.

## Acceptance criteria

- **Self-contained core and layout:** Crossgrain source/package metadata live at the repository root, not `packages/crossgrain`. Its public import, CLI/distribution identity, commands, and task behavior remain stable through parity-tested migration. There is no plugin loader, plugin activation config, plugin package, or `tools/` application at milestone completion.
- **Complex workflows in Crossgrain:** Local orchestration is declared in Crossgrain workflow files and compiled into the one existing task DAG/executor. Each task, shell, and Lua node has static identity, provenance, ordering, dependencies, and declared data flow. There is no remote `uses`, hidden dependency, arbitrary scheduler, runtime graph mutation, or second executor.
- **Lua and shell:** Workflow Lua steps can transform declared, typed data through a narrow, documented global API (inputs, declared outputs, and structured logging). Shell remains literal and explicit. Both are statically checked by `crossgrain check`; Lua code has caller OS permissions and is not described as sandboxed. Caching stays disabled absent a complete fingerprint contract.
- **Unified check:** `crossgrain check` validates all applicable root/project TOML manifests, workflow YAML, workflow/task references, and declared Lua/shell sources before side effects. It continues to execute all prerequisite checks. Error locations and plans identify the file/node without leaking bound values.
- **Thin hosted workflows:** `.github/workflows/*` retain only platform necessities (runner setup, event context, permissions, matrices/artifact protocol as required) and invoke Crossgrain through Pixi for repository logic, e.g. `pixi run ... crossgrain check` or a named Crossgrain workflow. They do not duplicate complex local orchestration.
- **No tools/plugins with parity:** Every supported `tools/` and plugin-owned behavior has a Crossgrain-owned replacement and command-by-command parity evidence before obsolete code, packages, dependencies, and callers are removed. Exact staged-index, commit-message, changed-file, release, artifact, exit, and stdout/stderr contracts are preserved or explicitly deprecated.
- **Hooks:** The complete local hook set is owned by Crossgrain with explicit install/status/uninstall and fail-closed protocol/index behavior. Lefthook is not used. CI does not require local hook installation and invokes normal Crossgrain checks with dependencies.
- **Copyable presets:** Additional behavior is shared as ordinary workflow YAML users can copy, version, and adapt. No plugin activation or remote workflow import is required; copying a preset never enables or executes it implicitly.
- **Safe release gate:** No code path, package, directory, or caller is removed until parity and rollback evidence passes. Preserve hosted credentials, OIDC, permissions, and publication authority at the GitHub platform boundary.

## Current state and migration boundary

The repository remains transitional because Crossgrain still lives under `packages/crossgrain` and copyable preset packaging is incomplete. TASK-74 has removed `tools/`, the plugin loader/APIs, workflow plugin actions, and `packages/crossgrain-github` after moving the GitHub template functionality into Crossgrain core. The two documentation workflows remain manual, task-backed pilots rather than a packaged preset-copy feature. The user explicitly confirmed Crossgrain hooks only (no Lefthook).

## Progress evidence

TASK-65 established deterministic root-check plan/dry-run and direct-task parity. TASK-66 added foreground watch through the existing WatchService. TASK-67 completed native Crossgrain hook ownership with protocol/index safety, and CI runs ordinary checks without installing hooks. TASK-68 implemented typed plugin actions in the transitional architecture; those APIs are not the final direction. TASK-70 recorded tools ownership and parity requirements without changing callers. TASK-71 completed the design-only Lua/tools review. TASK-69 was closed as superseded by the user's Lua direction.

The first manual project/workspace documentation workflows are `.crossgrain/workflows/generate-project-docs.yaml` and `generate-workspace-docs.yaml`; their non-cacheable task wrappers plan in the existing DAG and avoid forced overwrites. TASK-72 now captures copyable preset packaging. TASK-73 and TASK-74 define the remaining Lua/check, root-layout, plugin removal, tools migration, and hosted workflow work. Full milestone acceptance is not met until those implementation and parity gates pass.
