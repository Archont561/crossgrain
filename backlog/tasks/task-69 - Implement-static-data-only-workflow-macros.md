---
id: TASK-69
title: Implement static data-only workflow macros
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-59
  - TASK-64
  - TASK-68
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/tasks/task-59 - Design-data-only-workflow-macros.md
  - backlog/tasks/task-64 - Add-manual-workflow-CLI-and-docs-dogfood-pilot.md
  - backlog/tasks/task-68 - Implement-typed-workflow-plugin-actions.md
  - backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: task
ordinal: 69000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement local workflow macros as static, typed data templates that expand completely before semantic validation and DAG compilation. Keep macros separate from executable plugin code, expression languages, runtime graph mutation, and general-purpose templating. Plugin-distributed macro packs are not included in this first local implementation slice.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Add workspace-contained local macro discovery and closed schema for stable identity/version, typed parameters/defaults, and permitted task, literal-shell, and approved plugin-action steps.
- [ ] #2 Expand deterministically before semantic DAG validation; namespace generated step IDs, preserve explicit ordering/bindings, and report macro source/version provenance in plans.
- [ ] #3 Permit only typed reference-node binding to declared parameters, workflow/job inputs, direct `needs` outputs, and visible prior step outputs; prohibit string interpolation and arbitrary expressions.
- [ ] #4 Reject missing/unknown/mistyped parameters, unsupported steps, undeclared outputs, workspace escapes, recursion/cycles, duplicate generated IDs, and hidden dependencies before execution.
- [ ] #5 Compile expanded content into the existing task DAG and executor with no parallel scheduler or runtime graph mutation; plan/dry-run and run share expansion results and redact values.
- [ ] #6 Add adversarial tests for deterministic expansion/provenance, type mismatch/no coercion, ID collisions, recursion, unsupported action references, and zero side effects on invalid macros.
<!-- AC:END -->

## Implementation Notes

- TASK-55 approved data-only macros as a later phase after the core pilot. TASK-59 remains the semantic design authority.
- This task is local macros only. Plugin-pack distribution/activation requires a separate scoped ticket.
- Macro bodies contain no Python, JavaScript, embedded shell templates, or executable plugin code; plugin actions remain separate typed steps.

## Completion Evidence

_Not started._
