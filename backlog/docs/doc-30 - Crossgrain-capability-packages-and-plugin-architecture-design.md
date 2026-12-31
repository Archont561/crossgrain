---
id: doc-30
title: Crossgrain capability packages and plugin architecture design
type: design
created_date: '2026-12-13'
---

## Status and intent

This is the design target for TASK-49 and the implementation guide for staged follow-ups. Decision-11 authorizes TASK-50's path-only move of the core to `packages/crossgrain` and an inert `crossgrain-github` scaffold. That authorization does not enable plugin discovery or extract GitHub-template behavior; TASK-51 tracks the immutable public context, API compatibility/lifecycle contract, and GitHub pilot. Crossgrain's optional capabilities remain separate from task orchestration. The repository-local Narthex app stays at root `tools/`; it is not automatically a Crossgrain capability package. TASK-55/doc-31 records a product target in which explicitly enabled plugins may provide typed workflow actions and data-only macro packs, compiled statically into the existing task DAG. This expands beyond TASK-51's GitHub-template pilot; TASK-55 later approved it as a staged follow-on, and TASK-68 implements the typed action slice described at the end of this document. Preserve immutable public context, disabled-plugin no-import, compatibility/collision rules, and no runtime graph mutation or second runner.

## Candidate repository layout

```text
.
├── crossgrain.toml                 # Monorepo workspace coordinator
├── packages/
│   ├── crossgrain/                 # Core workspace and task orchestrator
│   ├── crossgrain-release/         # Version groups and release commands
│   ├── crossgrain-docs/            # Project/workspace documentation generation
│   ├── crossgrain-github/          # GitHub contribution-template generation
│   └── crossgrain-templates/       # Optional shared rendering library, if justified
├── tools/                          # Keep repository-local Narthex app here
├── docs/
└── example/
```

The initial implementation has `packages/crossgrain` plus the inert
`packages/crossgrain-github` scaffold. The other directories shown are staged
candidates, not empty packages to create preemptively.

Each package under `packages/` should own Python packaging metadata, a Crossgrain project manifest (`crossgrain.toml`), an `.importlinter` contract, source, and tests. The root `crossgrain.toml` remains the workspace coordinator and lists package paths as projects. A package-local `crossgrain.toml` describes that package's monorepo project tasks; it is distinct from plugin activation/configuration in a consuming repository.

`tools/` remains at the repository root, with its existing `pyproject.toml` and `.importlinter`. Its task declarations may remain in the root workspace manifest or move into `tools/crossgrain.toml`; that choice must not move the directory into `packages/`.

## Candidate feature boundaries

| Current Crossgrain functionality | Candidate disposition | Boundary notes |
| --- | --- | --- |
| Workspace parsing, project/task models, graph, planning, execution, cache, adapters, artifact context, core CLI | Keep in `packages/crossgrain` | Core owns orchestration and a small stable plugin API; plugins must not import its private CLI/services. |
| `services/release.py`, release CLI, `ReleaseUnit`/`VersionManifest` configuration | `crossgrain-release` plugin | Release models currently live in core models; move/replace them with plugin-owned config so core does not import the release plugin. |
| `services/documentation.py`, docs CLI, built-in README/AGENTS/workspace templates | `crossgrain-docs` plugin | Uses workspace/project facts and the shared rendering/generation surface. |
| `services/github_templates.py`, GitHub template CLI/assets | `crossgrain-github` plugin | Keep destination allowlisting and planned-write/overwrite protections in the capability package. |
| `services/template_engine.py` and shared generation helpers | Decide whether to keep as a small public core surface or extract `crossgrain-templates` | Docs and GitHub generation share these facilities. Avoid a separate package unless there is a real independent reuse boundary. |
| Project/workspace validation, graph, project registration/mutation, task-script utilities | Initially keep in core | These are closely coupled to core manifest and artifact contracts; reassess only with a concrete consumer. |
| Root `tools/` app: repo lint/validation, Pixi/Isolock, release-CI glue | Keep in root `tools/` | It is repository automation using Narthex, not an automatically enabled Crossgrain plugin. |

This list is a candidate map, not a commitment to create a package for every row. In particular, the repository's release-CI glue in `tools/` is distinct from the reusable Crossgrain release/version capability.

## Plugin and task-graph boundary

- A capability package may register an explicitly named `crossgrain.plugins` entry point. Core discovers installed entry-point metadata but loads code only for plugins explicitly enabled by the consuming repository.
- Plugin identity, API compatibility semantics, duplicate-name behavior, load failures, and command namespace/collision rules must be specified before implementation.
- The plugin context should be small and public. Artifact `TaskContext` remains the declared-artifact contract; it must not be conflated with arbitrary process environment, repository identity, or a security boundary.
- CLI commands and graph tasks are separate contributions. A plugin's command decorator must not implicitly create a graph task. Task contributions, if supported, must be explicit declarations consumed by Crossgrain's existing planner/executor; plugins must not implement a second task runner.
- Plugin import contracts should permit public core APIs while forbidding imports of private core CLI/service internals and unintended plugin-to-plugin implementation imports.
- The consumer configuration location remains a design decision: the proposal's `[tool.crossgrain]` in `pyproject.toml` is Python-specific, while Crossgrain also supports non-Python workspaces configured by `crossgrain.toml`. Do not confuse consumer plugin configuration with package-local monorepo task manifests.

## Relationship to Narthex

Narthex remains the command-app framework used by the installed CLI and root `tools/` app where those choices are approved. Crossgrain's plugin system is a separate distribution/activation mechanism for optional Crossgrain capabilities. The plugin API should not duplicate Narthex's argument parsing or application lifecycle, and the Narthex tools app should not be moved or reclassified as a plugin package as part of this design.

## Design findings and recommendation (TASK-49)

These recommendations are grounded in the current source tree and are not code
moves or an implementation authorization.

### Feature boundaries

- **Core:** Keep workspace/project/task parsing, the public workspace view,
  planning, graph construction, execution, cache, adapters, artifact context,
  task-script utilities, and generic project mutation/validation in core. These
  establish contracts used across commands and tasks; do not split them merely
  to achieve small package sizes.
- **Release/version:** Keep the current implementation in core until a public
  plugin configuration seam exists. `ReleaseUnit` and `VersionManifest` are
  currently parsed as core models, and `ReleaseService` consumes them directly.
  If release/version is extracted, make its schema and models plugin-owned (or
  provide a versioned extension-data contract); core must not import the
  optional release package. This is a later candidate, not the first pilot.
- **Documentation and GitHub templates:** Treat these as separate opt-in
  capabilities (`crossgrain-docs` and `crossgrain-github`) if extraction is
  approved. Both currently consume `WorkspaceView`, generation plans, mutation
  plans, and `TemplateRenderer`; the docs capability also depends on project
  manifest validation. Keep those dependencies behind stable public core
  facades rather than importing private services across packages.
- **Shared template rendering:** Do not create a standalone
  `crossgrain-templates` distribution in the first migration. First identify a
  small supported rendering/resource API and keep it in core; it is shared by
  docs and GitHub templates, while a new package would add another release and
  activation dependency. Reconsider extraction only if external consumers or
  other plugins demonstrate independent reuse.
- **Project mutation and script utilities:** Keep in core. Mutation planning
  must remain centralized for safety and conflict handling. Generated script
  helpers are part of the artifact contract and should not be coupled to the
  general plugin context.

The candidate package names in the layout are therefore staged targets, not a
requirement to create three packages at once. Do not make Crossgrain's current
core install depend on the capability distributions once they are genuinely
optional.

### Plugin API and activation

- Discover `crossgrain.plugins` entry-point metadata without importing plugin
  modules. Read activation and plugin-owned settings from the root consumer
  `crossgrain.toml`, using a shape such as:

  ```toml
  [plugins]
  enabled = ["github"]

  [plugins.github]
  # capability-specific settings
  ```

  This works for non-Python workspaces as well as Python projects; a
  `pyproject.toml` location must not be the sole configuration source. Keep
  plugin settings as raw per-plugin mappings in core and validate them only
  when that plugin is enabled. Import and initialize only enabled plugins.
  Package-local manifests remain monorepo task configuration, not activation.

- Give each plugin a stable ID and declared major plugin-API version. Load
  enabled plugins deterministically by ID; reject duplicate IDs, incompatible
  API majors, and command collisions with a clear error naming the plugin.
  Missing/broken enabled plugins fail the Crossgrain invocation with actionable
  diagnostics; disabled plugins must have no import-time effect or optional
  dependency requirement.

- Use a small immutable public `PluginContext` containing the workspace root,
  parsed public workspace view, that plugin's configuration mapping, and
  narrowly scoped registration functions. Do not expose arbitrary environment
  values, private CLI/service modules, or claim that the context is a security
  boundary. Keep artifact `TaskContext` separate.

- Put plugin commands under a plugin-owned namespace. Let each enabled plugin
  contribute a command group through a small Crossgrain registrar adapter around
  the supported Narthex public API; do not expose Crossgrain's private Narthex
  app object or build a second command framework. Command registration is not
  task registration: adding a command must never mutate the task graph.

### Task-graph contributions

Do not enable dynamic plugin task contributions in the first plugin pilot; no
current candidate requires a second task-execution mechanism. If a concrete
capability later needs tasks, define an explicit declarative contribution
contract consumed before planning: task IDs are namespaced by plugin ID,
contributions are deterministic, and duplicate IDs or invalid dependencies are
configuration errors. The existing planner validates the combined graph and
the existing executor runs it. Plugins do not get a custom runner, and
registration/import side effects do not implicitly add tasks.

### Proposed workflow-action extension (TASK-58; design only)

Workflow actions are a proposed extension to TASK-51's plugin API, not part of the GitHub-template pilot and not an implementation authorization. They reuse the existing `crossgrain.plugins` entry-point group, activation table, API-major negotiation, immutable context, and enabled-only loading. Do not add a second plugin loader or a plugin-contributed task graph.

A workflow action is neither a Narthex CLI command nor a Crossgrain task declaration. It is a versioned, typed operation that a workflow author explicitly invokes; a GitHub `uses:` action or arbitrary local script is not a Crossgrain plugin action.

Each enabled plugin may register stable action IDs scoped by its plugin ID. IDs must be deterministic and unique within that plugin. The host rejects duplicate descriptors, missing/broken enabled plugins, API-major mismatch, unsupported platform, invalid schemas, and ambiguous action references before any workflow operation. The workflow reference is a `(plugin_id, action_id)` pair; plans and diagnostics include that identity and the action descriptor version.

The proposed descriptor contract includes:

| Descriptor field | Contract |
|---|---|
| Identity/version | Stable action ID, descriptor version, and required Crossgrain plugin API major. Namespaced by plugin ID; no implicit alias or last-registration-wins behavior. |
| Inputs/outputs | Closed typed schemas using the workflow type vocabulary; required/default semantics are explicit. Outputs are validated against the descriptor and the workflow job's declared outputs before dependents consume them. |
| Platform | Explicit supported OS/architecture constraints. An incompatible host fails during preflight, before side effects. |
| Effects | Declared workspace reads/writes and any external-process or network effects. These declarations aid validation, plans, and cache decisions; they are not OS permission enforcement. |
| Cache policy | Disabled by default. Reuse is permitted only with a versioned, complete deterministic fingerprint contract covering action/distribution version, resolved inputs, relevant context/read data, environment and dependency outputs. Unknown or undeclared effects force opt-out. |

Only a step that explicitly names a registered action becomes a static invocation node. The workflow compiler validates its typed bindings and explicit `needs`/step-order edges and records workflow/job/step provenance. Action code cannot add nodes, hidden dependencies, arbitrary scheduling, or a second executor; it runs through the existing Crossgrain planning/execution lifecycle and returns only declared outputs. Cache identity includes the stable action identity and descriptor version. A plan shows the resolved action identity, compatibility/platform result, effects, cache mode, and provenance without echoing sensitive values.

Plugins remain trusted local code with the caller's OS permissions. `PluginContext`, action contexts, and effect declarations are not a sandbox and do not confer or restrict secrets, GitHub API access, network access, process creation, or filesystem permissions. Crossgrain supplies no implicit secrets facility, hosted runner, remote downloading, or network service. The exact Python registration method names, descriptor JSON Schema, effect vocabulary, and fingerprint API remain implementation-ticket details after TASK-55 disposition.

### Migration and pilot

1. **Relocate the core and create the inert scaffold (TASK-50):** move the
   project to `packages/crossgrain` as a path-only change, preserving the
   `crossgrain` import name, distribution name, project ID, CLI behavior, root
   workspace coordination, and tests. Add only the independently buildable
   `packages/crossgrain-github` scaffold. Keep root `tools/` rooted and do not
   register plugins or extract behavior in this stage.
2. **Stabilize extension seams (TASK-51):** publish a genuinely immutable
   workspace snapshot/plugin context, immutable plugin settings, an explicit
   host/plugin API compatibility rule, deterministic registration and failure
   semantics, and the smallest supported template/resource and safe
   generation-plan APIs. Keep compatibility imports for existing public APIs.
3. **Pilot GitHub templates:** move the allowlisted template set, resource
   assets, and planned-write behavior into `crossgrain-github` only after the
   public facades are available. Preserve existing command behavior through
   explicit aliases and a documented deprecation window. Keep the package
   optional for core-only installations and enabled only by consumer config.
4. **Evaluate documentation next:** extract only after project-manifest
   validation and workspace facts are supported through public core APIs. Keep
   shared rendering in core initially.
5. **Evaluate release/version last:** first move release configuration ownership
   out of core models and define backwards-compatible manifest migration. Do
   not make core import or require `crossgrain-release`.
6. **Remove compatibility aliases only in a planned breaking release** after
   consumers have explicit plugin activation and dependencies. Do not bundle
   capability extraction into the core path relocation.

Decision-11 accepts only the initial path move and inert GitHub scaffold. Plugin
API implementation and feature extraction require the separate TASK-51 scope;
documentation and release package boundaries remain later decisions.

## TASK-68 implementation status

The later-phase action extension was explicitly approved and implemented in TASK-68. The public API is `WorkflowActionPort`, `WorkflowActionDescriptor`, and `WorkflowActionContext` in `crossgrain.api`, registered through the existing enabled-plugin `crossgrain_workflow_actions` hook. It shares the plugin entry-point loader, immutable `PluginContext`, plugin API-major check, deterministic plugin ordering, and disabled-plugin no-import rule; it does not create a second loader.

Workflow steps use `id`, `plugin`, `action`, and optional typed `with` bindings. Job outputs can reference a declared plugin step output with `from: {step: STEP_ID, output: NAME}`. Literals, same-job `job_input` references, and direct `needs` outputs are type-checked before execution; runtime action outputs are validated before they can be consumed. These action nodes compile into invocation-local task nodes and run through the existing `ExecutionService`; plan provenance is redacted and effect metadata is descriptive only.

Actions support the existing scalar/path workflow types, enum values, strict platform declarations, closed effects, and declared outputs. Paths must remain workspace-contained; path outputs must exist. The current action cache policy is intentionally **disabled-only** because typed action-output persistence and a complete versioned fingerprint are not implemented. Hook-trigger fan-out remains task-only under TASK-67 and does not accept action-bearing workflows. No GitHub `uses`, implicit secrets, sandbox claim, hosted runner, runtime graph mutation, or arbitrary scheduler was added. See [Workflow plugin actions](/docs/reference/workflow-actions) for the public usage contract.

## Later user direction: documentation workflows are presets, not a docs plugin

The earlier candidate map above proposed `crossgrain-docs` as a possible package. The user later directed that documentation-generation behavior be shared as copyable workflow presets instead of adding that plugin. For this repository's current follow-on, TASK-72 supersedes the `crossgrain-docs` candidate: use existing task/workflow primitives, let users copy and adapt workflow YAML, and keep `tools/` and its callers intact. The historical package map remains context only; it is not authorization to create a docs plugin. This decision does not remove or revise the existing `crossgrain-github` plugin.

## Superseding milestone target

The user later set a broader self-contained target in MILESTONE-6: no plugin system or optional capability packages, no `tools/` application, and the Crossgrain package returns from `packages/crossgrain` to the repository root. TASK-74 now owns command-by-command migration and removal only after parity/rollback gates. TASK-73 adds a built-in Lua workflow step and unified `crossgrain check`; GitHub-hosted workflows become thin Pixi callers. This later direction supersedes the candidate package architecture above for the final repository shape; historical plugin work remains only as transitional implementation evidence.
