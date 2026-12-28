---
id: doc-29
title: Narthex integration for Crossgrain CLI and repository tools
type: proposal
created_date: '2026-12-13'
---

## Decision summary

Adopt Narthex at two separate application boundaries, with an explicit
compatibility and prototype-risk policy:

1. **Installed Crossgrain CLI — GO.** The `crossgrain` console app uses Narthex
directly. Narthex is confined to the CLI composition layer; domain, task
orchestration, and services remain framework-independent. Keep the existing
`crossgrain` command and command/option behavior covered by CLI tests. Do not
retain a Typer compatibility adapter.
2. **Repository automation app — GO.** Use the Narthex app under the root
`tools/` directory for repository-specific developer and CI commands. Migrate
eligible Python entrypoints to named commands, retain shared code as importable
modules, and invoke commands through Crossgrain task declarations. `tools/`
remains rooted here; it is not a Crossgrain capability package or plugin.

These are separate decisions: either app can use Narthex without requiring the
other. Crossgrain capability plugins proposed in TASK-49/doc-30 are a third,
separate mechanism for distributing and activating reusable Crossgrain
features; Narthex does not load those plugins.

## Narthex version, support, and dependency policy

The selected upstream distributions are [`narthex`](https://pypi.org/project/narthex/0.1.0/)
and [`narthex-tools`](https://pypi.org/project/narthex-tools/0.1.0/), both pinned
to `0.1.0`. The project metadata describes this release as Alpha/a prototype,
not as a stable API. Its published metadata requires Python `>=3.11`, lists
Python 3.11–3.13 classifiers, and publishes pure-Python `py3-none-any` wheels.
Crossgrain's Pixi environments constrain the supported development/test range
to Python `>=3.11,<3.14`; maintain that range until CI deliberately validates a
new interpreter minor.

Pinning policy:

- `crossgrain/pyproject.toml` declares the runtime dependency
  `narthex[rich,templates]==0.1.0`; it does not depend on `narthex-tools`.
- `tools/pyproject.toml` declares Narthex as an app runtime dependency alongside
  the Crossgrain API it consumes. The workspace Pixi environment pins both
  `narthex==0.1.0` and `narthex-tools==0.1.0`; the latter is a developer-tool
  dependency, not a Crossgrain runtime dependency.
- Keep the exact direct pins and committed lockfile while upstream identifies
  this as a prototype. Upgrade both distributions deliberately in one reviewed
  change; run CLI, repository-tool, import-boundary, and Python-version tests.
  Do not infer API stability from the matching version numbers or widen the
  pin without that review.
- The runtime and developer tools may use separate dependency environments.
  Do not add Narthex developer commands to the installed Crossgrain runtime or
  make the repository app depend on Crossgrain's private CLI implementation.

The app declarations set `mcp=False`. Installing an upstream developer package
that includes MCP-related dependencies does not authorize or expose Crossgrain
commands over MCP; both apps remain MCP-disabled unless a separate safety design
and explicit approval changes that policy.

## Application entrypoints and boundaries

- The installed package owns the unique `crossgrain` console entrypoint
  (`crossgrain.cli:main`) and `python -m crossgrain` forms. Narthex owns command
  parsing, help, invocation, and output rendering at this boundary.
- The repository app is the `crossgrain-tools` distribution, currently invoked
  from the checkout as `python -m tools`. Add the distinct `crossgrain-tools`
  console entrypoint as specified by TASK-46 when packaging that executable;
  do not claim or use Narthex's `narthex` executable name for this app.
- Crossgrain CLI services and adapters are composed through typed Narthex
  `Depends` providers in CLI modules. The framework-neutral service composition
  root remains available to non-CLI callers. Neither app moves under
  `packages/`; in particular, the repository app stays at `tools/`.
- The root `crossgrain.toml` remains the workspace coordinator. Repository task
  declarations invoke the root app with `python -m tools <command>` or
  `python -m tools release-ci <command>`; the installed user CLI remains
  `crossgrain <command>`.

## Repository script inventory and migration mapping

The former root `scripts/` tree has already been migrated; there is no root
`scripts/` directory in the current layout. The inventory at the migration
baseline is classified as follows:

| Previous material | Disposition / current location |
| --- | --- |
| Executable Python commands (`check_links`, `check_pixi_lock`, `lint_changed`, `lint_jinja`, `lint_repo`, `lint_staged`, `prose`, `release_ci`, `release_notes`, and the backlog/schema/tox validators) | Named Narthex commands in `tools/src/tools/commands/` and `tools/src/tools/app.py`; Crossgrain tasks invoke those commands. |
| Shared Python helpers (`scripts/_utils/`) | Importable library modules under `tools/src/tools/_utils/`; keep these out of command handlers when reusable logic is shared. |
| Python tests (`scripts/tests/`) | Migrated to `tools/tests/`; retain test modules as tests, not app commands. |
| `scripts/commit-msg/convco.sh` | Removed as a separate wrapper; Lefthook invokes the locked Crossgrain task directly. |
| `scripts/restore_isolock_profiles.sh` | Replaced by the explicit `restore-isolock-profiles` tools command. Keep `.isolock/bootstrap.sh` as shell-native environment bootstrap infrastructure. |
| Generated/third-party content, test-only helpers, and files not intended as user commands | Keep in their owning data, test, or tooling locations; do not mechanically expose them as Narthex commands. |

The current root task graph names the `tools/` command inputs, tests, manifests,
lockfiles, schemas, templates, and relevant policy files so that changes
invalidate the appropriate tasks. Repository lint discovery still includes
maintained `**/scripts/**/*` patterns for project-local scripts while policy
forbids reintroducing a root `scripts/` app, `tools/scripts/`, or
`.github/scripts/`. The tools import contract ensures command modules do not
reach back into app composition.

## Artifact context and environment inputs

An artifact-aware repository command may receive the existing public
`crossgrain.task_context.TaskContext` through Narthex `Depends`:

```python
def task_context() -> TaskContext:
    return TaskContext.from_env()

@app.cmd("release-notes")
def release_notes(context: TaskContext = Depends(task_context)) -> str:
    ...
```

Use this provider only for commands that consume declared task artifacts.
`TaskContext` exposes the declared input/output artifact contract; it is not a
container for task identity, arbitrary environment variables, CI state, or
secrets, and it is not a security boundary. A direct invocation of an
artifact-aware command without the Crossgrain variables should fail clearly
with the existing `TaskContextNotAvailable` guidance. Commands that do not
consume artifacts must remain independently usable.

Read non-artifact inputs through narrowly scoped Narthex `Option` values or
separate typed providers such as `CIEnvironment` and `ReleaseNotesEnvironment`.
Do not merge those values into `TaskContext`, log environment dumps, or include
secret values in validation errors. Do not trust context-provided paths without
the command's own expected-path and filesystem checks.

## Compatibility, safety, and validation plan

- Preserve the installed `crossgrain` command name, public flags/options,
  documented exit behavior, and human/JSON output intent. There is no Typer
  compatibility shim; compatibility is enforced by Narthex CLI tests and
  integration tests for command help and invocation.
- Keep repository task names and declared artifact names stable while changing
  the command implementation. Verify task inputs/cache keys include every
  relevant tool module, test, configuration, lock, schema, and template file.
- Run the Crossgrain CLI and service suites, `tools/tests`, import-boundary
  checks, repository policy tests, and representative task invocations in the
  locked Pixi environment. Preserve separate Python-version coverage from
  Narthex's developer CLI installation.
- Both Narthex apps remain `mcp=False`. Do not expose shell execution, task
  execution, workspace mutation, release/publish, or secret-bearing
  repository commands through MCP. Any future MCP surface requires a separate
  authorization, auditing, and threat-model design.
- Narthex performs command lifecycle and parsing; Crossgrain's existing planner
  and executor remain the only task orchestration mechanism. This command-app
  adoption adds no capability-plugin discovery or implicit graph tasks.

## Current implementation status and follow-ups

The installed CLI currently declares a direct Narthex `App`; its service and
adapter wiring remains in CLI composition modules, while services do not import
Narthex. The repository `tools/` app is packaged as `crossgrain-tools`, its
commands and tests are under `tools/`, and the prior root `scripts/` tree has
been removed. Task-level migration and app completeness are tracked separately
by TASK-46–TASK-48; this design does not silently close those implementation
items. The dedicated `crossgrain-tools` console script remains an explicit
TASK-46 acceptance item; `python -m tools` is the current checkout invocation.

The package/plugin architecture is tracked separately by TASK-49/doc-30. It
must preserve root `tools/`, keep Narthex out of the Crossgrain plugin loader,
and distinguish each package's monorepo `crossgrain.toml` from a consuming
repository's plugin activation configuration.
