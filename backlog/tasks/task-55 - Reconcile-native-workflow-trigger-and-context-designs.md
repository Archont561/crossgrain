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
- [ ] #1 Define Crossgrain as a local workflow runner: discover `.crossgrain/workflows/*.yml` by default with optional workflow roots in `crossgrain.toml`; validate YAML via strict safe parsing and JSON Schema; define typed inputs/outputs and `task`, literal `shell/run`, plugin-action, and static macro steps; compile to the existing task DAG/executor; preserve the rule that Crossgrain never executes `.github/workflows/*`.
- [ ] #2 Define explicit local dispatch for CLI/manual invocation, filesystem watch, and opt-in Git-hook events; distinguish discovery from execution; reuse existing watcher and hook safety semantics, including exact staged-index handling and Lefthook parity/removal gates. Keep GitHub webhooks, hosted runners, OIDC, permissions, and artifact transport out of scope.
- [ ] #3 Define exact, non-interchangeable file contexts for ordinary inputs, affected files, merge-base changes, index/staged snapshots, and working-tree changes, including argv representation, empty-list behavior, path safety, cache identity, and unavailable Git comparisons.
- [ ] #4 Resolve doc-14's structured-condition/no-expression-language design against the proposal's `simpleeval` syntax; document the accepted grammar or retain structured predicates, with validation, type rules, evaluation timing, and adversarial tests. Do not select a dependency without this decision.
- [ ] #5 Define typed plugin action and data-only macro contributions as a proposed extension to TASK-51/doc-30: immutable context, enabled-only imports, API compatibility, collisions, and static graph compilation; plugins must not mutate the graph at runtime or start a second runner.
- [ ] #6 Separate local runner scope from deferred hosted GitHub features and define a staged, parity-gated migration path for root `tools/`; preserve tests, staged/changed-file correctness, outputs, and existing host workflows until explicitly migrated.
- [ ] #7 Update or supersede relevant design docs in place, record unresolved decisions and test scenarios, and recommend implementation tickets only after maintainer review. Leave this spike open pending that review.
<!-- AC:END -->

## Implementation Notes

- Decision-12 and doc-31 are the current disposition; this task is the next design gate, not blanket acceptance of the attached proposal.
- Doc-31 records the clarified target: local native workflow runner, auto-discovered workflow YAML, optional TOML workflow-root settings, mixed task/shell/plugin/macro steps, local manual/watch/Git-hook dispatch, strict YAML plus JSON Schema, and a staged path to replacing root `tools/`.
- This is a proposed expansion beyond Decision-12's current accepted workflow scope and TASK-51's plugin pilot. Maintainer approval is still outstanding; keep TASK-55 open and create no implementation tickets until review is confirmed.
- Workflow steps must compile to the existing task DAG/executor. No GitHub-hosted runner, `.github/workflows` execution, GitHub webhook server, OIDC/permissions/artifact model, embedded script interpreter, second scheduler, implicit hook install, Lefthook removal, or fleet migration is authorized here.
- TASK-51 remains the owner of the existing plugin pilot; any workflow action/macro API expansion must be explicitly reviewed and staged against its immutable context and activation rules.
