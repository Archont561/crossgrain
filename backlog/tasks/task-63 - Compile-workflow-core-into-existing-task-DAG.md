---
id: TASK-63
title: Compile workflow core into the existing task DAG
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-62
references:
  - backlog/milestones/milestone-5 - Native-workflow-core-implementation.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md
  - backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md
  - backlog/docs/doc-14 - Declarative-task-conditions-design.md
type: task
ordinal: 63000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Compile validated v1 workflow jobs and steps into Crossgrain's existing planner/executor DAG, preserving task identity and semantics and representing explicit shell steps as ordinary, deterministic invocation nodes. There is no second scheduler, runtime graph mutation, or implicit workflow dispatch.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Resolve task references, typed workflow/job inputs, declared output bindings, job `needs`, and ordered steps before creating an invocation; report unknown references/type mismatches/cycles before side effects.
- [x] #2 Compile `needs`, step order, and existing task prerequisites into the existing DAG with deterministic identities; task references retain normal task environment, cache, condition, and context behavior.
- [x] #3 Execute shell steps only through fixed `bash`, `sh`, `pwsh`, `powershell`, or `cmd` profiles, passing the literal script through a temporary script file; validate executable/working directory up front, clean up on completion/cancellation, and propagate exit status.
- [x] #4 Shell steps are uncached and have no outputs in v1. Script contents are never interpolated; only validated declared bindings may be passed through explicit environment entries.
- [x] #5 Plan output is read-only and exposes resolved node identities, edges, sources, and non-sensitive bindings while redacting input values; no task/shell process starts during plan.
- [x] #6 Add parity/regression tests for DAG edges/order/cycles, task semantics, shell profiles, missing shells, cancellation/failure cleanup, no interpolation, and no side effects on invalid plans.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-62's validated models/discovery.
- The existing Crossgrain planner/executor remains the only scheduler. Do not add a parallel workflow executor or scheduler.
- `git-index` and `git-merge-base` content-consuming contexts must fail closed until their exact snapshot semantics are available; never substitute worktree bytes.
- No plugin actions, macros, watch, Git hooks, hosted workflows, or Lua in this task.

## Completion Evidence

Implemented an invocation-local DAG extension in the existing `GraphService`, `PlanningService`, and `ExecutionService`; persistent task definitions, declared dependencies, outputs, cache flags, and task environment remain unchanged. The compiled plan redacts input values. Shell invocations are explicit temporary scripts launched through fixed argv profiles, with up-front executable/CWD checks and cleanup in a `finally` block. Regression tests cover ordering, cycles, output bindings, path validation, fixed profiles, shell failure status, missing executable, interruption cleanup, and executor task parity.
