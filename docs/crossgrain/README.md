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

Native Git-hook dispatch is explicit and opt-in. Inspect the effective hook files
with `crossgrain hooks status`, then install the four modeled client dispatchers
with `crossgrain hooks install`. The installer refuses foreign hooks unless they
are reviewed and `--replace` is supplied; replaced files are saved for
`crossgrain hooks uninstall`. Linked-worktree/shared hook paths require the
separate `--shared` flag. No hooks are installed during normal workspace commands.

Each hook invokes `crossgrain trigger git-hook.<name>`. Crossgrain discovers every
matching task and task-only workflow, merges their task edges, and executes the
resulting prerequisite-first graph through its normal planner/executor. Ordered Git
arguments are exposed as JSON in `CROSSGRAIN_HOOK_ARGUMENTS_JSON`; Git environment
is retained. Hook stdin is buffered once (up to 1 MiB) and replayed only to tasks
that explicitly opt in with `hook-stdin = true`. `commit-msg` tasks receive the
message-file bytes only when opted in. This repository's task adds the Arena co-author
trailer to the message file when absent, then runs Convco validation. The repository's staged lint task materializes
index contents and its secret scanner uses `--staged`; arbitrary pre-commit
subscribers and prerequisites must explicitly declare the `git-index` context or
dispatch fails closed. Do not use that context for a task that reads working-tree
content instead of the index.

Crossgrain owns the four modeled client hooks. CI invokes Crossgrain lint and check tasks directly; it does not install or invoke Git hooks.

The repository includes an additive `docs-readonly` manual workflow for the
existing `docs:css-test` and `docs:typecheck` tasks. Try
`crossgrain workflow plan docs-readonly` before running it. The broader
`root-check-pilot` workflow references the existing root `check` task directly,
so it reuses that task's prerequisite closure without nesting another Crossgrain
runner. The manual `repository-check` workflow is the supported local workflow
entry point for the same task. Inspect it with `crossgrain workflow plan
repository-check` and run it with `crossgrain workflow run repository-check`.
Both workflows preserve the task's prerequisites and do not change hosted CI
ownership.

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
