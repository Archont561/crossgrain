---
id: TASK-21
title: Evaluate native Git hook integration for Crossgrain
status: Done
assignee: []
created_date: '2026-12-10 13:27'
updated_date: '2026-12-14 20:00'
labels: []
dependencies: []
references:
  - backlog/docs/doc-9 - Native-Git-hook-integration-proposal.md
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/tasks/task-17 - Design-safe-task-argv-and-placeholders.md
  - backlog/tasks/task-18 - Design-incremental-file-scoped-task-execution.md
  - >-
    backlog/docs/doc-15 -
    Native-Git-hook-integration-design.md
documentation:
  - backlog/docs/doc-9 - Native-Git-hook-integration-proposal.md
  - >-
    backlog/docs/doc-15 -
    Native-Git-hook-integration-design.md
priority: medium
ordinal: 21000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate whether an explicitly enabled Crossgrain integration could register and dispatch existing Crossgrain tasks as Git hooks, including the costs and tradeoffs of replacing Lefthook. This is a design investigation, not approval to install hooks or remove the existing integration.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Design explicit hook registration, preview, install, status, update and uninstall behavior; never install automatically or overwrite existing hooks without consent.
- [x] #2 Investigate Git hook paths, worktrees, shared repositories, existing managers, executable dispatchers, interrupted writes and safe rollback on supported platforms.
- [x] #3 Specify safe preservation of Git arguments, environment and standard input, including commit messages and multiple pre-push ref records, and reliable failure and cancellation handling.
- [x] #4 Specify staged-index content isolation, added, modified, deleted and renamed paths, unusual filenames, safe argument handling and partial staging without relying on unsafe shell interpolation.
- [x] #5 Preserve Crossgrain task graph, environment guard, skip and cache semantics; define hook ordering, parallelism, recursion prevention and tool availability without implicitly installing tools or activating Pixi.
- [x] #6 Plan CI migration and evaluate existing staged lint, secret scanning, commit message checks and non-slow pre-push tests; keep Lefthook until a migration is explicitly approved and verified.
- [x] #7 Test positive, negative and compatibility scenarios in disposable Git repositories, including worktrees, existing hooks and both Windows and Unix systems; document hook bypass and security limitations.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
- Ground the design in current hook/check behavior: `lefthook.yml`, `.git/hooks`, `crossgrain.toml` task definitions (`lint-staged`, `secrets-staged`, `lint-changed`, `test-fast`/`repo-policy-test-fast`), and staged/index scripts (`scripts/lint_staged.py`, `scripts/lint_changed.py`, `scripts/_utils/*`).
- Compare alternatives (keep Lefthook, generate Lefthook config, native Crossgrain dispatcher) and recommend a staged opt-in path that keeps Lefthook until parity is proven.
- Specify explicit lifecycle commands (`hooks plan/install/status/update/uninstall`), ownership markers, consent/backup rules, atomic writes, and rollback for interrupted operations.
- Specify Git path/worktree/shared-repo resolution, foreign hook-manager detection, dispatcher portability constraints, and platform notes (Unix/Windows).
- Specify hook protocol handling (argv/stdin/env preservation, commit-msg path, pre-push ref records, signal/failure propagation) and staged-index isolation/partial-staging safety.
- Specify task-graph/env-guard/skip/cache semantics for hook contexts, ordering/parallelism, recursion prevention, and tool-availability failures (no implicit install/activation).
- Define CI migration/parity plan and a disposable-repo test matrix covering positive/negative/compatibility/bypass cases.
- Record the result as doc-15 and mark TASK-21 done.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Grounding (current behavior): Lefthook is active (`lefthook.yml`) and dispatches existing Crossgrain tasks/scripts (`lint-staged`, `secrets-staged`, commit-msg `convco.sh`, non-slow pre-push tests, CI `lint-changed`). `lint_staged.py` already lints a temporary `git checkout-index` snapshot (index content, not unstaged working tree) and handles deleted/renamed link targets conservatively. Crossgrain has no hook manifest/lifecycle commands.

Design decisions (doc-15): hooks are explicit opt-in config; no auto-install and no overwrite/removal of foreign hooks without explicit consent and backup metadata. Lifecycle is `hooks plan/install/status/update/uninstall` with read-only plan/status, atomic writes, operation journal, and rollback/recovery. Hook paths are resolved via Git (`git rev-parse --git-path hooks`), with worktree/shared-path impact warnings and explicit confirmation for shared changes.

Protocol/safety: dispatcher preserves argv/stdin/env without shell interpolation; commit-msg path and pre-push ref-record stdin are forwarded (stdin buffered/replayed deterministically when multiple tasks need it). Staged checks use index snapshots only; no index mutation; partial staging keeps unstaged hunks out of staged checks. Paths are NUL-delimited where possible and treated as untrusted data.

Execution semantics: hook runs use normal Crossgrain planning/graph/env-guard/skip behavior; missing tools fail with actionable errors (no implicit Pixi/tool install). Staged-index hook contexts must not reuse normal cache hits unless context-safe. Default hook execution is sequential/fail-fast with optional explicit parallelism; recursion guard prevents hook re-entry.

Migration: keep Lefthook until parity is proven and explicitly approved. Preserve staged lint, staged secret scan, commit-msg check, non-slow pre-push tests, and CI changed-file lint fallback/docs-only classification before any Lefthook removal.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Delivered TASK-21 as a design-only spec: `backlog/docs/doc-15 - Native-Git-hook-integration-design.md` (doc-15). The doc evaluates keep-Lefthook/generate-Lefthook/native-dispatcher options and recommends a staged opt-in native prototype without replacing Lefthook. It specifies explicit hook lifecycle commands (plan/install/status/update/uninstall), ownership markers/consent/backup/atomic rollback rules, Git hook-path/worktree/shared-repo resolution, foreign hook-manager detection, and Unix/Windows dispatcher constraints. It defines safe protocol handling (argv/stdin/env preservation, commit-msg path, multi-record pre-push stdin), staged-index isolation/partial-staging rules, and Crossgrain task-graph/env-guard/skip/cache semantics with recursion prevention and no implicit tool/Pixi installation. It includes a Lefthook coexistence/CI migration plan preserving existing staged lint, secret scan, commit-msg, non-slow pre-push, and CI lint-changed fallback behavior, plus a disposable-repo test matrix and bypass/security limitations. No runtime behavior was implemented.
<!-- SECTION:FINAL_SUMMARY:END -->
