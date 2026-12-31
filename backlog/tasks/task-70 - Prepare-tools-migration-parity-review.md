---
id: TASK-70
title: Prepare tools migration parity review
status: Done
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
  - backlog/docs/doc-32 - Repository tools workflow and plugin feasibility review.md
type: spike
ordinal: 70000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prepare a command-by-command parity review for the next possible `tools/` adoption slice, using TASK-61's category map and TASK-65's broader composition evidence. This task gathers evidence and recommends a candidate only; it does not migrate, rename, wrap, or delete any tools command or caller.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Inventory current callers for all registered commands, including root tasks, Crossgrain hook tasks, hosted CI/release workflows, tests, and direct user entry points.
- [x] #2 Review a bounded candidate set and select no command for implementation replacement: current workflow-only composition is already proven; registered implementations require task, delegated-tool, environment, hook-context, or hosted ownership.
- [x] #3 Define command-specific parity dimensions for exit status, stdout/stderr, output artifacts, failure behavior, and relevant task/context/cache semantics before any future replacement.
- [x] #4 Classify each command as workflow task composition, a narrowly possible shell operation, a future typed plugin capability, an existing delegated tool, an environment capability, or hosted-only behavior; do not express a command migration as a shell-only YAML rewrite.
- [x] #5 Produce the review and unresolved-risk list in doc-32; any actual caller replacement or command deletion requires a separate explicit maintainer approval and implementation ticket.
- [x] #6 Leave `tools/`, every caller, Crossgrain hook tasks, hosted CI/release workflows, and credentials/permissions behavior unchanged.
<!-- AC:END -->

## Implementation Notes

- TASK-55 approved a staged docs-task then root-check pilot and retained `tools/` until command-by-command parity plus separate removal approval.
- TASK-61's migration table remains the starting inventory, not authorization to migrate. The current Crossgrain hook tasks supersede the historical Lefthook caller references for this checkout.
- Hosted release publishing, OIDC, GitHub permissions, artifact transfer, and CI matrices remain with current owners.

## Completion Evidence

- Added doc-32, an inventory and feasibility review of all 17 commands registered by the tools app, their current task/hook/CI/release callers, workflow-only fit, plugin candidacy, and hosted/environment boundaries.
- Confirmed that workflows can safely compose current task keys and execute limited literal shell steps; they do not replace tool implementations. TASK-68 typed plugin actions and TASK-69 macros are not implemented yet.
- Selected no command for implementation replacement: the existing docs/root-check workflows demonstrate orchestration parity, while individual command behavior needs a separately scoped owner and parity review.
- Recorded parity dimensions and unresolved gates for artifact/TaskContext, event and exact staged-index contexts, delegated tool selection, platform behavior, release outputs/permissions, rollback, and app deletion.
- No tools code, caller, hook task, hosted workflow, or credential/permission behavior changed.
