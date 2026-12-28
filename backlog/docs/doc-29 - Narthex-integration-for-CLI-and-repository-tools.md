---
id: doc-29
title: Narthex integration for Crossgrain CLI and repository tools
type: proposal
created_date: '2026-12-13'
---

## Status and intent

Narthex adoption is now the selected direction at both application boundaries:

1. The installed `crossgrain` CLI is declared directly as a Narthex app. Its
   command handlers receive Crossgrain contexts, services, and process/file
   adapters through typed parameters and Narthex `Depends`.
2. Repository automation lives in the separately packaged Narthex app under
   `tools/`, replacing eligible executable Python task entrypoints while
   retaining ordinary helpers, tests, shell scripts, and hooks in their native
   locations.

Artifact-aware tools consume only the public
`crossgrain.task_context.TaskContext` API through Narthex `Depends`. Crossgrain
services and task orchestration remain independent of Narthex; the CLI is the
composition boundary, not a service-layer dependency.

Narthex is pinned at the selected non-zero release `0.1.0` in the app
metadata and Pixi environment. This is a reproducibility pin, not a claim of
API stability.

## Adoption progress

The installed CLI migration is implemented without a Typer compatibility
adapter. `crossgrain/src/crossgrain/cli/_app.py` owns a direct Narthex `App`,
its renderers, and the custom Narthex context. Command modules register with
`App.cmd` and `CommandGroup.cmd`; workspace services and operations are provided
by explicit dependencies. Text records and structured mappings have Narthex
renderers, while Narthex handles JSON/pipe output, help, parsing, and invocation.
The `crossgrain` console script and both `python -m crossgrain` entrypoints run
the Narthex app.

The repository-tools app is established under `tools/` as the separately
packaged `crossgrain-tools` Narthex app. It includes release notes, Pixi lock
checking, repository lint and validation commands, changed/staged-file lint,
link and prose checks, and the release workflow operations. Artifact-aware
release notes consume `TaskContext` through `Depends`. MCP exposure is disabled.

## Current architecture

- `crossgrain/pyproject.toml` exposes `crossgrain.cli:main` and pins
  `narthex[rich,templates]==0.1.0`; Typer is no longer a runtime dependency.
- `crossgrain/src/crossgrain/cli/` declares the user-facing command tree and
  Narthex text renderers. `common.py` composes workspace-scoped services and
  adapters through `Depends`.
- `crossgrain/src/crossgrain/services/context.py` remains the framework-neutral
  composition root. No service or domain module imports Narthex.
- `crossgrain.task_context.TaskContext` is a public, typed reader for named
  declared output artifacts: direct-prerequisite inputs and the current task's
  outputs. The executor injects `CROSSGRAIN_INPUTS_JSON` and
  `CROSSGRAIN_OUTPUTS_JSON` for each task process.
- Repository automation is hosted under `tools/`. Shared modules remain in
  `scripts/_utils/`, migration tests in `scripts/tests/`, and shell helpers and
  hooks remain in their existing shell-native form.
- Repository policy deliberately allows the root Narthex `tools/` app and
  checks its entrypoint and command behavior.

## Architecture boundary

```text
Crossgrain CLI / python -m tools Narthex app
    -> Depends injects invocation context and Crossgrain service/adapters
       -> framework-independent service and task orchestration APIs
          -> ordinary file/process/Git adapters
```

The Narthex app owns command declaration, argument parsing, dependency
resolution, output rendering, JSON/pipe behavior, help and invocation. It does
not own business rules or task orchestration; those remain in Crossgrain's
framework-independent services.

## Relationship to capability packages and plugins

The separate packaging/plugin proposal is tracked by TASK-49 and doc-30. It is
not an instruction to move the repository-tools app: `tools/` stays at the
repository root. Narthex is the command-app framework; Crossgrain plugins are a
separate mechanism for distributing and selectively enabling optional
Crossgrain capabilities.

TASK-49 will evaluate moving the Crossgrain core to `packages/crossgrain` and
extracting existing capabilities such as release/version management,
documentation generation, and GitHub template generation into justified
`packages/crossgrain-*` projects. Shared template rendering, plugin context,
activation config, and explicit task-graph contributions remain design
questions. Each package's `crossgrain.toml` is its monorepo project/task
manifest; it is not automatically the consuming repository's plugin config.
