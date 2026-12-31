---
id: doc-31
title: Workflow proposal disposition and staged backlog
type: specification
created_date: '2026-12-13T00:00:00Z'
---

## Status and source

This document records the repository backlog assessment of the consolidated
proposal *Crossgrain workflows, triggers, macros, plugins — and the repo changes
they imply*. It is a disposition, not a specification that authorizes the whole
proposal. Decision-12 accepts a few bounded slices and keeps the rest behind
explicit design and migration gates.

The attachment labels itself proposal-only and states a 2026-12-30 evidence
snapshot / source HEAD `6137b93`; both are later than the repository assessment
date 2026-12-13. Its fleet measurements and current-state claims are not treated
as independently verified facts or used alone to set priorities. Reproduce
those measurements from the named fleet inputs before using them to prioritize
fleet-wide work.

## Disposition by proposal area

| Proposal area | Backlog disposition | Existing or new record |
|---|---|---|
| Dependency honesty: direct PyYAML, optional watchdog, dependency checking | **Actionable implementation.** Fix the real YAML dependency boundary, retain a lean default install for watchdog, and make dependency drift detectable. Validate supported constraints against repository policy and current lock inputs rather than copying unverified pins. | TASK-52 |
| Cache file locking and duplicated atomic writes | **Actionable implementation, separately gated by parity tests.** Replace the in-house lock adapter only if cross-platform contention/timeout behavior is preserved; consolidate atomic-write code without broadening mutation semantics. | TASK-53; task-8 |
| Task event timing and basic output attribution | **Actionable first observability slice.** Add timestamps/duration and stable per-task attribution without requiring parallel capture, log replay, or an NDJSON compatibility promise. | TASK-54 |
| Native YAML workflows in `.crossgrain/workflows/` | **Design complete; phased scope approved for implementation planning.** Start with local task/shell workflows and explicit CLI invocation compiled into the existing DAG. No GitHub-hosted workflow execution or hosted permissions, OIDC, or artifact transport. | TASK-55; decision-12 |
| Local triggers, macros, staged files, and hook integration | **Contracts reconciled; phased scope approved.** Manual dispatch first, watch follow-on, plugin actions/macros as a later phase, and opt-in existing-Lefthook calls only; preserve doc-13/doc-15 contexts and all independent hook parity/rollback gates. No native hook installer or Lefthook removal is approved. | TASK-55; doc-8/doc-9/doc-12–doc-15 |
| Conditions / expression evaluation | **Reject the proposal's `simpleeval` direction.** Doc-14's structured predicates and no-expression-language boundary remain normative; workflow v1 adds no evaluator or general expression feature. | TASK-55 disposition; doc-14 |
| Plugin actions, macros, and local trigger sources | **Approved as a later phase after the core workflow pilot.** Enabled plugins may contribute typed action implementations and data-only macro packs that Crossgrain validates and compiles into the same DAG; they do not run a second scheduler or mutate the graph after compilation. This expands beyond TASK-51's GitHub-template pilot; TASK-51's base contract remains unchanged. | TASK-55 disposition; TASK-51; doc-30 |
| Parallel capture, grouped logs, cache-log replay, NDJSON | **Later stages, not included in TASK-54.** They add process-management and output compatibility surface; require measured need and a separate design/acceptance slice after basic attribution. | Deferred |
| Reusable fleet utilities, workflow importer/add/check, templates-first migration | **Deferred.** Candidate utility forms and pinning strategy need reproducible evidence and a working native workflow/action contract. Keep repository policy and product-specific release logic in leaf tools. | Revisit after TASK-55 and a pilot |
| Cron scheduling, remote cache, inference, tool provisioning, workflow secrets, TUI | **Not accepted.** Retain the proposal's stated non-goals; no tasks created. | Not planned |

## Reconciliation with existing designs

- **TASK-17/doc-12** specifies safe whole-argument argv placeholders. Proposal macros must not smuggle list values into shell strings, and change-context placeholders remain unavailable until their contracts are settled.
- **TASK-18/doc-13** distinguishes Git base, index, and working-tree state and protects incremental correctness. A generic `{changed_files}` or `{staged_files}` name must identify its exact source/context; index-context runs cannot silently reuse worktree cache results.
- **TASK-19/doc-14** specifies structured, constrained conditions and explicitly rejects arbitrary evaluators. The proposal's `simpleeval` expression syntax is a conflict, not an accepted refinement.
- **TASK-21/doc-15** is design-only and recommends opt-in native hook prototyping while retaining Lefthook until parity is explicitly approved. The proposal's later removal plan does not supersede that gate.
- **TASK-49/doc-30 and TASK-51** own plugin architecture and pilot boundaries. Plugin APIs must remain explicit, immutable, optional, and separate from Narthex and root `tools/`.

## Implementation sequence and gates

1. TASK-52: dependency declarations, strict YAML loading, optional watch extra, and dependency audit task.
2. TASK-53: cache locking / atomic-write consolidation with cross-platform regression evidence.
3. TASK-54: task timestamps/duration and basic attributed output, retaining current serial output behavior and postponing capture.
4. TASK-55: integrate the design-only slices, reconcile the authoritative docs, record the decision matrix and test scenarios, and obtain explicit maintainer disposition. **Completed:** `simpleeval` is rejected, doc-14 remains normative, and the accepted scope is phased.
5. The recorded disposition is translated into [MILESTONE-5](../milestones/milestone-5%20-%20Native-workflow-core-implementation.md): static schema/discovery, then compilation into the existing DAG, then manual CLI and the additive docs-task pilot. Watch follows the manual core; plugin actions/macros follow the core pilot. Plugin actions still reuse TASK-51. Git-hook installation/replacement retains doc-15's separate parity gate; `tools/` migration is incremental and parity-tested. No hosted GitHub workflow runner or fleet migration is implied.

No Lefthook configuration, current GitHub workflow, task selector, cache key, or public CLI behavior is to be removed as part of steps 1–4.

## TASK-55 integrated disposition (design only)

This section records the clarified product target and the explicit phased disposition captured below. The approved scope is for staged implementation planning, not blanket implementation authorization. Crossgrain is intended to discover and run local native workflows as a repository workflow runner, with reusable capabilities in later phases. It does not execute or translate `.github/workflows/*`, connect to GitHub webhooks, or implement GitHub permissions, OIDC, or hosted artifact transport. The existing planner/executor remains the only scheduler; workflow steps compile to its DAG.

Decision-12 remains the base boundary, with the additional staged scope explicitly accepted in the TASK-55 disposition table. TASK-51's plugin lifecycle and GitHub pilot are unchanged; plugin actions are a later extension using that foundation. Separate implementation tickets and the doc-15 hook-install/replacement gates remain required.

### Product positioning

The user's intended product is one declarative local monorepo automation surface: `crossgrain.toml` owns workspace/project/task facts and plugin activation; `.crossgrain/workflows/*.yml` owns named workflow compositions; plugins provide reusable typed operations so repositories do not re-author raw scripts for common jobs. AI agents may inspect, author, validate, plan, or invoke these declared operations, but Crossgrain does not include an agent loop or embedded model runtime.

Position Crossgrain as the repository workflow runner and capability composition layer—not a package/environment manager (Pixi/uv remain usable providers), not a package-manager-specific build accelerator (Turborepo/Nx are adjacent alternatives), and not an AI coding harness (Archon-class tools can sit above it). This is a target position, not a claim that Crossgrain currently matches those tools' maturity or caching/plugin breadth. The differentiator must be demonstrated through safe, explicit cross-project workflows and reusable capabilities rather than a claim to automate everything.

### Repository dogfood and `tools/` migration

The current dogfood repository has three ownership layers: root and project `crossgrain.toml` files declare task graphs; `tools/` is a Narthex app implementing repository-specific commands; Pixi provides locked environments. GitHub workflow files currently supply hosted triggers, runner matrices, artifact transfer, and publishing. The local Crossgrain target owns workflow discovery, validation, planning, and execution, but does not parse or execute `.github/workflows/*`.

Use the manual-only docs task workflow proposed under TASK-61 as the lowest-risk initial dogfood candidate after approval. Use root `check` as the broader composition/parity pilot only after that core path is proven; it fans out to repository policy/schema validation, package tests/build prerequisites, docs checks, dependency/config checks, and lint tasks. Use release as a later boundary test: the local build/notes/verification portion can be composed from tasks and only approved plugin operations; cross-platform hosted smoke matrices and external publishing remain outside this local runner unless separately approved.

Migrate existing `tools/` commands by category, not by copying Python into YAML: changed/staged/full lint and config validators become existing task references or repo-quality plugin actions; Jinja/link checks remain delegated tools; Isolock restoration remains an environment capability; release-note and release-CI helpers become release capabilities only after their TaskContext/artifact/output contracts and tests are ported. Delete the Narthex app only after all callers (Crossgrain tasks, Lefthook, CI/release paths) use approved replacements and parity tests pass.

### Workflow v1 and task-DAG relationship

- Native workflow YAML is discovered by default under `.crossgrain/workflows/*.yml` and `*.yaml`. The consuming workspace's root `crossgrain.toml` may add workflow directories under `[workflows].directories` and local macro directories under `[workflows].macro_directories`; these roots are additive, workspace-contained, and scanned deterministically. Workflow bodies have one canonical home: YAML files, not duplicated TOML definitions. Discovery makes workflows available to list/validate/plan/run; discovery alone never executes one. Crossgrain never discovers or executes `.github/workflows/*`.

- The proposed workflow shape has `schema_version: 1`, a stable `name`, typed top-level `inputs`, local `triggers`, and a `jobs` mapping. A job has `needs`, typed `inputs`/`outputs`, and ordered `steps`. The core TASK-56 step variants are existing task references (`task`) and explicit shell steps (`id`, required `shell`, literal multiline `run`). Enabled plugin actions (`plugin` plus typed `with`) and data-only macro invocations (`macro` plus typed `with`) are separate TASK-58/TASK-59 extensions approved for a later phase after the core pilot, not the initial core slice. GitHub `uses:` references, local GitHub action bundles, and remote actions are not plugin actions and are rejected.

- Crossgrain parses workflow YAML with the existing `crossgrain.services.yaml_loader.safe_load` (PyYAML safe loader with YAML 1.2 booleans and duplicate-key rejection), then validates structure against a versioned JSON Schema (Draft 2020-12), including unknown-field rejection and discriminated step variants. YAML comments are documentation only, not schema input; use schema `description` metadata for editor/help text. `ruamel.yaml` is unnecessary for read-only execution and is only a candidate if Crossgrain later edits workflow YAML while preserving comments/formatting. The installed core must declare `jsonschema` as a direct runtime dependency if it performs this validation. A second semantic pass resolves task/plugin/macro references, checks typed bindings and paths, expands macros, then validates cycles and dependency consistency before any side effects.

- Workflow jobs, macro expansions, task references, plugin actions, and shell steps compile into one invocation DAG consumed by the existing planner/executor; there is no second scheduler. `needs` edges and within-job step order become DAG edges, and existing task prerequisite edges are retained. Plugins register static typed action descriptors/implementations; only workflow-declared invocations become nodes, and plugins cannot mutate the compiled graph or schedule work at runtime. Missing references, duplicate step IDs, cycles, or ordering conflicts fail validation. Task references keep normal task identity/cache/environment behavior; plugin and shell steps get stable workflow/job/step identities and explicit cache policies. A task invocation belongs to one workflow job per run.

- A shell step must name a supported shell; there is no implicit host default. V1 shell names are `bash`, `sh`, `pwsh`, `powershell`, and `cmd`, each mapped to a fixed executable/argument profile (no arbitrary executable or flags):

  | `shell` | Executable | Fixed script invocation |
  |---|---|---|
  | `bash` | `bash` | `--noprofile --norc -e -o pipefail <script>` |
  | `sh` | `sh` | `-e <script>` |
  | `pwsh` | `pwsh` | `-NoLogo -NoProfile -NonInteractive -File <script>` |
  | `powershell` | `powershell.exe` | `-NoLogo -NoProfile -NonInteractive -File <script>` |
  | `cmd` | `cmd.exe` | `/d /c <script>` |

  Preflight fails clearly if the selected executable is unavailable; Crossgrain does not install it. The script is passed as a temporary `.sh`, `.ps1`, or `.cmd` file as appropriate, not concatenated into a command line; it runs from the workspace root unless an explicit workspace-contained `working-directory` is provided. Its exit status is the step result, and the temporary script is removed on completion/cancellation. Shell steps always execute and are not cacheable in v1; they cannot declare task outputs, though they may write to the workspace. These scripts are ordinary local code, not sandboxed.

- `run` content is literal shell source: no workflow-expression interpolation, templating, or implicit substitution. Typed values reach a shell step only through an explicit, validated `env` mapping whose values are literals or references to declared workflow/job inputs or direct `needs` outputs. Scalar values become environment strings, `paths` values use JSON encoding, names are validated and collisions rejected. No secrets facility is introduced. For task steps, values continue to use doc-12 whole-argument `argv` placeholders; never interpolate values into a legacy `command` string.

- A plugin action reference names an explicitly enabled, locally installed plugin capability with a published input/output schema, compatibility version, platform requirements, and declared effects/cache policy. Plugin code runs locally with the user's OS permissions; the plugin API is not a sandbox. No implicit GitHub API client, secrets, network access, or remote action downloading is provided. A plugin may offer functionality without requiring the workflow author to write a repository-specific script.

- A macro is a data-only, typed template over task, shell, and plugin steps. Macro parameters bind through typed reference objects, not string interpolation. Expansion is static before graph validation; plans show the expanded steps and macro provenance. Reject unknown inputs, type mismatches, duplicate generated IDs, recursive expansion, and hidden edges. Macro expansion executes no code; no RustPython, QuickJS, or general expression runtime is part of this target. Local macros and plugin-distributed macro packs may be considered, subject to explicit plugin activation.

- Input types are `string`, `boolean`, `integer`, `enum`, `path`, and `paths`. Enum values/defaults are schema data; no secrets, arbitrary objects, floats, expressions, or implicit coercion. Manual CLI values use repeated `--input NAME=VALUE`, split at the first `=`; repeat a name only for a declared `paths` value. Parse booleans as exact `true`/`false`, integers as base-10, enums by exact member; resolve relative paths from workspace root and reject escapes. Missing required, duplicate scalar, unknown, or mistyped inputs fail before side effects.

- A job output is a typed reference only to a declared named output of a task or plugin action owned by that job. Shell-step outputs are not supported in the initial design. `path` is one declared workspace-contained output path; `paths` is an ordered list. A consumer may bind only a direct `needs` job output, with exact type agreement.

- Values can reach task commands only through doc-12 whole-argument `argv` placeholders. `{job_input: "name"}` is one scalar argument; `{job_paths: "name"}` is an argument list. Plugin inputs use their registered typed binding schema; legacy `command` strings and shell source never interpolate values. Resolve bindings before execution. Cache identity must include resolved argv and all result-affecting inputs/context; plugin actions opt out unless they declare a complete, stable fingerprint contract. If a context has no stable fingerprint, disable reuse or fail validation. No existing cache format change is authorized by this design.

Illustrative shape (not implemented syntax):

```yaml
schema_version: 1
name: verify
inputs:
  profile: {type: enum, values: [fast, full], default: fast}
triggers:
  - id: manual
    type: manual
jobs:
  core:
    needs: []
    inputs:
      profile: {type: enum, from: {workflow: profile}}
    steps:
      - task: "core:build"
    outputs:
      bundle: {type: path, from: {task: "core:build", output: bundle}}
  app:
    needs: [core]
    inputs:
      core_bundle: {type: path, from: {needs: core, output: bundle}}
    steps:
      - task: "app:build"
      - id: smoke
        shell: bash
        env:
          PROFILE: {job_input: core_bundle}
        run: |
          echo "Running smoke checks"
          ./scripts/smoke.sh
```

A `run` block is the exact multiline script sent to the explicitly selected shell. Its `env` entries are typed references/literals validated before dispatch; workflow values are not substituted into script text. The example is illustrative only, and a `paths` environment value is JSON rather than shell-expanded word splitting.

- **GitHub-style actions:** not supported as workflow steps. The `plugin` step above is Crossgrain's separate, explicitly enabled capability mechanism. V1 rejects every GitHub-style `uses` field, including local action paths and remote references, with an explicit unsupported-feature error. A future local action-bundle format would require a separate reviewed extension and must not imply hosted action semantics or bypass plugin activation.
- Hosted-only fields (`runs-on`, GitHub secrets/permissions, matrix/strategy, remote actions, upload/download artifacts, hosted caches, service containers, hosted reusable workflows) are unsupported and must fail with the exact field/path. No success-shaped stubs, automatic importer, or local execution of `.github/workflows/*`.

### Focused core-workflow outcomes (TASK-56 / TASK-57; design only)

These decisions closed the focused discovery/planning and context/condition design slices before TASK-55 recorded maintainer disposition. MILESTONE-5 now implements the approved manual task/shell core; it does not change the existing designs, which remain normative for their domains: [doc-12](doc-12%20-%20Safe-task-argv-and-placeholders-design.md) for argv safety, [doc-13](doc-13%20-%20Incremental-file-scoped-task-execution-design.md) for change contexts and file selection, and [doc-14](doc-14%20-%20Declarative-task-conditions-design.md) for task conditions and skip propagation.

#### Discovery and configuration precedence

- Discover the default `.crossgrain/workflows/` root plus any roots listed in `[workflows].directories` in the consuming workspace's root `crossgrain.toml`. Configured roots are additive, relative to the workspace root unless explicitly absolute-and-contained, and must resolve inside the workspace. Overlapping roots are normalized and deduplicated; files are considered in lexical path order.
- Workflow `name` is the workspace-wide identifier. Duplicate names, including collisions across roots, are validation errors naming both files; there is no last-directory-wins override. Duplicate declarations in one workflow are schema/semantic errors.
- Root `crossgrain.toml` controls workflow/macro discovery roots, explicit macro-pack allowlisting, and plugin activation, not workflow bodies or per-run input values. Resolve inputs as: validated CLI `--input NAME=VALUE` overrides that workflow input's declared default; otherwise use the workflow default; otherwise a required input is an error. Unknown names, duplicate scalar assignments, invalid types, and missing required values fail before side effects. `paths` accepts repeated CLI assignments and preserves their order; absence is not silently converted to an empty list.
- Discovery/listing never dispatches work. Execution requires an explicit workflow invocation. `plan` and `run --dry` use identical discovery, input resolution, validation, and DAG compilation.

#### Schema and validation boundary

- Version 1 has a stable workflow name, typed workflow inputs, local trigger declarations, and a jobs mapping. Jobs have `needs`, typed inputs/outputs, and ordered steps. TASK-56 defines only existing task references and explicit literal shell steps; plugin actions and macros remain reserved for TASK-58/TASK-59.
- Types are `string`, `boolean`, `integer`, `enum`, `path`, and `paths`; no floats, arbitrary objects, expressions, secrets, or implicit coercion. `path`/`paths` values are resolved from the workspace root and must remain contained after symlink resolution. A `paths` input can be empty only when an explicit default supplies `[]`; when a list is expanded into task argv, use doc-12's explicit `on_empty` contract (error by default; no implicit pass or skip). In shell `env`, `paths` is JSON, never shell word splitting.
- Parse with Crossgrain's strict safe YAML loader (duplicate keys rejected), then validate against a versioned, closed JSON Schema. A semantic pass resolves task keys, typed references, declared outputs, workspace-contained paths, `needs`, duplicate IDs, and cycles. Only after all static validation succeeds may a plan be compiled; every core step and prerequisite edge is represented in the existing Crossgrain DAG. No second scheduler or runtime graph mutation is introduced.
- A core implementation that validates with JSON Schema must declare the validator as a direct runtime dependency of the Crossgrain distribution; it must not accidentally rely on `tools/`, test extras, or the docs environment. TASK-62 implemented this using the bundled `packages/crossgrain/src/crossgrain/schemas/workflow-v1.schema.json` resource and direct `jsonschema>=4.23,<5` dependency.
- Reject unknown fields and unsupported GitHub-hosted fields (including `uses`, `runs-on`, matrix/strategy, permissions, secrets, artifacts, and hosted caches) with a path-specific diagnostic. Shell steps require a named supported shell; there is no implicit host shell, interpolated `run` text, arbitrary executable/flags, or implicit working directory outside the workspace. Validate shell availability and all references before the first operation.

#### Context, bindings, and conditions

- Keep `task.inputs`, `affected_tasks`, `affected_files`, and change-source contexts distinct exactly as specified in doc-12/doc-13. Bind values structurally: task argv uses whole-argument placeholders, shell receives only explicit validated environment bindings, and no value is interpolated into shell or legacy command text.
- `git-base`, `git-merge-base`, `git-index`, `working-tree`, and `explicit` retain their doc-13 source and content-provenance rules. In particular, `git-index` execution requires an exact isolated index snapshot (including partially staged blobs); if it is unavailable, fail rather than read worktree bytes. Deleted paths remain lexical change records and are not dereferenced as argv inputs. Renames retain old and new paths unless an explicit projection says otherwise.
- Cache identity includes the selected context and its provenance, exact visible content digests, statuses/paths, resolved argv, declared inputs, environment, and dependency outputs. Identical path strings from different contexts must not share a cache result. Unknown or unavailable comparison data is an error or an explicitly selected conservative full-run; it is never an empty delta.
- Workflow v1 adds **no job-level or step-level `if`/expression language**. A task step preserves that task's existing doc-14 `when` behavior; conditions are structured task-local predicates only. Validate condition structure before side effects; evaluate at the existing post-prerequisite/pre-cache decision point. A false task condition is `skipped`, not success/cache; required dependents block by default. Plan may show only a provisional/read-only condition result and must label environment-dependent results. No `simpleeval`, arbitrary evaluator, or workflow-input expression is allowed.

#### Required design regression scenarios

- Discovery is deterministic across default and configured roots; duplicate workflow names fail with both paths; discovery/list does not execute anything; workflow defaults are overridden only by explicit CLI values.
- Safe-YAML duplicate keys, unknown/hosted fields, invalid types/defaults, unknown task/output references, mismatched bindings, duplicate IDs, invalid `needs`, and cycles fail before any task or shell side effect. `plan` and `run --dry` resolve the same values and DAG.
- A partially staged file is read from the exact index snapshot while an unstaged edit to the same path is excluded; dirty checkouts never substitute worktree bytes for `git-index` or `git-merge-base`. Missing/shallow Git objects, unmerged indexes, or missing provenance fail closed.
- Empty deltas do not silently mean “no work”; list expansion follows its declared empty policy. Deleted files are never dereferenced, renamed old/new names are retained, and spaces, newlines, Unicode, leading dashes, NUL, and escaping symlinks exercise the path/argv boundary.
- The same path under different context IDs/content snapshots yields distinct cache identity. False conditions are evaluated after successful prerequisites and before cache/command effects; skipped producers block required consumers and do not adopt stale outputs.

TASK-62 resolved the schema resource location and direct validator constraint. Remaining implementation details—especially DAG/executor integration and CLI presentation/naming—are assigned to TASK-63 and TASK-64 in MILESTONE-5. The focused design closures did not themselves create implementation tickets.

### Focused extension outcomes (TASK-58 / TASK-59; design only)

These contracts are approved as a later phase beyond TASK-51's base lifecycle and GitHub pilot. TASK-58's authoritative plugin architecture details are in [doc-30](doc-30%20-%20Crossgrain-capability-packages-and-plugin-architecture-design.md); this section defines how those actions and data-only macros compose in the proposed workflow format. Approval of this phase does not create implementation tickets or change TASK-51.

#### Workflow plugin actions

- Reuse the TASK-51 enabled-plugin entry points, stable plugin IDs, API-major compatibility, deterministic registration, immutable public context, and disabled-plugin no-import behavior. Do not add a second loader. A workflow action is a namespaced `(plugin_id, action_id)` operation, not a CLI command, task declaration, GitHub `uses:` action, or shell script.
- Each action descriptor declares a stable action ID/version, required host API major, closed typed input/output schemas, supported OS/architectures, declared workspace/external effects, and cache policy. Duplicate action IDs within a plugin, missing/broken/incompatible providers, unsupported platforms, invalid schemas, unknown inputs/outputs, and command namespace confusion are validation errors with plugin/action identity in diagnostics.
- A workflow step must explicitly name the plugin and action and bind inputs with typed reference objects/literals. Outputs must match both the action schema and the workflow job's declared output contract. Only direct `needs` outputs and explicit in-job ordering create graph edges; hidden dependencies and runtime graph mutation are rejected.
- Each invocation becomes one static node with workflow/job/step provenance in the existing DAG. It executes through the existing Crossgrain plan/execution lifecycle; plugins cannot schedule child tasks, add arbitrary nodes/edges, or provide a second executor. Plans show action identity/version, compatibility/platform/effect declarations, and cache mode without exposing sensitive values.
- Cache reuse is disabled by default. It is permitted only when the action declares a versioned complete fingerprint contract that includes plugin distribution/action versions, resolved typed inputs, context/read-data digests, relevant environment and dependency outputs. Undeclared or unknown effects opt out. Effect declarations are diagnostic/cache metadata, not permissions.
- Plugins are trusted local code with the caller's OS permissions; neither Pluggy nor action context is a sandbox. Crossgrain grants no implicit secrets, GitHub API, hosted-runner, network service, or remote-download facility. Exact registration method names, effect vocabulary, and fingerprint API remain implementation-ticket choices.

#### Data-only workflow macros

- Local macro files live by default under `.crossgrain/macros/*.yml` and `*.yaml`; `[workflows].macro_directories` may add workspace-contained roots. A local reference has a stable `local/<name>@<version>` identity. Plugin-provided macro packs are separate static data in an enabled plugin distribution; they require both plugin activation and an explicit exact pack ID/version in `[workflows].macro_packs`. No pack is fetched or installed implicitly, and no floating version is resolved at runtime.
- A macro is a versioned data template with a stable ID, typed parameters/defaults, ordered steps, and optional declared outputs. Its step vocabulary is limited to existing task references, literal explicit-shell steps, and approved TASK-58 plugin actions; nested macro calls may compose only through statically resolvable references. A macro can expand only inside its calling workflow job; it cannot declare workflows, triggers, hidden job dependencies, global defaults, or out-of-job edges.
- Parameter binding uses typed reference objects for macro parameters, workflow/job inputs, direct `needs` outputs, or visible prior step outputs. Substitution occurs only at typed data nodes—never by string interpolation. Unknown or missing parameters, mistyped values, unsupported step kinds, undeclared outputs, or workspace escapes fail before execution.
- Expansion is deterministic and complete before semantic DAG validation. Each invocation requires a stable step ID; generated child IDs are namespaced by that invocation and checked for collisions/length limits. Explicit job/step order and declared references become visible DAG edges; no hidden dependency is inferred. Recursive/cyclic macro calls are rejected with the full expansion chain. Plans show expanded steps, stable generated IDs, macro source/pack/version provenance, and bindings.
- Macro bodies cannot contain Python, JavaScript, shell-as-template, arbitrary expressions, environment interpolation, or executable plugin code. Plugin code is only invoked by a separately typed action step. Macro packs are data, not a sandbox or permission boundary.
- Required adversarial scenarios: unknown/missing/defaulted parameters; scalar/list type mismatch and forbidden coercion; duplicate generated IDs; recursive or cyclic pack references; disabled/missing provider or unpinned pack version; unsupported action/step type; hidden edge attempts; and plan provenance parity after expansion.

No action or macro code is implemented by these design tasks. TASK-55 disposition accepts plugin actions and data-only macros as a later phase after the core pilot; implementation tickets still need to be proposed separately and must preserve the contracts here. TASK-58/TASK-59 alone did not grant approval; the explicit disposition is recorded in the review matrix below.

### Trigger/event lifecycle (TASK-60; design only)

The following staged local behavior is approved in principle and must integrate with doc-13 (incremental selection), doc-15 (native Git hooks), and the existing `WatchService`. This records scope disposition, not authorization to add trigger infrastructure or change hook installation.

#### Manual dispatch and lifecycle boundary

- Discovery/list/validation never dispatches. A caller must explicitly name a workflow for `workflow plan`, `workflow run`, or foreground `workflow watch`; opening a repository, discovering a file, enabling a plugin, or installing an unrelated tool has no execution side effect. No prompts: missing/invalid inputs fail in preflight.
- The dispatch pipeline is ordered: discover → strictly parse/schema-validate → resolve workflow/input/action/macro references → match exactly one trigger request → compile/validate the static plan and context → execute through the existing executor. `plan` and `run --dry` stop after plan compilation, perform no operation or hook mutation, and share the same canonical plan inputs. Preflight failure emits a diagnostic and no workflow/task execution lifecycle events.
- A trigger request is an immutable value containing source/kind, UTC observation time, workspace identity, target workflow, and a closed typed payload. It is input to planning, not an event-bus message. Workflow lifecycle observations are `workflow.started`, `workflow.succeeded`, and `workflow.failed`, with stable invocation IDs and workflow/source provenance. Emit `started` only after all validation/context preflight succeeds, then exactly one terminal observation after task outcomes settle; validation/plan-only calls emit neither. Existing task lifecycle (`TaskEvent`: run/cached/done/failed/blocked, full task key) remains authoritative; job status is derived, not separately scheduled. Preserve current text/child stdio behavior in default serial execution. Redact sensitive input values in plans and diagnostics.
- Failure propagation follows the existing executor: a failed required node blocks dependents and yields a failed workflow result; cancellation propagates through the existing cancellation path and is reported as failure/cancelled according to the established execution result, never as success. Do not add trigger retries, queue persistence, parallel fan-out, or a new event bus.

#### Foreground filesystem watch

- Include an explicit foreground workflow-watch mode as a follow-on in the approved local scope, reusing the existing `WatchService`, event adapter, debounce/coalesce/reconcile, and cancellation behavior. It is a caller-controlled command; no daemon/service/IPC is introduced. Watch declarations identify their workflow and may use only closed structural path/task selectors already represented by doc-13; arbitrary predicates/expressions and implicit Git state are excluded.
- Existing `WatchEvent` values (`created`, `modified`, `deleted`, `renamed`, `overflow`) remain adapter observations. Reconcile a burst into at most one `watch.changed` trigger request per workflow/invalidation window. Matching uses sorted workspace-relative POSIX paths and fixed include/exclude semantics; rename retains both old/new names. Deletions are path records, not readable files. Do not infer an empty delta from unreadable/overflowed state.
- Overflow or lost event history forces conservative invalidation/full workflow plan/run, or a clear failure if safe full-run semantics are unavailable; never silently treats it as no changes. A change arriving during a run is retained as pending and causes a later reconciled dispatch, not an overlapping run. Cancellation stops the active workflow through the existing cancellation path and does not discard unprocessed changes. The existing `crossgrain run --watch` task-selector contract remains unchanged; workflow watch may not fork its own scheduler.

#### Git-hook mapping and hard gate

- Git-hook trigger mapping is opt-in through the existing hook-manager/Lefthook path only. This design defines dispatch mapping, not hook installation, replacement, ownership transfer, a registry, or Lefthook removal. Existing hook definitions continue to own whether and when the CLI is called. Approved mapping event kinds are `git-hook.pre-commit`, `prepare-commit-msg`, `commit-msg`, and `pre-push`; each mapping explicitly names a workflow and fixed payload fields, without shell-expression matching or implicit fan-out.
- `pre-commit` must consume the exact staged-index snapshot/identity required by doc-15 and doc-13, including partial-staging behavior. No working-tree fallback is allowed. If exact index bytes/context cannot be obtained or verified, fail clearly before running workflow steps (or retain an already-approved isolated staged checker). Other hook contexts must declare their source/context rather than inheriting unstaged/staged semantics implicitly.
- Any future installer/replacement remains separately blocked on doc-15's explicit opt-in, ownership and rollback contract, disposable-repository install/update/uninstall tests, Lefthook parity, staged-index isolation, cross-platform/cancellation/failure parity, and explicit maintainer approval. Manual or watch approval cannot satisfy or waive those gates. Existing Lefthook remains in place absent that review.

#### Matching, deferred callers, and test scenarios

- Match only an explicit workflow target and compatible trigger kind; filter matching is deterministic, typed, and structural. Sort candidate declarations by stable workflow/trigger identity for diagnostics. If a request ambiguously matches multiple workflows, fail with all matches; do not silently choose one or fan out. A CLI invocation names its target directly. Timers may call the CLI externally; no built-in timer service, daemon/IPC, process/service listener, GitHub webhook, hosted trigger, or remote runner is included.
- GitHub Actions events/webhooks, `.github/workflows/*`, OIDC, hosted permissions/secrets, hosted artifacts, and remote actions remain unsupported. Crossgrain neither scans nor executes those workflow files.
- Required adversarial scenarios: discovery without dispatch; invalid workflow/input/plugin/macro preflight produces no execution events; plan/dry-run parity and no side effects; multiple-trigger ambiguity and stable diagnostics; watch burst coalescing, rename/deletion records, overflow fallback, change-during-run retention, cancellation and failure propagation; exact staged-index/partial-staging preservation and refusal to fall back to working-tree bytes; hook failure/rollback/parity gates remain outstanding without review; timer as external CLI invocation; and rejection of daemon, webhook, hosted, or implicit hook installation requests.

No trigger registry, daemon, second event bus/scheduler, hook installer, or hook replacement is implemented or authorized here. Manual/watch dispatch and Git-hook installation/replacement are separate review decisions; the latter remains subject to every doc-15 parity and maintainer-approval gate.

### Non-interchangeable file/change contexts

`task.inputs` are declared glob dependencies, not a change delta. `affected_tasks` are task keys selected by the existing selector service, not files. `affected_files` is a task-scope projection, not a source. These contracts are distinct:

| Context | Exact source/meaning | Content view | Unknown/unavailable behavior |
|---|---|---|---|
| `task.inputs` | Declared globs relative to task cwd, used for fingerprint/watch/affected matching. | Existing matched files in task execution workspace. Existing `{inputs}` argv placeholder is not a delta. | Path/unreadable-input safety error; never infer changed files from empty matches. |
| `git-base` | Explicit `REF^{tree}` to current worktree view, including staged/unstaged tracked edits and non-ignored untracked files; this preserves `crossgrain affected --base REF`. | Current worktree content. | Invalid base/incomplete Git data errors unless caller explicitly opts into doc-13 full-run fallback. |
| `git-merge-base` | Unique `git merge-base REF HEAD` commit tree to `HEAD` commit tree; excludes index/worktree/untracked. Multiple best merge bases, shallow/missing objects, or no base are errors (choose explicit `git-base` instead). | `HEAD` snapshot. Content-consuming execution requires that snapshot to be materialized; otherwise reject a dirty checkout rather than read worktree bytes. | Never substitute raw `REF` or worktree comparison; only an explicit full-run fallback is allowed. |
| `git-index` | `HEAD` tree (canonical empty tree before first commit) to `git write-tree` for the current index; includes staged adds/modifications/deletions only, excludes unstaged and untracked. | Exact index blob/mode snapshot, including partially staged contents, not worktree paths. | Unmerged index or unavailable blob/snapshot errors; never fallback. Execution waits for isolated snapshot support. |
| `working-tree` | Current filesystem vs task's last-success baseline (doc-13), not Git. Staged status is irrelevant; matching untracked files and deletions count. | Live workspace, rechecked/rehash after run; mid-run changes remain pending. | Missing/corrupt baseline => full run; failed run cannot advance it. |
| `explicit` | Caller-provided paths with declared provenance; no Git lookup. | Caller owns content provenance; Crossgrain still enforces workspace path safety. | Missing provenance or invalid paths error; no inferred source. |

The `affected --base` command remains `git-base`, never `git-merge-base`. Change records use `context_id`, base/tree or baseline identity, sorted/deduplicated workspace-relative POSIX paths, and statuses `added`, `modified`, `deleted`, `renamed` (old/new), or `unknown`. `affected_files` intersects change records with a task's explicit incremental scope; invalid without that scope. `affected_tasks` is the separate task-selection projection.

Doc-12 whole-argv list syntax is exact: existing `{inputs}` means task inputs; `{affected_files: {context: "git-base", statuses: [added, modified], on_empty: error}}` projects changes through declared incremental scope; `{change_files: {context: "git-merge-base", statuses: [added, modified], on_empty: error}}` returns raw context path records. Context is required. `statuses` is a closed set. Existing paths become native absolute paths as individual argv values after snapshot containment checks. Deleted entries are lexical workspace-relative POSIX data and cannot be dereferenced. Renames preserve both names unless the consumer explicitly requests delete-plus-add projection. Preserve spaces, newlines, Unicode, leading dashes, and shell characters; reject NUL, invalid encoding, outside-workspace and escaping symlink paths. Use `--` only as an explicit argv item.

Empty list defaults to `error`; `pass` must be explicit. `skip` is legal only with doc-14's explicit skip contract and propagation. Deleted-only records are passed only when explicitly requested. A context identity (source, base/tree/index ID/baseline snapshot, statuses/paths, exact visible content digests, resolved argv, declared input/environment/dependency digests) must enter cache identity. `git-index` reuse is disabled by default until exact bytes and identity are fingerprinted (doc-15). No silent context fallback; unavailable data is `error` or an explicitly selected conservative full run.

### Conditions, plugins, and migration boundaries

- TASK-55 rejects proposal `simpleeval`. Doc-14's structured grammar remains normative: `files_exist`, `any_files_exist`, `env_present`, `env_equals`; top-level AND; explicit `all`/`any` groups (non-empty, max documented depth). Values are typed string lists/maps; unknown keys, wrong types, empty groups, invalid globs and workspace escapes are errors. No `not`, shell, Python evaluator, arbitrary functions, or expression dependency.

- Evaluate conditions only when task prerequisites succeed, after environment preflight, before cache lookup/command side effects. Plan-time file checks are read-only/provisional; environment checks are labeled. Watch re-evaluates after coalesced change. False means `skipped`, not success/cache; required dependents block by default. `--fresh` affects cache only. Git conditions stay out of workflow v1 until they name a context and unknown-data fallback.

- Plugins may provide statically registered, namespaced workflow action types and optional data-only macro packs after the TASK-51 contract is expanded and explicitly approved. Plugin metadata discovery must not import disabled plugins; only enabled plugins load. Inputs, outputs, compatibility, collisions, supported platforms, effects, and caching policies are validated before planning. Plugins do not mutate the graph after compilation, add arbitrary dependencies, install hooks, or create a second runner. Their local code is trusted code with the caller's OS permissions, not a sandbox.

- **TASK-55 disposition — future Lua design via `mlua`:** the maintainer requests a separate design-only review of a separately declared executable Lua step, with `mlua` as the candidate Rust embedding/runtime layer. Lua is explicitly out of workflow v1 and is distinct from TASK-58 plugin actions and TASK-59 data-only macros. If considered, the workflow must declare the Lua step, typed inputs/outputs, dependencies, and effects statically; Lua control flow may compute within that node but cannot add DAG nodes, schedule tasks, or create hidden dependencies. Any `crossgrain` globals must be an explicitly designed, narrow host API with structured access to declared inputs/context and declared outputs, not ambient access to the executor or an implicit capability grant. Lua code is trusted local code with caller OS permissions; restricted libraries must not be advertised as a security sandbox. A future Lua design must resolve whether embedded execution is worth a Rust/mlua component in the Python distribution versus a plugin action or external Lua process, plus Lua/runtime version policy, enabled libraries and host API, packaging across supported platforms, error/timeout/cancellation behavior, output validation, and cache policy. Default to no caching unless a complete deterministic fingerprint can include script bytes, runtime/bindings, declared inputs/context, and dependencies. Do not prototype, add dependencies, or create implementation tickets from this proposal alone. If a separate Lua design is commissioned, cover unsupported/missing runtime and platform packaging, invalid/missing typed bindings, undeclared outputs and type mismatches, attempted graph/task access, library/API exposure, script/runtime fingerprint changes, cancellation/timeout, and deterministic error/stdio reporting; these are review scenarios, not implementation authorization.

#### TASK-61 — staged root `tools/` disposition (design only)

The inventory below was checked against `tools/src/tools/app.py`, `tools/src/tools/commands/`, root `crossgrain.toml`, `lefthook.yml`, and `.github/workflows/*`. The task names are current Crossgrain task wrappers; the Python implementation remains in `tools/` today. A task wrapper around `python -m tools` is not itself a migration.

| Narthex command | Current task/caller | Proposed owner and disposition |
|---|---|---|
| `restore-isolock-profiles` | Explicit local CLI; no root Crossgrain task | Keep as a deliberate Isolock/Pixi environment capability. Restore operates outside ordinary task execution and can fetch/materialize environments; do not run implicitly as a workflow step. |
| `release-notes` | `release-build` | Candidate release capability only after approval. Preserve declared `TaskContext` inputs/outputs, tag/ref checks, changelog bytes, and distribution validation. |
| `backlog-config-check` | `backlog-config-check` | Existing task calls repository-specific schema/cross-field validator. Keep as a task/tool until an approved repo-quality owner is chosen; do not copy validator code into YAML. |
| `tox-config-check` | `tox-config-check` | Existing task calls repository-specific tox parser/schema validator. Same disposition as backlog validation. |
| `lint-repo` | `lint-repo`; also `check`, CI, and local tooling | Keep as an aggregation of existing delegated linters and repository checks. A workflow may compose approved task references, but replacing the Narthex aggregator requires equivalent discovery, output, and exit-code behavior. |
| `lint-changed` | `lint-changed`; used by CI changed-file gate | Keep GitHub event parsing, conservative full-tree fallback, docs-only output, and skill-lock exclusions with the current CI/tool owner. It is not a generic local workflow trigger. |
| `lint-staged` | `lint-staged`; Lefthook pre-commit | Keep the index-snapshot implementation until an approved replacement proves exact staged bytes, partial staging, rename/deletion and symlink behavior, and no working-tree fallback. This is a hard safety boundary, not a glob substitution. |
| `check-links` | `links` | Delegate to lychee through the current task/tool integration; preserve external-link policy and offline staged-link checks. No reusable Python capability is justified by this command alone. |
| `lint-jinja` | `jinja-lint` | Delegate to `djLint` through the current task/tool integration; retain its explicit Jinja profile and template selection. |
| `json-schema-check` | `json-schema-check` | Existing repository schema meta-validator task. Keep implementation with its direct runtime dependencies and schema discovery; workflow YAML only selects the task. |
| `release-ci output-commit` | `release-ci-build`; GitHub release workflow | Keep as hosted workflow glue writing the exact build commit to `GITHUB_OUTPUT`; it is not a local-runner capability. |
| `release-ci verify` | `release-ci-verify`; GitHub release workflow | Keep in the hosted release path until a release capability is approved and preserves tag/commit, repository, artifact-name, and checksum validation. |
| `release-ci conda-build` | `release-ci-conda-build`; GitHub release workflow | Keep `rattler-build` as a delegated build tool in hosted release CI; do not install/build/publish implicitly from a local workflow. |
| `release-ci smoke` | `release-ci-smoke`; Linux/macOS/Windows release matrix | Keep the cross-platform isolated-wheel smoke test in hosted release CI. Preserve its venv, install, CLI-help, and import checks. |
| `release-ci publish-github` | `release-ci-publish-github`; GitHub release workflow | Keep credentialed GitHub publishing in the existing hosted workflow with its current protected permissions and verification gates. |
| `release-ci publish-prefix` | `release-ci-publish-prefix`; GitHub release workflow | Keep Prefix publishing in the existing hosted workflow with its OIDC/environment boundary and attestations. |

#### Adoption phases and pilot boundary

1. **Preserve the baseline.** Keep every command, existing Crossgrain task wrapper, Lefthook job, GitHub workflow caller, test, and release path unchanged. Current CI, hosted matrices, artifact transfer, deployment, and publishing remain owned by `.github/workflows/*`.
2. **First local dogfood candidate, after the approved workflow core is implemented:** add a manual-only, additive workflow made solely from existing read-only docs task references (candidate: `docs:typecheck`, `docs:css-test`, and `docs:prose`). It has no plugin action, macro, shell, watcher, Git-hook, timer, network trigger, workflow mutation, or publishing step. Its acceptance is plan/dry-run parity plus output/exit-status parity with the same tasks invoked directly; it does not replace any current CI job or Narthex command.
3. **Capability-by-capability follow-up, after the core pilot and separate ticketing:** select an owner for reusable repository-specific behavior (existing task, approved capability, or delegated tool), then migrate one caller at a time. The staged-lint/change-context commands are not eligible until exact index/event provenance and selector parity are proven. Do not treat a workflow that merely calls `python -m tools` as migration.
4. **Release boundary:** no release, deployment, GitHub Actions, artifact-transfer, Conda/PyPI/Prefix/GitHub publishing, or credentials move into local workflows. A later release-capability design must preserve hosted workflow permissions, environments, OIDC, tag/ref checks, artifacts, smoke matrix, rollback, and recovery paths. TASK-61 grants no such approval.
5. **Removal last:** delete the Narthex app only after every direct caller and import is inventoried and migrated, the old/new paths pass the parity gates below, and maintainers approve removal. Keep the old entry points available during rollout so rollback is a config/caller reversion, not a code reconstruction.

#### Required parity gates and measurable evidence

- **Caller/ownership closure:** inventory and search all `python -m tools`, `crossgrain run` task wrappers, package tests, Lefthook jobs, CI/docs/release workflows, and developer instructions. Every caller has a named owner and an approved replacement or explicit retained status; no silent orphaning.
- **Tests and results:** retain all current `tools/tests` coverage and add caller-level comparison tests before replacing behavior. For equivalent fixtures, assert exact exit status, meaningful stdout/stderr and declared artifacts; no unexplained behavior differences. Cover missing dependencies, cancellation/failure, and safe diagnostics.
- **Changed and staged selection:** compare changed-file event handling against base-range data including missing event/base fallback to full lint; for staged flows cover partial staging, staged/unstaged divergence, spaces/newlines/Unicode/leading dashes, add/delete/rename, symlinks, and ensure index and worktree are not mutated. Never substitute working-tree bytes for a requested index snapshot.
- **Outputs and release artifacts:** preserve docs-only CI output, exact `GITHUB_OUTPUT` commit value, TaskContext input/output declarations, changelog content, wheel/sdist/Conda filenames and checksums, artifact paths, tag-to-commit verification, and publication/recovery behavior.
- **Hook and CI parity:** run existing Lefthook pre-commit, commit-msg, and pre-push groups plus CI changed-file/full-fallback cases on supported platforms. Do not install/replace hooks or remove Lefthook under this task; doc-15's separate disposable-repository, staged-index, rollback, platform, and maintainer-approval gates still apply.
- **Release and rollback evidence:** rehearse the hosted release workflow without publishing, preserve cross-platform smoke results and protected credential boundaries, and demonstrate reverting to the retained commands/tasks without losing artifacts or the ability to recover a release. No release caller is removed based only on a successful local workflow run.

This plan is design-only. It does not move code, change callers, authorize Lua runtime work, or create implementation tickets. TASK-55 disposition accepts the staged direction, but each implementation slice still requires its own ticket and must pass the gates above; root `tools/`, hosted workflows, and Lefthook remain authoritative until their individual gates pass.

- **Not in this local-runner target:** GitHub-hosted workflow execution or translation, GitHub webhook server, OIDC/permissions/secrets, hosted artifact transport, remote actions, matrix/hosted services, daemon/IPC listener, embedded Python/JavaScript interpreter or expression runtime, embedded Lua/mlua execution (deferred to a separate design-only review and excluded from v1), remote cache, dynamic plugin graph mutation, implicit hook installation/replacement, importers, generated pinning, reusable fleet utilities, and templates-first migrations. Shell remains an explicit step-level escape hatch; plugin actions/macros are the reusable path.

- Deletion gates: never delete/translate `.github/workflows` without explicit read-only import preview showing every unsupported feature; never remove Lefthook until disposable-repo parity covers staged/partial staging, unusual paths/deletions, failures, worktrees/custom hooks path, cancellation, Windows and Unix, with CI changed-file/full-fallback parity, rollback, and maintainer approval; never propose fleet utility extraction from unverified proposal counts—reproduce the snapshot, identify at least two independent real consumers/owners, and measure pilot setup/update cost and pinning/rollback first; generated pinning/templates migration needs a reproducible stable-diff generator test and explicit ownership/update path.

### Maintainer disposition recorded (TASK-55)

The focused design slices are complete, and the user provided the following explicit maintainer disposition through the TASK-55 review questions. This accepts the staged design scope; it does not waive the task-specific parity gates or authorize unreviewed implementation details.

| Decision | Recorded disposition | Status and boundary |
|---|---|---|
| Local workflow core | Approve local YAML workflows using task references and explicit literal shell steps, typed inputs, strict validation, plan/run parity, one existing DAG/executor, and manual CLI dispatch first. | Approved for staged implementation planning; no `.github/workflows` parsing or hosted runner. |
| Conditions and contexts | Keep doc-12/doc-13/doc-14 normative: structured task-local predicates only, exact named file/change contexts, safe argv bindings, no `simpleeval` or workflow expression language. | Accepted as v1 constraints. |
| Foreground watch | Approve the staged local scope: manual dispatch first, foreground watch follow-on using existing `WatchService` coalescing, overflow, pending-change, and cancellation semantics. | Approved as follow-on; no daemon, listener, or second scheduler. |
| Plugin actions and data-only macros | Approve TASK-58/TASK-59 as a next phase after the core workflow pilot, continuing to reuse TASK-51's loader/context and keeping macros static data, never code. | Approved for later-phase planning; no plugin-action or macro runtime is implemented here. |
| Git-hook calls | Approve opt-in workflow calls through existing Lefthook as a later mapping with exact staged-index provenance. | Approved only for the mapping; no installer, ownership transfer, or Lefthook removal. Doc-15 parity, rollback, and approval gates remain binding. |
| Lua via `mlua` | Request a separate design-only review; keep it out of v1. | Separate future design requested; no runtime, dependency, or implementation authorization. |
| `tools/` adoption | Approve the additive manual docs-task pilot, followed by root `check` as a broader composition/parity pilot. Keep CI, hosted release matrices, artifacts, credentials, and publishing on existing owners; retain `tools/` until command-by-command parity and separate removal approval. | Approved staged plan; no caller or command is migrated by TASK-55. |

**Overall TASK-55 disposition: complete.** The approved staged scope may be translated into separately reviewed implementation tickets; none are created by this synthesis, and no runtime changes are authorized by these design files alone.

### Review status, scenarios, and deferred ticket breakdown

Integrated disposition: Crossgrain should discover local workflow YAML by default, with optional workflow-directory configuration in `crossgrain.toml`; discovery never executes workflows. The approved core planning scope uses existing task references and explicit literal shell steps compiled into one DAG, with manual invocation first. Foreground watch is a follow-on; plugin actions/macros are approved as a later phase after the core pilot; opt-in hook mapping may use existing Lefthook while doc-15 install/replacement gates remain separate. No GitHub webhook/hosted runner, OIDC, permissions, or artifact transport is in scope. JSON Schema validation follows strict safe YAML parsing, then semantic resolution and DAG validation. `simpleeval` is rejected; doc-14 remains normative. Lua via `mlua` is excluded from v1 and has a separate design-only review requested. The approved `tools/` path is docs-task pilot then root `check`; all current tools/callers remain until parity tests and separate removal approval. Maintainer disposition is recorded; no implementation tickets or runtime changes are created by this design synthesis.

Future implementation tests: auto-discovery and configured-directory precedence without execution-on-discovery; strict YAML/duplicate/unknown/type/schema errors; task/plugin/macro reference closure, enabled-plugin no-import, macro type checking/recursion/ID hygiene, DAG cycles and task-edge conflicts; typed inputs/outputs and shell env binding/redaction; explicit shell selection, missing-shell diagnostics, exact multiline preservation, working-directory containment, temp-script cleanup on success/failure/cancellation, exit-code/event propagation, and shell-step non-caching/no-output behavior; plugin compatibility/collision/capability declarations and cache opt-out; dry-run/run plan parity with zero side effects; task/shell/plugin/macro mixed ordering through existing executor; safe argv and no interpolation; condition timing and skip/block; working-tree watch debounce/overflow/cancellation; git-hook mapping and exact staged-index isolation/partial staging; cache separation by context; rejection of `.github/workflows`, GitHub-style `uses` steps, remote actions, hosted-only fields, webhook/network triggers, and permission/OIDC/artifact requests; `tools/` command parity and migrated tests before any deletion.

### Focused design-task split and dependencies

The broad TASK-55 spike is now the integration/review gate over six focused **design-only** tasks. The dependency edges are prerequisites, not implementation authorization:

| Task | Focus | Depends on |
|---|---|---|
| TASK-56 | Workflow discovery, schema, validation, plan-only DAG compilation | TASK-17, TASK-19 |
| TASK-57 | Workflow file contexts, cache identity, and structured conditions | TASK-18, TASK-19, TASK-56 |
| TASK-58 | Typed workflow plugin actions, building on the existing plugin contract | TASK-49, TASK-51, TASK-56 |
| TASK-59 | Static, data-only workflow macros and optional macro packs | TASK-56, TASK-58 |
| TASK-60 | Local manual/watch/Git-hook dispatch lifecycle | TASK-21, TASK-56, TASK-57 |
| TASK-61 | Staged, parity-gated `tools/` migration plan | TASK-56, TASK-58, TASK-60 |
| TASK-55 | Integrate the design slices, record open decisions, and obtain maintainer disposition | TASK-56, TASK-57, TASK-58, TASK-59, TASK-60, TASK-61 |

TASK-51 remains the prerequisite for the base plugin context/lifecycle and GitHub pilot; TASK-58 defines the approved later-phase workflow-action extension. TASK-59 depends on that contract only because plugin actions may be macro components; local data-only macros remain conceptually distinct from executable plugin code. No implementation tasks were created by this design split. The separately authorized staged core implementation is tracked in MILESTONE-5; no hosted CI replacement or fleet migration is implied.

## Post-core planned work (MILESTONE-6)

Following completion of MILESTONE-5, [MILESTONE-6](../milestones/milestone-6%20-%20Workflow-adoption-and-approved-extensions.md) records the bounded follow-on slices. TASK-65's additive root-check composition/parity pilot, TASK-66 foreground watch, TASK-67 native Crossgrain hook ownership/dispatch, TASK-68 typed plugin actions, and TASK-70's tools feasibility review are complete. TASK-69 local data-only macros remains open. TASK-71's design-only Lua workflow and tools replacement review is now complete in doc-33. TASK-67 superseded the earlier Lefthook-only hook mapping boundary with the user's explicit approval for native Crossgrain hooks and full hook-set replacement; it also kept CI on direct Crossgrain check commands and removed Lefthook. TASK-68 added a typed action hook on the existing enabled-plugin lifecycle and executes action nodes through the existing task DAG; action caching remains disabled and hook fan-out remains task-only. TASK-70 did not migrate tools or callers. The user separately approved adding Lupa to Pixi; that dependency is not runtime or tools-migration approval. Hosted CI/release ownership, command-specific parity gates before any tools removal, and no nested executor remain in force.

## Later self-contained Crossgrain target

The user has since revised the milestone acceptance target: complex local workflows and flexible typed data manipulation belong in Crossgrain; GitHub workflow YAML should call Crossgrain through Pixi; `crossgrain check` should validate TOML, workflow, Lua, and shell declarations. The final repository should have no plugin system, no `tools/`, and no `packages/crossgrain` subdirectory. Native Crossgrain hooks remain the selected direction (the user confirmed Crossgrain hooks only, not Lefthook). MILESTONE-6, TASK-73, and TASK-74 now record this target and the parity-gated migration; the prior plugin/tools/package layout remains until those tasks pass.
