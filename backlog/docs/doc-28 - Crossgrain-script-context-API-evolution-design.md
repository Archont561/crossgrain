---
id: doc-28
title: Crossgrain script context API evolution design
type: proposal
created_date: '2026-12-13'
---

## Status and scope

This proposal identifies incremental improvements to Crossgrain's script-facing
API after TASK-26 and TASK-29 established the typed Python artifact context and
generated Python/POSIX helpers. It is a design brief, not implemented behavior.

Crossgrain remains a command orchestrator. Scripts continue to run as ordinary
processes, and declared files remain the task-to-task data boundary. This work
must not turn the package into an in-process task framework or make the script
API a security boundary.

## Current behavior

- `crossgrain.task_context.TaskContext` reads the JSON artifact contract and
  exposes named direct-prerequisite inputs and task outputs (`path`, `role`,
  `format`, `producer`).
- `crossgrain generate script-utils` generates Python and POSIX shell helpers.
  The Python helper wraps `TaskContext`; the shell helper resolves flat
  `CROSSGRAIN_INPUT_*` / `CROSSGRAIN_OUTPUT_*` variables and provides
  `cg_require_env`.
- The task context does not currently expose task identity, project/workspace
  roots, or an API for logging or subprocess management.
- Context values are environment-provided input. Parsing and validation improve
  usability but do not prove provenance or path safety.

## Goals

- Make task identity and roots available to scripts through a stable, additive
  execution-context contract.
- Keep Python and shell access consistent where practical; do not require JSON
  tooling for basic shell use.
- Provide an ergonomic Python helper for required environment variables without
  leaking values in errors.
- Explore logging that remains useful for parallel tasks and preserves stdout
  for task output.
- Preserve ordinary process execution, declared file artifacts, and existing
  scripts.

## Candidate API and contract

### Task identity

Expose a stable task key/name, optional project name, workspace root, and
project/task working directory. Decide whether these belong in a new structured
`CROSSGRAIN_TASK_CONTEXT_JSON` payload, flat environment variables, or both.
The selected representation must have explicit versioning/evolution rules and
must not change the meanings or shapes of `CROSSGRAIN_INPUTS_JSON`,
`CROSSGRAIN_OUTPUTS_JSON`, or the existing flat artifact variables.

Python access should be typed and read-only. Shell access should use plain
variables/helper functions rather than requiring a JSON parser. Define behavior
for workspace-root tasks, project tasks, direct script invocation outside
Crossgrain, paths with spaces, and malformed/absent context.

### Required environment helper

The generated shell helper already has `cg_require_env`. Design a matching
Python helper with an environment mapping supplied for tests. It should fail
clearly when a variable is absent or empty, never include the variable's value
in diagnostics, and avoid enumerating unrelated environment variables. Decide
whether it belongs in `crossgrain.task_context`, a separate public script API
module, or only the generated helper surface.

### Logging investigation

Do not assume a logger API is needed. Evaluate a minimal Python/POSIX logging
convention that writes diagnostics to stderr, prefixes messages with task
identity when available, remains readable under parallel execution, respects
quiet/verbose behavior, and never emits environment values automatically.
Determine whether Crossgrain can support the same semantics for external scripts
without wrapping/replacing their process. Keep stdout untouched for command or
machine-readable output.

## Non-goals

- No `ctx.run()` subprocess wrapper in this proposal; Crossgrain already executes
  each task command as a process. Revisit only with a concrete need and a
  security/streaming/cancellation design.
- No in-memory or pickle task-output channel; declared files remain the
  cross-task boundary.
- No implicit cwd changes, output creation/deletion, or path trust based only on
  context data.
- No automatic secret discovery or environment dumping.
- No requirement that every script import the Python package; shell and other
  language integrations remain supported.

## Compatibility and generated helpers

Existing artifact environment variables and their JSON shapes remain unchanged.
Any added context variables are additive; consumers must tolerate missing
optional identity data when run outside Crossgrain. If generated helper content
or public API changes, document whether the helper version must advance from
`crossgrain-script-utils v1`, and retain overwrite protection and explicit
regeneration. The stable contract must be documented independently of generated
helper internals.

## Security and reliability constraints

- Treat all context/environment values as untrusted process input.
- Do not echo secret values in errors or logs.
- Do not claim that a context-provided path is safe, exists, belongs to the
  workspace, or was produced by a real prerequisite.
- Do not make logging alter task exit status or stdout.
- Avoid shell interpolation in helpers; quote paths as data.

## Narthex repository-tools integration

The follow-on proposal in `backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md` explores a repository-local Narthex app for Python developer/CI commands. Artifact-aware commands in that app can inject the
existing `TaskContext.from_env()` through Narthex `Depends`; this is dependency
wiring around the current artifact contract, not a reason to add task identity
or arbitrary environment values to `TaskContext`. Commands that do not consume
artifacts should remain usable without Crossgrain task context. Non-artifact CI
inputs should use explicit Narthex options/providers and keep their own trust
semantics.

The app should use the stable `crossgrain.task_context` API rather than parse
`CROSSGRAIN_*_JSON` itself. TASK-41 may evaluate whether task identity/roots,
Python `require_env`, or logging are still needed for scripts after the Narthex
app shape is designed; do not duplicate Narthex's dependency-injection behavior
as a Crossgrain context API feature.

## Relationship to capability plugins

The package/plugin proposal is separately tracked by TASK-49 and doc-30. A
plugin context for repository/project capabilities is not the same contract as
the task-script artifact `TaskContext` described here. This proposal should keep
`TaskContext` narrow and artifact-focused; TASK-49 may consume its stable public
API where a plugin command is artifact-aware, but should not add arbitrary
repository services or environment data to it.

## Relationship to existing work

- TASK-20 / TASK-26 define and implement the typed Python artifact context.
- TASK-4 / TASK-29 define and implement generated Python/POSIX utilities.
- TASK-17 / TASK-18 cover safe argv/placeholders and incremental file-scoped
  execution; keep those input concepts distinct from named artifact context.
- TASK-45–TASK-48 cover Narthex adoption for repository automation and the
  installed Crossgrain CLI; see doc-29 for their proposed boundaries.
- TASK-49 / doc-30 cover capability packages and optional plugins. They must
  reuse the artifact API only where needed and must not broaden it by default.

## Open decisions

- Exact task-identity fields and whether to expose task name/key separately.
- Flat environment variables vs a versioned JSON envelope for identity.
- Python API placement and generated-helper versioning for `require_env`.
- Whether a cross-language logging API is feasible/useful or should remain an
  implementation convention for individual scripts.
