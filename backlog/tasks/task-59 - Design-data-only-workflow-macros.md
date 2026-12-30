---
id: TASK-59
title: Design data-only workflow macros
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-56
  - TASK-58
references:
  - backlog/milestones/milestone-3 - Workflow-extensions-and-local-dispatch.md
  - backlog/tasks/task-55 - Reconcile-native-workflow-trigger-and-context-designs.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md
type: spike
ordinal: 59000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Specify reusable workflow macros as static, typed data templates over task, shell, and approved plugin-action steps. Keep macros separate from executable plugin code and general-purpose expression languages. This task is design-only and authorizes neither macro execution code nor plugin-distributed packs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Define macro identity, local/plugin-pack provenance, versioning/activation boundaries, typed parameters, defaults, and legal references to workflow/job inputs and step outputs.
- [ ] #2 Define deterministic static expansion before DAG validation, generated-ID hygiene, ordering/edge visibility, plan output/provenance, and interaction with task, shell, and TASK-58 plugin steps.
- [ ] #3 Reject recursion, hidden dependencies, type/coercion ambiguity, string interpolation, arbitrary expressions, and embedded Python/JavaScript or other executable macro bodies.
- [ ] #4 Record validation and adversarial scenarios for unknown parameters, type mismatch, duplicate IDs, recursive packs, unsupported step types, and macro expansion cycles.
- [ ] #5 Update doc-31; keep macros a proposed extension pending maintainer approval and create no implementation ticket from this task alone.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-56 for the core workflow/step/DAG model and TASK-58 for the optional plugin action shape that macros may compose.
- Macro expansion is static data transformation, not runtime graph mutation or a second scheduling mechanism.
