---
id: doc-29
title: Narthex integration for Crossgrain CLI and repository tools
type: proposal
created_date: '2026-12-13'
---

## Status and intent

This proposal records an adoption direction for evaluating Narthex in two distinct
Crossgrain surfaces:

1. The installed `crossgrain` user CLI, potentially replacing Typer while keeping
   Crossgrain services and task orchestration independent of the CLI framework.
2. A repository-local Narthex app under `tools/` for developer/CI automation,
   gradually replacing executable Python scripts in `scripts/` with named app
   commands.

For artifact-aware tool commands, the Narthex app should consume Crossgrain's
existing public `crossgrain.task_context.TaskContext` API through Narthex
`Depends`. This does not require expanding Crossgrain's artifact environment
contract. Task identity, environment helper, and logging proposals tracked by
TASK-41–TASK-44 remain separate and should only be implemented if their own
use-cases justify them.

This is a proposal, not implemented functionality. Narthex documentation
identifies Narthex as a prototype and says prototype APIs may change. Pin and
verify the selected release during implementation.

## Current Crossgrain architecture

- `crossgrain/pyproject.toml` exposes `crossgrain.cli:app` as the `crossgrain`
  entry point and declares Typer as a runtime dependency.
- `crossgrain/src/crossgrain/cli/` has a shared Typer app. Its package initializer
  imports command modules for registration side effects; handlers call the
  workspace-scoped services and render output with Typer.
- `crossgrain/src/crossgrain/services/context.py` provides the Crossgrain
  composition root used by command handlers.
- `crossgrain.task_context.TaskContext` is a public, typed reader for named
  declared output artifacts: direct-prerequisite inputs and the current task's
  outputs. The executor injects `CROSSGRAIN_INPUTS_JSON` and
  `CROSSGRAIN_OUTPUTS_JSON` for each task process.
- Root repository automation currently lives in `scripts/`, with shared modules
  in `scripts/_utils/` and tests in `scripts/tests/`. Some `.sh` helpers and hooks
  are not Python CLI scripts.
- Repository policy explicitly rejects a root `tools/` directory in
  `.alint.yml` (`no-root-tools-directory`) and tests that rule. Adopting
  `tools/` requires an explicit policy change and updated regression tests.

## Target architecture

```text
Crossgrain task graph (`crossgrain.toml`)
    -> starts an ordinary `crossgrain-tools` process
       -> Narthex tools app parses command and typed arguments
          -> Depends injects Crossgrain TaskContext where artifact access is needed
             -> command calls repository tool/helper code
```

The installed `crossgrain` CLI is a separate app and migration decision:

```text
`crossgrain` entry point -> Narthex App -> Crossgrain CLI adapters
                                    -> existing Crossgrain services
```

Narthex owns command parsing, help, and output adaptation at each app boundary.
Crossgrain remains responsible for task discovery/planning/execution, workspace
and artifact semantics, cache behavior, and domain services. Do not make core
services import Narthex.

## Repository-tools app design

- Add a separately packaged or explicitly configured `tools/` Python project
  with a Narthex `App`; determine the lightest packaging arrangement that works
  for Pixi, CI, and local development.
- Give the app its own console command, such as `crossgrain-tools`, to avoid
  colliding with the `narthex` developer CLI supplied by `narthex-tools`.
- Add `narthex` as a runtime dependency of the tools app. Add `narthex-tools` to
  the developer environment for Narthex's own app checks, scaffolding, and
  introspection. Keep these dependencies out of Crossgrain's published runtime
  unless the installed `crossgrain` CLI migration independently requires
  Narthex.
- Convert eligible executable Python scripts into app commands/subcommands.
  Shared `_utils` code becomes ordinary internal modules, not commands. Tests
  remain tests. Shell scripts, hooks, and external-tool entrypoints stay in
  their appropriate form unless separately redesigned.
- Use named commands that preserve existing Crossgrain task semantics and CLI
  arguments. Crossgrain remains the task entrypoint; its task declarations call
  the app process.
- Move or update script tests together with the implementation, retaining
  offline/unit tests and end-to-end task tests.

## Crossgrain artifact context through `Depends`

For commands that require task artifacts, define a small Narthex dependency
provider that calls `TaskContext.from_env()` and inject it only into those
commands. For example:

```python
def get_task_context() -> TaskContext:
    return TaskContext.from_env()

@app.cmd
def consume_report(task: TaskContext = Depends(get_task_context)) -> dict[str, str]:
    report = task.input("report").path
    return {"path": str(report)}
```

This snippet illustrates the boundary; it is not a required final command or
verified code. Commands that need no artifacts should not fail when run
standalone because task context is absent. Where standalone use is a supported
mode for an artifact-aware command, decide explicitly between `try_from_env()`
and a required `from_env()` dependency with an actionable error.

`TaskContext` only describes named artifact paths and their declared role,
format, and producer metadata. It does not expose task identity, repository roots,
GitHub event data, secrets, or arbitrary environment variables. Use typed Narthex
`Option(env=...)` declarations or a separate narrowly scoped provider for other
inputs; do not overload the artifact contract.

Test dependency injection with Narthex `app.dependency_overrides` and test the
real Crossgrain executor contract at least once. Preserve `TaskContext.from_json`
for isolated artifact-context tests. Treat all context/environment values as
untrusted; typed parsing is not a security boundary and must not leak secrets.

## Installed Crossgrain CLI migration

If the installed `crossgrain` CLI adopts Narthex:

- Keep the console-script name `crossgrain` and preserve documented command paths,
  flags, selectors, exit codes, and error behavior.
- Migrate a small read-only command first (for example `validate` or `project
  list`) and compare current help/output/tests before broader conversion.
- Inject the existing Crossgrain `AppContext` or a dedicated CLI context via
  Narthex `Depends`, built once per invocation. Use dependency overrides for
  tests rather than patching global workspace helpers.
- Translate `CrossgrainError` to intentional Narthex error/exit semantics;
  do not let unexpected exceptions become successful command results.
- Preserve service and domain boundaries. CLI handlers are adapters, not a new
  place for workspace or execution policy.
- Keep MCP opt-in and expose only explicitly reviewed commands. Do not expose
  task execution, publishing, release mutations, or workspace writes by default;
  those surfaces can execute arbitrary shell commands or perform side effects.

## Migration safety and scope

- The tools-app migration and installed CLI migration are related but separable.
  The repository automation app can use `crossgrain.task_context` without first
  converting `crossgrain` from Typer.
- Do not mechanically convert every file under `scripts/`. Classify executable
  Python entrypoints, helper modules, tests, shell scripts, and hooks separately.
- Update task commands, task `inputs`, CI workflows, test paths, docs, and policy
  together with each migration slice so caching and CI still observe the actual
  source files.
- Do not claim Narthex's own `narthex check` is a replacement for Crossgrain's
  repository checks or task runner. It checks a Narthex app's declarations.
- Pin Narthex versions and record prototype/API compatibility risks.

## Proposed sequence

1. TASK-45: confirm package/version/platform fit and the two-app boundary; record
   command mapping, dependencies, error/output semantics, and security limits.
2. TASK-46: establish the repository-tools app and migrate one representative
   artifact-aware command using `Depends(get_task_context)`.
3. TASK-47: migrate remaining eligible Python automation commands in small
   slices; preserve helpers, tests, shell scripts, and hooks appropriately.
4. TASK-48: pilot Narthex for the installed Crossgrain CLI with one read-only
   command, compare the public contract, then decide whether to continue.

## Acceptance questions for the design spike

- Which Narthex version and Python/platform matrix are supported and pinned?
- Can the tools app be installed/invoked through the existing Pixi environments
  without changing Crossgrain's runtime dependencies?
- What exact task names/CLI invocations replace each eligible Python script?
- How are CI variables, Crossgrain artifact metadata, and standalone invocations
  represented without conflating their trust or semantics?
- What existing output/exit-code behavior must remain byte-for-byte or
  contract-equivalent?
- What is the test strategy for Narthex dependency overrides, Crossgrain task
  environment injection, command invocation, and MCP exclusion?
- Does the Typer-to-Narthex CLI pilot justify a runtime dependency and migration,
  or should the installed CLI remain on Typer for now?
