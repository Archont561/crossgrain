# Crossgrain

[![CI](https://github.com/Archont561/crossgrain/actions/workflows/ci.yml/badge.svg)](https://github.com/Archont561/crossgrain/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/crossgrain/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/Archont561/crossgrain/blob/main/LICENSE)

Crossgrain is an experimental, workspace-aware task runner for coordinating ordinary commands across projects. Define projects and tasks in `crossgrain.toml`; Crossgrain plans prerequisites and runs the resulting task graph. It does not install or manage environments.

## Install

```sh
pip install crossgrain
```

Requires Python 3.11 or newer.

## Quick start

Create a `crossgrain.toml` workspace manifest, then run:

```sh
crossgrain validate
crossgrain list
crossgrain plan check
crossgrain check
```

Crossgrain coordinates tasks; it does not provision toolchains or environments. Use your existing environment manager (for example Pixi, `uv`, or a virtual environment) to install and run tools.

## Local workflows (experimental)

The public `crossgrain.api` functions `discover_workflows(workspace_root)`,
`load_workflow(path)`, and `validate_workflow_data(data)` perform static
validation only. Discovery reads `.crossgrain/workflows/*.yml` and
`*.yaml`, plus additive paths from `[workflows].directories` in the root
manifest. It returns workflow definitions in stable path order and rejects
invalid schemas, graph references, duplicate workflow names, and paths that
escape the workspace. Discovery and validation never plan or execute tasks or
shell steps.

Manual dispatch is available through `crossgrain workflow list`,
`crossgrain workflow plan NAME`, and `crossgrain workflow run NAME`. Repeat
`--input NAME=VALUE` for workflow inputs (including ordered repeated `paths`
values). Planning resolves inputs and compiles the same DAG as execution, but
never starts a task or shell. Shell steps are literal scripts executed only by
explicit workflow runs using their declared fixed shell profile; workflow input
values are exposed through environment bindings, never interpolated into shell
source.

Foreground watching is a separate, opt-in command: `crossgrain workflow watch NAME`.
The named workflow must declare exactly one closed structural watch
trigger, for example:

```yaml
triggers:
  - id: source-files
    type: watch
    include: ["src/**/*.py"]
    exclude: ["src/generated/**"]
```

Patterns are workspace-relative POSIX globs; no expressions or implicit Git
change sets are evaluated. Watch performs an initial workflow run, then
coalesces matching file changes and runs the workflow serially. Overflow forces
a conservative full run. `crossgrain run --watch` retains its existing
task-selector behavior.

Hook workflows are invoked only by an explicit caller, for example
`crossgrain workflow dispatch audit --event git-hook.commit-msg --hook-arg
".git/COMMIT_EDITMSG"`. The workflow must declare one matching `git-hook` trigger
and an event-specific context. Hook arguments are passed to child tasks as JSON in
`CROSSGRAIN_HOOK_ARGUMENTS_JSON`; Git environment and stdin remain inherited.
Pre-commit workflow dispatch currently fails closed because Crossgrain does not
provide verified exact staged-index provenance. Existing Lefthook commands remain
authoritative and unchanged; no hook installation or replacement is performed.

The repository includes an additive `docs-readonly` manual workflow for the
existing `docs:css-test` and `docs:typecheck` tasks. Try
`crossgrain workflow plan docs-readonly` before running it. The broader
`root-check-pilot` workflow references the existing root `check` task directly,
so it reuses that task's prerequisite closure without nesting another Crossgrain
runner. Compare it with `crossgrain plan check` using
`crossgrain workflow plan root-check-pilot`. Neither pilot replaces existing
task commands or hosted CI ownership.

## Documentation

- [Repository](https://github.com/Archont561/crossgrain)
- [Installation guide](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/how-to/install-crossgrain.mdx)
- [First workspace tutorial](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/tutorials/first-workspace.mdx)
- [Pixi integration](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/how-to/pixi-integration.mdx)
- [Prototype limitations](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/explanation/limitations.mdx)

## Status

Crossgrain is a prototype. Generic release planning/publish commands are scaffolds; repository release automation is handled separately in CI.

## License

[MIT](https://github.com/Archont561/crossgrain/blob/main/LICENSE). Third-party
notices for vendored material are in
[THIRD_PARTY_NOTICES.md](https://github.com/Archont561/crossgrain/blob/main/THIRD_PARTY_NOTICES.md).
