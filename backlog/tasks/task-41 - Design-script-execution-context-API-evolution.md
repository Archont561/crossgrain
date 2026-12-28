---
id: TASK-41
title: Design script execution context API evolution
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - backlog/docs/doc-20 - Typed-Python-task-context-API-design.md
  - backlog/docs/doc-23 - Generated-script-utilities-investigation.md
  - backlog/docs/doc-28 - Crossgrain-script-context-API-evolution-design.md
  - backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md
  - backlog/tasks/task-26 - Implement-typed-Python-task-context-API.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/tasks/task-49 - Design-Crossgrain-capability-packages-and-plugin-architecture.md
type: spike
ordinal: 41000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Reassess the next increment of Crossgrain's script-facing API in light of the proposed Narthex repository-tools app. Determine which needs are already met by the existing artifact API injected through Narthex `Depends`, and whether task identity/roots, Python `require_env` parity, or logging still justify new Crossgrain APIs. Do not expand the ordinary-command orchestration model or duplicate Narthex dependency injection.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Compare current `TaskContext` plus Narthex `Depends` against task identity/root needs; specify new identity fields and a backward-compatible Python/shell transport only if a concrete script use-case remains.
- [x] #2 Compare a Crossgrain Python `require_env` helper with Narthex typed options/providers and the existing `cg_require_env`; recommend an API only if it adds needed cross-language value, with supplied test environments and no value leakage.
- [x] #3 Specify API placement, compatibility, absent/malformed-context behavior, security boundaries, and migration/documentation requirements in doc-28; explicitly record no-go decisions where Narthex or the current contract is sufficient.
- [x] #4 Keep subprocess wrappers and in-memory task-output transport out of scope; declared files remain the task-to-task boundary.
- [x] #5 Leave cross-language logging behavior to TASK-44; record any relevant context-identity constraints without committing to a logger.
- [x] #6 Keep the task-script artifact `TaskContext` contract distinct from the general plugin context in TASK-49; coordinate public API assumptions without expanding this task into plugin discovery or feature-package extraction.
<!-- AC:END -->

## Implementation Notes

- Existing behavior and artifacts: TASK-26 and TASK-29.
- The design should be additive; do not alter `CROSSGRAIN_INPUTS_JSON`, `CROSSGRAIN_OUTPUTS_JSON`, or the established flat artifact variables.
- Doc-28 records no-go decisions for task identity/root context and a Python required-environment helper; close TASK-42 and TASK-43 as not needed. TASK-44 remains open and must not assume task identity from `TaskContext`.
