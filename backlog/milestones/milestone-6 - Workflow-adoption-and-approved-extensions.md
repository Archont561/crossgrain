---
id: MILESTONE-6
title: Workflow adoption and approved follow-on extensions
status: In Progress
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 6000
---

## Goal

Advance the approved post-core work in bounded, parity-gated slices: exercise broader root-check composition, add foreground workflow watch and opt-in existing-Lefthook dispatch, then implement typed plugin actions and static data-only macros. Prepare a command-level tools parity review without migrating or deleting existing callers. Keep Lua as a separate design-only review.

## Included tasks

- [x] [TASK-65](../tasks/task-65%20-%20Add-root-check-workflow-composition-parity-pilot.md)
- [x] [TASK-66](../tasks/task-66%20-%20Add-foreground-workflow-watch.md)
- [x] [TASK-67](../tasks/task-67%20-%20Add-opt-in-Lefthook-workflow-trigger-dispatch.md)
- [ ] [TASK-68](../tasks/task-68%20-%20Implement-typed-workflow-plugin-actions.md)
- [ ] [TASK-69](../tasks/task-69%20-%20Implement-static-data-only-workflow-macros.md)
- [ ] [TASK-70](../tasks/task-70%20-%20Prepare-tools-migration-parity-review.md)
- [ ] [TASK-71](../tasks/task-71%20-%20Review-Lua-workflow-action-runtime-design.md)

## Dependencies and sequencing

TASK-65 starts from the completed manual core and docs pilot. TASK-66 reuses the existing WatchService and TASK-60/TASK-57 contracts. TASK-67 depends on explicit workflow lifecycle/dispatch behavior and remains limited to opt-in calls through existing Lefthook; it does not install or replace hooks. TASK-68 reuses TASK-51's enabled-plugin lifecycle and TASK-58's action contract. TASK-69 builds on TASK-59's static macro design and the implemented action contract. TASK-70 produces parity evidence only; any actual tools/caller migration or deletion requires a separate explicit review. TASK-71 is design-only and does not authorize a Lua dependency or runtime.

## Exit criteria

- The additive root-check workflow pilot has deterministic plan/dry-run and direct-task parity evidence; existing `check` and hosted CI ownership remain intact unless a separate adoption review approves a change.
- Foreground workflow watch reuses WatchService semantics, including coalescing, overflow, cancellation, and pending changes; no daemon or second scheduler is added.
- Hook-trigger mapping is opt-in through the existing Lefthook owner only. Exact staged-index provenance fails closed when unavailable; no native installer, ownership transfer, Lefthook removal, or hosted trigger is included.
- Plugin actions and local data-only macros are statically validated and compiled into the existing task DAG/executor; neither is a sandbox, arbitrary expression language, or second scheduler.
- A tools parity review is recorded without migrating/deleting tools or callers. Lua remains design-only until a separate approval.
- Existing workflows, tools, hooks, release owners, and hosted CI behavior remain unchanged absent the relevant explicit parity and maintainer gates.

## Progress evidence

Created from the accepted staged dispositions in TASK-55/doc-31 at the user's request. TASK-65 is complete: the additive root-check pilot reuses the existing `check` task and its DAG, with plan/dry-run parity and deterministic executor status/output parity verified. TASK-66 is complete: explicit foreground workflow watch reuses WatchService, coalesces and reconciles structural path changes, preserves rename/delete and overflow semantics, and has deterministic lifecycle and plan/run coverage. TASK-67 is complete: explicit Git-hook workflow dispatch uses closed trigger requests and matching, preserves inherited hook protocol state, and refuses pre-commit work without verified exact staged-index provenance. TASK-68–TASK-71 remain open; their scoped gates still apply. No root-check/CI caller change, hook installation/replacement, tools migration, or Lua runtime change was made.
