---
id: TASK-55
title: Reconcile native workflow, trigger, and context designs
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-17
  - TASK-18
  - TASK-19
  - TASK-21
  - TASK-49
references:
  - backlog/decisions/decision-12 - Stage-workflow-proposal-and-preserve-existing-design-boundaries.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-8 - Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/docs/doc-9 - Native-Git-hook-integration-proposal.md
  - backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md
  - backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md
  - backlog/docs/doc-14 - Declarative-task-conditions-design.md
  - backlog/docs/doc-15 - Native-Git-hook-integration-design.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
type: spike
ordinal: 55000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Turn the broad workflow proposal into one internally consistent, reviewable native-workflow and event/context design without duplicating or silently overriding completed design work. This is a design-only spike; it does not implement a workflow runner, trigger registry, hook installer, or fleet migration.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Define a minimal native workflow subset under `.crossgrain/workflows/`, its relationship to existing task DAG/jobs, typed inputs/outputs and `needs`, validation, local action resolution, and explicit unsupported hosted-only behavior; preserve the rule that Crossgrain never executes `.github/workflows/*`.
- [ ] #2 Reconcile task/workflow trigger properties, manual dry-run resolution, event taxonomy, lifecycle dispatch, and watch events with existing hook safety and task selector semantics; preserve opt-in install and Lefthook parity/removal gates.
- [ ] #3 Define exact, non-interchangeable file contexts for ordinary inputs, affected files, merge-base changes, index/staged snapshots, and working-tree changes, including argv representation, empty-list behavior, path safety, cache identity, and unavailable Git comparisons.
- [ ] #4 Resolve doc-14's structured-condition/no-expression-language design against the proposal's `simpleeval` syntax; document the accepted grammar or retain structured predicates, with validation, type rules, evaluation timing, and adversarial tests. Do not select a dependency without this decision.
- [ ] #5 Reconcile plugin-contributed actions/macros/trigger sources with TASK-51/doc-30 immutable context, disabled-plugin no-import, compatibility, collision, and no-graph-mutation rules; do not expand the plugin pilot by implication.
- [ ] #6 Separate MVP requirements from later logging capture, importers, generated pinning, reusable fleet utilities, and templates-first migrations; establish measurable evidence and explicit deletion gates for any migration.
- [ ] #7 Update or supersede the relevant existing design docs in place, record open questions and test scenarios, and recommend a small implementation-ticket breakdown only after the design is reviewed.
<!-- AC:END -->

## Implementation Notes

- Decision-12 and doc-31 are the current disposition; this task is the next design gate, not blanket acceptance of the attached proposal.
- Do not create a second scheduler, use workflow expressions to interpolate shell strings, remove Lefthook, alter `.github/workflows`, or start fleet migrations in this spike.
- TASK-51 remains the implementation owner for the existing capability-plugin pilot.
