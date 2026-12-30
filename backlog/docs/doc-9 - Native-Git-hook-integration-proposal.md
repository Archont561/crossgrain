---
id: doc-9
title: Native Git hook integration proposal
type: specification
created_date: '2026-12-10T13:27:00Z'
---

## Status

This document and TASK-21 record an investigation, not an implemented feature or a decision to replace Lefthook. The repository continues to use Lefthook and its current checks. Crossgrain remains a task orchestrator: it does not install tools, activate Pixi, enforce security policy, or provide a scripting language.

Crossgrain already plans and executes task graphs, propagates task failures, and runs repository scripts that inspect staged content. Git hook installation, dispatch, and a general staged-file API are not currently built into Crossgrain.

**TASK-55 review:** this remains a proposal, not hook approval. Doc-15 is authoritative for hook lifecycle, exact index content, opt-in installation, Lefthook parity, and removal gates. Doc-31 maps possible hook events into native workflow dispatch without authorizing hook installation or replacing Lefthook.

## Goal and alternatives

Explore optional registration of existing Crossgrain tasks for Git hooks. The manifest example below is only a design sketch; hook tables and commands are not supported today:

```toml
[hooks.pre-commit]
tasks = ["lint-staged", "secrets-staged"]

[hooks.pre-push]
tasks = ["crossgrain:test-fast", "repo-policy-test-fast"]
```

Compare three choices before implementation: retain the existing Lefthook integration; generate Lefthook configuration from Crossgrain metadata; or provide a native installer and dispatcher. Assess portability, maintenance, user experience, existing hook compatibility, and what each choice adds to Crossgrain's runtime dependencies. A first native prototype could dispatch the existing staged-lint and secret-scan scripts without waiting for generic file placeholders. TASK-17 and TASK-18 cover argument vectors and incremental file contexts; neither is a required implementation dependency for this initial prototype.

## Explicit lifecycle and compatibility

Consider explicit plan or preview, install, status, update, and uninstall commands. Workspace loading, validation, normal task execution, and installation of the Python package must never install hooks. Preview must show the affected paths and configuration without running tasks or writing files.

Resolve the actual hook location using Git's rules, including a configured `core.hooksPath`, linked worktrees, shared repositories, and relative paths. Detect existing hook files and other hook managers. Never overwrite, chain, remove, or modify them without explicit informed consent. Specify idempotence, ownership markers, safe upgrades, preservation and restoration of previous files, symlink checks, partial failure, atomic writes, and uninstall behavior when another tool has modified a file. Test the impact on other worktrees before making shared changes.

The dispatcher needs to start reliably on each supported platform and give an actionable error if the `crossgrain` executable or required environment is unavailable. It must not silently install or activate Pixi. Explicit user-configured wrappers may be evaluated, but Crossgrain must not treat an inherited environment marker as a security guarantee.

## Git hook protocol

Preserve Git's original argument boundaries, working directory, relevant environment, and standard input. In particular, handle the commit-message file as a single untrusted path and preserve all pre-push ref records. If multiple tasks need standard input, define safe replay or explicit ownership instead of silently consuming it once. Do not interpolate hook arguments or filenames into shell code. Propagate nonzero statuses and interruption, and define deterministic ordering, parallel execution, cancellation, and recursion prevention.

Define how task selectors and prerequisites are resolved, when environment guards are checked, how skip states affect dependent artifacts, and whether hook execution disables caching by default. A successful cached task must not stand in for an index-specific check unless its complete context and dependencies have been accounted for. Do not share index, working-tree, and CI baselines implicitly.

## File and content semantics

Staged paths are not the same as staged contents. A pre-commit check must not accidentally lint unstaged working-tree edits when it promises to inspect the index. Define snapshot creation, ignored and untracked paths, additions, modifications, deletions, renames, file modes, and partially staged files. Preserve filenames with spaces, newlines, leading dashes, Unicode, and shell characters. Decide how tools receive paths and content without unsafe string expansion, including platform limits and paths outside the workspace.

Formatting or automatic staging must be opt-in, with explicit handling of partially staged files and concurrent edits. A first version can remain read-only. Staged secret scanning and reporting must avoid unnecessarily revealing sensitive values; no scanner detects every secret, and Git diff behavior can omit content treated as binary.

## Migration and verification

If replacement is later approved, preserve the repository's staged lint and secret checks, commit-message validation, and non-slow project and policy tests before removing any Lefthook configuration or policy. CI currently uses a Lefthook group for changed-file lint; migrate that path explicitly without weakening its conservative full-check fallback or its documentation-only coverage selection. Update alint rules, documentation, and disposable-repository integration tests as part of the migration.

Test real Git invocations for successful and failing tasks, multiple jobs, existing hooks, unusual message filenames, multiple push refs, partial staging, deletions, interrupted installation, custom hook paths, worktrees, recursion, and missing executables. Exercise supported Windows and Unix environments independently. Hooks can be bypassed or disabled and are not a security boundary; CI remains a separate enforcement point.

A possible order is lifecycle and dispatch design, a limited opt-in prototype using existing scripts, then typed Git context and safe placeholders. Implementation and removal of Lefthook remain separate decisions.
