---
id: TASK-67
title: Replace modeled Lefthook client hooks with native Crossgrain dispatch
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
Implement explicit Crossgrain-owned Git hook installation for `pre-commit`, `prepare-commit-msg`, `commit-msg`, and `pre-push`, replacing Lefthook ownership for those client hooks. Add `crossgrain trigger <event>` to discover all matching task/workflow subscriptions and execute the merged graph through normal planning/execution. Preserve hook protocols, fail closed around staged-index claims, and leave hosted CI unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Provide explicit read-only status, install, dry-run, and uninstall operations that resolve Git's effective hook path and respect shared/worktree scope.
- [x] #2 Refuse foreign, unknown, modified, symlinked, or non-regular hook files unless explicit replacement is safe; save and restore backups, and roll back partial installation/uninstallation failures.
- [x] #3 Dispatch each modeled Git event through `crossgrain trigger <event>`, fan out to every task/workflow subscriber, merge task/workflow dependency edges, and use the normal Crossgrain planner/executor.
- [x] #4 Forward each hook's ordered argv and stdin safely, preserve Git environment, bound replayed stdin to 1 MiB, and deliver stdin only to opted-in tasks.
- [x] #5 Require explicit `git-index` declarations for every pre-commit selected task and prerequisite; retain existing staged-only task implementations and fail closed on unscoped dependencies.
- [x] #6 Replace the full hook set with Crossgrain hooks, remove Lefthook configuration/dependency, and keep CI on normal Crossgrain check commands without invoking hooks; the checks still execute their declared dependencies.
- [x] #7 Validate installer lifecycle and protocol forwarding in disposable Git repositories; never install hooks in the real checkout during tests.
<!-- AC:END -->

## Implementation Notes

- The user-approved scope supersedes the earlier mapping-only/additive-pilot scope and the earlier instruction not to install or transfer hook ownership.
- The implementation supports task subscribers and task-only workflows without workflow/job input-output bindings or shell steps. Such workflows fail before task execution until safe event fan-out can reuse the normal workflow compiler.
- The `git-index` task context is a contract, not a generic index snapshot provider. Existing `lint-staged` materializes Git index contents; `secrets-staged` invokes Gitleaks with `--staged`. Arbitrary tasks must not claim staged safety when they read working-tree content.
- No GitHub Actions, hosted CI, release workflow, or unrelated CI ownership changes are in scope.

## Completion Evidence

- Added typed task subscriptions for the four modeled events and the opt-in `hook-stdin` task field. `crossgrain trigger` selects all subscribers, merges workflow task ordering into the task DAG, plans topologically, and executes using the existing executor.
- Added native `crossgrain hooks status`, `hooks install`, and `hooks uninstall`; global `--dry-run` does not mutate files. Git effective hook paths are resolved through `git rev-parse`; shared paths require `--shared`; foreign files require `--replace` and are backed up with mode/hash metadata.
- Dispatchers are atomic, executable POSIX shims, use argv quoting rather than shell interpolation, and preserve the modeled hook arguments. Commit-message/pre-push stdin is buffered only for opted-in consumers and limited to 1 MiB. Runtime hook metadata is additive and recursion is refused.
- Replaced the full hook set with Crossgrain hooks and removed the Lefthook configuration, runner task/schema, and dependency. CI calls normal Crossgrain check commands directly without hooks; the checks retain and execute their declared dependencies.
- Disposable repository tests exercise actual Git commit and local push invocation, argv/stdin forwarding, explicit replacement and restore, custom `core.hooksPath` consent, module-based CLI install, dry-run non-mutation, and injected rollback failures. Additional tests cover event fan-out/topological edges, unscoped pre-commit workflow/dependency refusal, bounded stdin replay, stdin opt-in, and Windows executable-path translation. Actual Git-for-Windows/Git Bash execution remains unverified.
- The available-environment Crossgrain package suite passed 389 tests with 3 skips after deselecting 2 entrypoint tests; the full run's only 2 failures are those entrypoints, blocked because the enabled `github` Crossgrain plugin is not installed in the sandbox environment. The repository-policy tests passed (100), and `alint check` passed all 84 rules. The full `.alint` suite had 122 passes and one secret-scan test blocked by the same missing-plugin environment issue.
- Ruff check/format, Rumdl, Python bytecode compilation, `lefthook validate`, and `git diff --check` passed. Windows Git-for-Windows execution and clean locked-Pixi validation remain unverified in this sandbox.
- No native hook was installed into the real checkout's `.git` directory.
