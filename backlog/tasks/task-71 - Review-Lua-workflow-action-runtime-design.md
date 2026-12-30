---
id: TASK-71
title: Review Lua workflow-action runtime design
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-55
  - TASK-58
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/tasks/task-55 - Reconcile-native-workflow-trigger-and-context-designs.md
  - backlog/tasks/task-58 - Design-workflow-plugin-action-contract.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: spike
ordinal: 71000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Conduct the separately requested design-only review of a possible Lua workflow action runtime using `mlua`. Compare the runtime boundary with the approved typed plugin-action contract and record whether a future implementation proposal is warranted. Do not add Lua code, dependencies, bindings, or an implementation ticket in this review.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Compare `mlua` embedding modes, supported Python/platform packaging constraints, lifecycle/isolation behavior, and impact on wheel/Conda builds without changing package metadata.
- [ ] #2 Define whether Lua is a plugin action, separate capability, or unsupported extension; any proposed inputs/outputs must fit the existing typed static DAG contract.
- [ ] #3 Analyze trust, filesystem/process/network access, resource limits, cancellation, error mapping, reproducibility, and cache fingerprint requirements; do not claim the runtime is a sandbox without evidence.
- [ ] #4 Record alternatives, risks, dependency/build costs, test strategy, and a recommendation in the authoritative design docs.
- [ ] #5 Keep the work design-only: no `mlua` dependency, runtime implementation, workflow schema change, or implementation ticket until a separate explicit approval.
<!-- AC:END -->

## Implementation Notes

- TASK-55 explicitly deferred Lua via `mlua` to a separate design-only review.
- Preserve the existing manual workflow core and plugin API; this review does not block or alter TASK-68 unless a later decision says otherwise.

## Completion Evidence

_Not started._
