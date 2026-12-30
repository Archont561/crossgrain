---
id: TASK-56
title: Design native workflow discovery, schema, and planning
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-17
  - TASK-19
references:
  - backlog/milestones/milestone-2 - Workflow-core-design.md
  - backlog/tasks/task-55 - Reconcile-native-workflow-trigger-and-context-designs.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md
  - backlog/docs/doc-14 - Declarative-task-conditions-design.md
type: spike
ordinal: 56000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design the local workflow authoring and plan-only boundary: discovery, configuration precedence, schema/semantic validation, and compilation of the supported core steps into Crossgrain's existing DAG. This is design-only; it adds no runner behavior or implementation authorization. Plugin actions and macros are handled by separate dependent design tasks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define default `.crossgrain/workflows/*.yml` and `*.yaml` discovery, optional workflow roots in `crossgrain.toml`, configuration precedence, and the rule that discovery never executes a workflow.
- [x] #2 Define a versioned workflow schema for names, typed inputs/outputs, jobs/`needs`, existing task references, and explicit literal shell steps; reserve plugin-action and macro contracts for TASK-58 and TASK-59.
- [x] #3 Specify strict safe YAML loading, JSON Schema validation (including the direct runtime dependency boundary), semantic reference/type checks, diagnostics, and validation ordering before side effects.
- [x] #4 Specify plan-only compilation into the existing task planner/executor DAG, explicit CLI dispatch, and parity between plan and run resolution without a second scheduler.
- [x] #5 Reject `.github/workflows/*`, hosted-only fields, GitHub `uses` actions, expressions, and implicit shell behavior; record actionable validation scenarios.
- [x] #6 Update doc-31 with the resulting design and unresolved choices; do not implement the format or create implementation tickets before maintainer approval.
<!-- AC:END -->

## Implementation Notes

- Design scope only. This task depends on the safe argv and structured-condition boundaries from TASK-17/doc-12 and TASK-19/doc-14.
- It is a prerequisite for workflow-bound context design (TASK-57), typed plugin action design (TASK-58), macro design (TASK-59), and local dispatch design (TASK-60).
- Keep Crossgrain local/native. No GitHub adapter, hosted execution, secrets/permissions/OIDC, artifact transport, or `.github/workflows` execution is in scope.

## Completion Evidence

- Updated doc-31 with deterministic additive discovery roots, input precedence, strict YAML/JSON Schema and semantic validation order, typed v1 workflow/job/step boundaries, one-DAG plan/run parity, explicit shell rules, unsupported-hosted-field rejection, and unresolved implementation details.
- Recorded validation scenarios for duplicate names/keys, schema/type/reference errors, DAG cycles, no side effects on discovery/plan, and plan/run resolution parity.
- Validation: Vale, Markdown lint, offline local-link checking, YAML front matter parsing, and `git diff --check` passed.
- Design-only: no workflow runtime, schema implementation, or implementation ticket was created; maintainer disposition remains gated by TASK-55.
