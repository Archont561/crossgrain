---
id: TASK-65
title: Add root-check workflow composition parity pilot
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-64
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/milestones/milestone-5 - Native-workflow-core-implementation.md
  - backlog/tasks/task-61 - Design-staged-tools-workflow-migration.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: task
ordinal: 65000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Add an additive, manually invoked root-check workflow composition pilot from existing Crossgrain task references. Compare it against the current `check` selector as the approved broader parity pilot, while leaving the existing root task, `tools/` callers, Lefthook, and hosted CI ownership unchanged. Do not implement the workflow by nesting a second `crossgrain run` executor inside a task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define the additive root-check workflow as a job referencing the existing root `check` task, preserving its declared prerequisite closure; do not copy task commands or introduce workflow-specific task implementations.
- [x] #2 Prove deterministic plan and dry-run parity against the current `crossgrain plan check` selection/order, documenting any intentional differences before execution work.
- [x] #3 Compare exit status, task events/output, and relevant declared outputs with direct `crossgrain run check` using the same existing executor semantics; use a deterministic process stub where external tools are unavailable and record that limitation.
- [x] #4 Keep `[tasks.check]`, all existing callers, `tools/`, Lefthook, hosted CI/release workflows, and their ownership unchanged in this task.
- [x] #5 Record parity evidence and leave default `check` and CI callers unchanged pending separate maintainer approval; no implicit workflow dispatch is added.
<!-- AC:END -->

## Implementation Notes

- TASK-55 approved a docs-task pilot followed by root `check` as a broader composition/parity pilot; it did not approve replacement of root tasks or hosted owners.
- Reuse the manual workflow CLI and existing planner/executor. A workflow that shells out to `crossgrain run check` would create nested scheduling and is not an acceptable implementation.
- Preserve the current check DAG and direct command surface while comparing.

## Completion Evidence

Added `.crossgrain/workflows/root-check.yaml` as a manual-only workflow containing a single reference to the existing `check` task. The compiled selection and prerequisite-first order equal `PlanningService.plan("check")`; CLI plan and global dry-run render the same plan. A deterministic process stub executed the workflow and direct `ExecutionService.run(["check"])` through the same executor path; task events, command invocations, task environments, exit status, and declared coverage-output handling matched. Existing `[tasks.check]`, tools, Lefthook, CI, and release callers were not changed; no automatic/root-check dispatch was added.
