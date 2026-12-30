---
id: TASK-64
title: Add manual workflow CLI and docs dogfood pilot
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-63
references:
  - backlog/milestones/milestone-5 - Native-workflow-core-implementation.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-15 - Native-Git-hook-integration-design.md
type: task
ordinal: 64000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Expose explicit manual workflow planning and execution in the CLI, resolve typed inputs without implicit coercion, and dogfood the feature with the approved additive read-only docs-task workflow. Prove behavior parity while retaining every existing task, `tools/` command, caller, hook, and hosted workflow.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Add explicit workflow list/plan/run CLI operations; discovery/list is side-effect free and execution requires an explicit workflow name.
- [x] #2 Parse repeated `--input NAME=VALUE` at the first `=`, implement strict scalar parsing and ordered repeated `paths`, and fail unknown/duplicate/missing/mistyped values before side effects.
- [x] #3 Ensure plan and run use the same discovery, input resolution, semantic validation, and DAG compilation; plan/dry-run invokes no tasks or shells.
- [x] #4 Add the manual-only additive docs workflow using existing read-only docs task references; demonstrate plan/dry-run and direct-task exit-status/output parity.
- [x] #5 Preserve existing CLI/task behavior, root `tools/`, Lefthook, CI and release workflows; add end-to-end tests and usage docs; no trigger registry or automatic dispatch.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-63. This is explicit manual dispatch only; foreground watch remains a later phase.
- Use the existing CLI framework and workspace loading path; do not replace current command ownership.
- Follow doc-15 gates before any future change to hook ownership or installation.

## Completion Evidence

Added `workflow list`, `workflow plan NAME`, and explicit `workflow run NAME` commands with repeated strict `--input NAME=VALUE` options. Plan and dry-run compile without dispatch. Added the manual-only `.crossgrain/workflows/docs.yaml` pilot referencing the existing `docs:css-test` and `docs:typecheck` tasks. End-to-end tests verify discovery/planning/dry-run side-effect freedom, explicit execution, ordered input handling and workspace path rejection, direct-task selection parity, and matching executor status/output for the docs workflow and direct task runs under a deterministic process stub. README usage guidance is additive; no root tools, hooks, or hosted workflows were replaced.
