---
id: TASK-19
title: Design declarative task conditions
status: Done
assignee: []
created_date: '2026-12-10 13:10'
updated_date: '2026-12-14 20:10'
labels: []
dependencies: []
references:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - >-
    backlog/docs/doc-13 -
    Incremental-file-scoped-task-execution-design.md
  - >-
    backlog/docs/doc-14 -
    Declarative-task-conditions-design.md
documentation:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - >-
    backlog/docs/doc-14 -
    Declarative-task-conditions-design.md
priority: medium
ordinal: 19000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Explore optional task conditions for file existence and environment values using structured configuration. Keep these gates distinct from task input globs, selectors, cache hits and affected-task selection; do not introduce an expression language.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Specify condition scope, glob resolution, boolean composition and deterministic diagnostics without executing arbitrary evaluators.
- [x] #2 Define evaluation timing around prerequisite execution, output discovery, environment preflight, cache, selectors and watch mode.
- [x] #3 Define skip propagation for dependents, including missing required artifacts and side-effect safety; test fail-closed cases.
- [x] #4 If Git-change conditions are considered, specify deleted paths, explicit base and conservative behavior when comparison is unavailable.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
- Ground the design in current execution, planning, graph, watch, affected, and cache behavior (`crossgrain/src/crossgrain/services/execution.py`, `planning.py`, `graph.py`, `watch.py`, `affected.py`, `cache.py`) and in doc-8.
- Specify a strict, structured `when` schema (no expression language): supported predicates, glob resolution/workspace boundary, boolean composition, and deterministic diagnostics.
- Define evaluation timing around selector/plan, config/env checks, prerequisite execution, condition evaluation, cache/command execution, and watch evaluation.
- Define skip propagation as fail-closed by default (skipped prerequisite blocks dependents that require its outputs), with side-effect/cache safety and explicit test cases.
- Specify optional Git-change conditions as conservative/fail-closed: explicit base/context, deleted/renamed paths count, and unavailable comparison never skips.
- Record the result as doc-14 and mark TASK-19 done with references.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Grounding (current behavior): `TaskDefinition` has no condition field and `ExecutionService` has no `skipped` outcome; tasks run after prerequisite success unless blocked/failed or cache hit. `PlanningService`/`GraphService` compute prerequisite closure only. `WatchService` reruns on input/project-source fingerprint changes. `affected` is conservative change-to-task selection and is distinct from runtime conditions.

Design decisions (doc-14): conditions are task-local structured config evaluated by the runner (no shell/eval). Initial predicates are `files_exist`, `any_files_exist`, `env_present`, and `env_equals`; unknown keys/empty lists/invalid globs/workspace-escaping patterns are config errors. Top-level predicates are combined with AND; `all`/`any` provide explicit structural composition with bounded nesting. Glob resolution is relative to task `cwd`, workspace-bounded, deterministic (normalized/sorted, with duplicates removed), and based on the filesystem.

Evaluation timing: validate schema before side effects; keep existing env/Pixi checks; evaluate conditions after prerequisites succeed and before cache lookup/command execution (so prerequisites can create files). Conditions do not bypass selectors, affected selection, or `--fresh` semantics; watch evaluates conditions again on each iteration.

Skip propagation: condition false => `skipped` (distinct outcome), no command, no cache record/output mutation. Default dependent policy is fail-closed: a prerequisite skipped by condition blocks dependents that require it (`prerequisite skipped: <task>`), preventing stale/missing artifact use. Any optional consumer-side skip policy must be explicit and cannot override required artifact contracts.

Git-change conditions (optional/future): explicit base/context only; normalized change records include deleted/renamed paths; unavailable comparison/repo/base/unknown status is fail-closed (error or explicit conservative run), never a silent skip.

Validation: `rumdl check backlog/docs/doc-14\ -\ Declarative-task-conditions-design.md` passes.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Delivered TASK-19 as a design-only spec: `backlog/docs/doc-14 - Declarative-task-conditions-design.md` (doc-14). The doc defines a strict structured `when` schema (no expression language), predicate scope (`files_exist`/`any_files_exist`/`env_present`/`env_equals`), workspace-bounded glob resolution, explicit AND/OR composition, and deterministic diagnostics without secret values. It specifies evaluation timing (plan/validation/environment checks, then post-prerequisite condition evaluation before cache/command; watch evaluates conditions again) and fail-closed skip propagation (condition skip is distinct; dependents blocked by default to avoid missing/stale required artifacts; no cache/output side effects). Optional Git-change conditions are constrained to explicit base/context, deleted/renamed paths counted, and unavailable comparison handled conservatively (never silent skip). Includes an implementation/test plan covering fail-closed cases. No runtime behavior was implemented.
<!-- SECTION:FINAL_SUMMARY:END -->
