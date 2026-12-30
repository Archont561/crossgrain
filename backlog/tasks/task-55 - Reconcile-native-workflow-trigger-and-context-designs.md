---
id: TASK-55
title: Reconcile native workflow, trigger, and context designs
status: In Progress
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-56
  - TASK-57
  - TASK-58
  - TASK-59
  - TASK-60
  - TASK-61
references:
  - backlog/milestones/milestone-4 - Staged-adoption-and-maintainer-review.md
  - backlog/decisions/decision-12 - Stage-workflow-proposal-and-preserve-existing-design-boundaries.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/tasks/task-56 - Design-native-workflow-discovery-schema-and-planning.md
  - backlog/tasks/task-57 - Reconcile-workflow-context-and-condition-semantics.md
  - backlog/tasks/task-58 - Design-workflow-plugin-action-contract.md
  - backlog/tasks/task-59 - Design-data-only-workflow-macros.md
  - backlog/tasks/task-60 - Design-local-workflow-trigger-lifecycle.md
  - backlog/tasks/task-61 - Design-staged-tools-workflow-migration.md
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
Coordinate the focused design slices for native workflow discovery/planning, contexts/conditions, plugin actions, macros, local triggers, and the staged `tools/` migration. Reconcile their outcomes into one maintainer-reviewable design without duplicating or silently overriding completed work. This is a design-only spike; it does not implement a workflow runner, trigger registry, hook installer, or migration.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Complete the focused design tasks TASK-56 through TASK-61, each within its stated dependency and safety boundaries.
- [x] #2 Reconcile their outputs into doc-31 and the authoritative docs for workflow schema/planning, contexts/conditions, plugins/macros, local triggers, and migration; preserve the existing task DAG, hook, selector, cache, plugin, and hosted-workflow boundaries.
- [x] #3 Record unresolved decisions and test scenarios, including a clear distinction between the TASK-51 plugin foundation and the proposed workflow-action extension.
- [ ] #4 Obtain explicit maintainer disposition for the proposed v1 scope. Keep this spike open until review; recommend implementation tickets only after approval, and create no implementation tickets as part of this design split.
<!-- AC:END -->

## Implementation Notes

- Decision-12/doc-31 define the review boundary; the TASK-56–TASK-61 design slices are prerequisites to this integration spike, not acceptance of the entire proposal.
- This is a proposed expansion beyond Decision-12's current accepted workflow scope and TASK-51's GitHub-template pilot. Maintainer approval remains outstanding; do not create implementation tickets until review is confirmed.
- TASK-51 owns the base plugin lifecycle and GitHub capability pilot. TASK-58 separately designs the proposed workflow-action extension; TASK-59 separately designs data-only macros. Neither changes TASK-51 by implication.
- Workflow steps must compile into the existing task DAG/executor. No GitHub-hosted runner, `.github/workflows` execution, webhook server, OIDC/permissions/artifact model, embedded script interpreter, second scheduler, implicit hook install, Lefthook removal, or fleet migration is authorized here. TASK-55 must explicitly accept, reject, or defer doc-31's candidate embedded Lua workflow step via `mlua`; listing it as a proposal does not authorize runtime prototyping, dependency changes, or implementation tickets.
- TASK-60 keeps manual/watch dispatch distinct from doc-15-gated Git-hook work. TASK-61 is migration design only; deletion of root `tools/` requires separately approved parity evidence.

## Progress Evidence

- TASK-56 through TASK-61 are complete as design-only slices. Reconciled their workflow core, context/condition, plugin-action, macro, trigger, and staged `tools/` outcomes in doc-31, with doc-30 authoritative for the plugin-action contract and docs 12–15 retained as normative for argv, file contexts, conditions, and Git hooks.
- Added an explicit maintainer disposition matrix and integrated recommendation: manual/task/shell core first; watch as follow-on; plugin actions/macros as optional extensions; hook mapping only through the existing opt-in manager under doc-15 gates; Lua via `mlua` deferred from v1 unless separately accepted; and no hosted workflow/release replacement.
- Recorded unresolved decision points and adversarial/regression scenarios for validation, DAG compilation, plugin and macro expansion, contexts/cache, watch lifecycle, staged-index preservation, hosted boundaries, and command-by-command migration parity.
- **Maintainer disposition remains pending.** Acceptance criterion #4 is intentionally unchecked; TASK-55 and MILESTONE-4 must remain open, and no implementation tickets or runtime behavior are authorized by this synthesis.
