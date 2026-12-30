---
id: TASK-70
title: Prepare tools migration parity review
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-61
  - TASK-65
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/tasks/task-61 - Design-staged-tools-workflow-migration.md
  - backlog/tasks/task-65 - Add-root-check-workflow-composition-parity-pilot.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: spike
ordinal: 70000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prepare a command-by-command parity review for the next possible `tools/` adoption slice, using TASK-61's category map and TASK-65's broader composition evidence. This task gathers evidence and recommends a candidate only; it does not migrate, rename, wrap, or delete any tools command or caller.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Inventory current callers for each candidate command, including root tasks, Lefthook, CI/release workflows, tests, and direct user entry points.
- [ ] #2 Select at most one low-risk candidate and document its current arguments, environment, outputs, side effects, platform behavior, and owning subsystem.
- [ ] #3 Define executable parity checks for exit status, stdout/stderr, output artifacts, failure behavior, and relevant task/context/cache semantics across supported platforms.
- [ ] #4 Identify whether the replacement should be an existing task, approved plugin action, or delegated tool; do not express a command migration as a shell-only YAML rewrite.
- [ ] #5 Produce a reviewable parity plan and unresolved-risk list; any actual caller replacement or command deletion requires a separate explicit maintainer approval and implementation ticket.
- [ ] #6 Leave `tools/`, every caller, Lefthook, hosted CI/release workflows, and credentials/permissions behavior unchanged.
<!-- AC:END -->

## Implementation Notes

- TASK-55 approved a staged docs-task then root-check pilot and retained `tools/` until command-by-command parity plus separate removal approval.
- TASK-61's migration table remains the starting inventory, not authorization to migrate.
- Hosted release publishing, OIDC, GitHub permissions, artifact transfer, and CI matrices remain with current owners.

## Completion Evidence

_Not started._
