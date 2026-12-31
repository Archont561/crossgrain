---
id: TASK-71
title: Review Lua workflow-action runtime design
status: Done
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
Evaluate a GitHub-inspired local Crossgrain workflow with ordered steps, typed data passing, logging, and a Lua script/global API, including whether it could replace repository behavior currently owned by `tools/`. Compare a Lupa-based in-process runtime with the prior `mlua` proposal, fit the design to the approved static task DAG and typed plugin-action contract, and record staged migration feasibility. The user separately requested the Pixi Lupa dependency; this review does not add Lua runtime code, workflow schema, or migrate/delete tools or callers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Compare Lupa's Python embedding and `mlua`'s Rust embedding against supported Python/OS packaging, lifecycle and distribution costs; record the already-requested Pixi dependency scope.
- [x] #2 Evaluate GitHub-inspired local jobs/steps, same-job typed output references, job dependencies, logging, and a proposed Lua globals API while preserving static planning and the existing executor.
- [x] #3 Analyze trust, filesystem/process/network access, resource limits, cancellation, error mapping, reproducibility, and cache fingerprint requirements; do not claim the runtime is a sandbox.
- [x] #4 Record command-by-command feasibility for replacing `tools/`, risks, parity gates, alternatives, and a recommendation in doc-33.
- [x] #5 Keep this evaluation design-only: no Lua runtime implementation, workflow schema change, or tools/caller migration/deletion. The previously requested Lupa dependency is not implementation approval.
<!-- AC:END -->

## Implementation Notes

- TASK-55 explicitly deferred Lua via `mlua` to a separate design-only review.
- Preserve the existing manual workflow core and plugin API; this review does not block or alter TASK-68 unless a later decision says otherwise.

## Completion Evidence

Completed design-only review in [doc-33](../docs/doc-33%20-%20Lua%20workflow%20steps%20and%20tools%20replacement%20feasibility.md). Recommendation: consider a trusted first-party Lua workflow step only after typed same-job step-output bindings and structured workflow logging are designed; execute it as a static node through the existing DAG/executor and keep caching disabled. Do not replace `tools/` wholesale. The separately requested Lupa dependency is present; no Lua runtime/schema or tools migration was implemented.
