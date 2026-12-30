---
id: TASK-68
title: Implement typed workflow plugin actions
status: To Do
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
- [ ] #1 Add closed workflow action syntax and descriptors with stable plugin/action identity and version, host API compatibility, typed inputs/outputs, platform requirements, declared effects, and cache policy.
- [ ] #2 Reuse enabled-plugin entry points, deterministic registration, compatibility checks, and immutable context from TASK-51; disabled plugins are not imported and missing/broken/incompatible providers fail preflight.
- [ ] #3 Validate action inputs/outputs and direct dependency bindings before side effects; compile static nodes with stable identity, provenance, and visible DAG edges into the existing planner/executor.
- [ ] #4 Disable action caching by default; allow caching only under the complete versioned fingerprint contract in doc-30/doc-31. Declared effects are not permissions or a sandbox.
- [ ] #5 Keep plans value-redacted and side-effect free; reject hidden dependencies, runtime graph mutation, arbitrary scheduling, shell interpolation, and GitHub `uses`/remote actions.
- [ ] #6 Add tests for disabled imports, missing/broken/colliding providers, type/schema/API/platform failures, cache opt-out, plan provenance, task/action ordering, and existing plugin regression contracts.
<!-- AC:END -->

## Implementation Notes

- TASK-55 records plugin actions as an approved later phase after the MILESTONE-5 core pilot.
- Plugin code executes with the caller's OS permissions; the plugin contract is not a security sandbox.
- Keep TASK-51's GitHub-template pilot and all current plugin commands/callers intact.

## Completion Evidence

_Not started._
