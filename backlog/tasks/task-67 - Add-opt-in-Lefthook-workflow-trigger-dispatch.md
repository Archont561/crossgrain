---
id: TASK-67
title: Add opt-in Lefthook workflow trigger dispatch
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-60
  - TASK-64
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/tasks/task-21 - Evaluate-native-Git-hook-integration-for-Crossgrain.md
  - backlog/tasks/task-60 - Design-local-workflow-trigger-lifecycle.md
  - backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md
  - backlog/docs/doc-15 - Native-Git-hook-integration-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: task
ordinal: 67000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Add explicit opt-in workflow trigger dispatch that can be called by the existing Lefthook-owned hook path. Preserve the exact Git hook protocol and task executor semantics. This ticket covers mapping and dispatch only: it does not install hooks, replace or generate Lefthook configuration, transfer hook ownership, or remove existing scripts.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define a closed trigger request and explicit workflow/trigger match for the approved local hook events; ambiguous or invalid matches fail before task execution.
- [x] #2 Keep dispatch opt-in through existing Lefthook callers; preserve every current hook command, task, and order unless a separate parity review explicitly approves an additive caller.
- [x] #3 Preserve arguments, stdin, environment, cancellation, exit status, and lifecycle failure propagation; plans and diagnostics redact sensitive values.
- [x] #4 A pre-commit workflow requires verified exact staged-index provenance, including partially staged blobs; if the existing path cannot provide it, fail closed and retain the existing staged checker rather than reading worktree bytes.
- [x] #5 Add integration tests for explicit opt-in, unchanged default hook behavior, no dispatch on discovery/plan, hook arguments/stdin/exit propagation, and staged-index failure cases.
- [x] #6 Do not implement native hook install/status/update/uninstall, ownership transfer, Lefthook replacement/removal, hosted triggers, or a new scheduler. Any such work must separately pass all doc-15 gates and explicit approval.
<!-- AC:END -->

## Implementation Notes

- TASK-55 approved opt-in mapping through the existing hook manager only. Manual/watch approval does not satisfy doc-15's separate installer/replacement gates.
- Preserve cross-platform behavior and fail closed when exact context or hook protocol state is unavailable.
- No changes to GitHub Actions, release workflows, OIDC, hosted permissions, or artifact transport.

## Completion Evidence

- Added the closed `git-hook` trigger schema for `git-hook.pre-commit`, `prepare-commit-msg`, `commit-msg`, and `pre-push`, with a fixed, event-specific context. Added an immutable request carrying source, UTC observation time, resolved workspace identity, explicit workflow target, event/context, and validated ordered hook arguments.
- Added opt-in `crossgrain workflow dispatch NAME --event ...`; it matches exactly one declared trigger on the explicit target and fails invalid/missing/ambiguous matches before execution. Discovery, plan, and `--dry-run` remain side-effect free.
- Hook arguments are passed as JSON in additive `CROSSGRAIN_HOOK_ARGUMENTS_JSON`; hook name/context and the recursion guard use `CROSSGRAIN_` variables. Existing Git environment is retained; subprocess stdin remains inherited; runtime overrides disable cache reuse. Failures return non-zero through the existing workflow executor path.
- Pre-commit dispatch always fails closed with a clear diagnostic because this implementation has no verified exact staged-index/partial-staging provider. Existing Lefthook staged checks remain unchanged and are not replaced with worktree reads.
- Integration tests cover explicit dispatch, hook argument round-trip, trigger/schema validation, ambiguity/mismatch, discovery/plan/dry-run non-execution, inherited stdin adapter behavior, executor environment forwarding, failure status, staged-index refusal, and unchanged Lefthook hook names/order.
- Validation: Crossgrain tests `364 passed, 3 skipped`; Ruff check/format, rumdl on the updated README, and `git diff --check` passed.
- No Lefthook caller/config, hook installer, ownership transfer, `tools/`, hosted CI, or second scheduler was added or changed.
