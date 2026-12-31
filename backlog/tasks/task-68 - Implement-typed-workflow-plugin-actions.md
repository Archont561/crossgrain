---
id: TASK-68
title: Implement typed workflow plugin actions
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-51
  - TASK-58
  - TASK-64
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/tasks/task-51 - Implement-plugin-context-and-github-capability-pilot.md
  - backlog/tasks/task-58 - Design-workflow-plugin-action-contract.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: task
ordinal: 68000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement explicitly enabled, typed workflow plugin actions using TASK-51's existing plugin lifecycle and TASK-58's approved action contract. Compile each validated invocation into the existing task DAG and execute it through the existing executor; do not add a second plugin loader, scheduler, or executor.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Add closed workflow action syntax and descriptors with stable plugin/action identity and version, host API compatibility, typed inputs/outputs, platform requirements, declared effects, and cache policy.
- [x] #2 Reuse enabled-plugin entry points, deterministic registration, compatibility checks, and immutable context from TASK-51; disabled plugins are not imported and missing/broken/incompatible providers fail preflight.
- [x] #3 Validate action inputs/outputs and direct dependency bindings before side effects; compile static nodes with stable identity, provenance, and visible DAG edges into the existing planner/executor.
- [x] #4 Disable action caching by default; allow caching only under the complete versioned fingerprint contract in doc-30/doc-31. Declared effects are not permissions or a sandbox.
- [x] #5 Keep plans value-redacted and side-effect free; reject hidden dependencies, runtime graph mutation, arbitrary scheduling, shell interpolation, and GitHub `uses`/remote actions.
- [x] #6 Add tests for disabled imports, missing/broken/colliding providers, type/schema/API/platform failures, cache opt-out, plan provenance, task/action ordering, and existing plugin regression contracts.
<!-- AC:END -->

## Implementation Notes

- TASK-55 records plugin actions as an approved later phase after the MILESTONE-5 core pilot.
- Plugin code executes with the caller's OS permissions; the plugin contract is not a security sandbox.
- Keep TASK-51's GitHub-template pilot and all current plugin commands/callers intact.

## Completion Evidence

Implemented the public workflow action port/descriptor/context API and added `crossgrain_workflow_actions` registration to the existing enabled-plugin lifecycle. Action steps and output references are schema-validated, typed and platform-checked during static compilation, represented as task-DAG nodes with declared edges, and executed via the existing `ExecutionService`. Plan provenance contains identities and edge metadata but not bound values. Action caching remains disabled; hooks remain task-only. Tests cover disabled plugin imports, enabled immutable context, duplicate providers, broken/missing/incompatible providers, type and host-platform preflight, runtime output contracts, action ordering and task-DAG execution. Full Crossgrain package suite: 398 passed, 3 skipped; Ruff check/format and all 14 JSON schemas passed.
