---
id: doc-32
title: Repository tools workflow and plugin feasibility review
type: specification
created_date: '2026-12-13T00:00:00Z'
---

## Repository tools: workflow and plugin feasibility review

## Decision summary

`.crossgrain/workflows/*.yml` is an orchestration surface, not a replacement for the repository tools package. A workflow can compose existing Crossgrain tasks, run fixed-profile literal shell steps, and invoke explicitly registered typed plugin actions through the existing DAG. It should not copy Python behavior into shell/Lua YAML or hide `python -m tools ...` behind a workflow and call that a migration.

TASK-68 is implemented: typed actions support explicit inputs/outputs and workflow/job boundaries, but **there is not yet a same-job step-output binding or a workflow logging API for in-process actions**. Local macros remain unimplemented (TASK-69) and would only provide static data composition. Existing task-reference workflows continue to be the safest orchestration use case.

**Review conclusion:** no blanket `tools/` replacement is warranted. A typed local Lua step may be feasible as a future, statically declared execution node using Lupa, but must retain typed I/O, direct visible dependencies, existing executor ordering, and explicit logging. Do not move hosted release work, exact staged-index handling, event interpretation, or Isolock environment restoration into a general Lua runtime. See doc-33 for the Lua/steps/logging design and staged replacement recommendation.

## Capability boundary

| Mechanism | What it can own | What it cannot replace |
|---|---|---|
| Workflow task step | Invoke an existing task by key; retain the task's normal prerequisites, environment, cache policy, inputs, outputs and execution behavior. | The implementation behind `python -m tools`, a new validator, task context semantics, or hosted GitHub behavior. |
| Workflow shell step | A small, explicit, local operation with a named fixed shell, literal script, inputs validated before execution and ordinary task-DAG ordering. No implicit interpolation. | A general command framework, reusable typed capability, exact index/event abstraction, credential boundary, or a second scheduler. It is not a sandbox and does not provide shell-step outputs or caching in v1. |
| Plugin action (TASK-68) | A reusable, explicitly enabled, namespaced operation with a closed typed input/output contract, platform/effect declarations and explicit cache policy, compiled into the existing DAG. Actions can export values as job outputs for dependent jobs. | An unrestricted tool runner, implicit permissions/secrets/network, runtime graph mutation, hosted workflow execution, or same-job step-to-step output binding in the current implementation. |
| Macro (TASK-69) | Static, typed data-only reuse of task/shell/plugin step templates after complete expansion and validation. | Python or other executable code, arbitrary expressions, plugin implementation, or a new scheduling layer. The feature is not implemented yet. |
| Delegated executable | A tool such as `djlint`, `lychee`, `gitleaks`, `pixi`, or `rattler-build`, invoked by an existing task or—where truly simple—an explicit shell step. | Repository-specific discovery, policies, inputs/outputs and safety contracts that the wrapper currently supplies. |
| Hosted GitHub workflow | Hosted runner matrices, event/permission/OIDC boundaries, artifact transfer and credentialed publication. | Local `.crossgrain/workflows` execution; Crossgrain does not parse or run `.github/workflows/*`. |

## Command-by-command disposition

The inventory below covers the 11 top-level tools commands and six `release-ci` subcommands registered by `tools/src/tools/app.py`. A workflow that merely references a current task or invokes the tools CLI is orchestration, not removal of the tools implementation.

| Tool command | Current owner/callers | Workflow feasibility | Plugin / disposition |
|---|---|---|---|
| `restore-isolock-profiles` | Explicit local environment operation; no root task caller. | Do not put in an automatic workflow. It provisions/restores tool environments and may use remote storage. | Keep as the explicit Isolock/Pixi capability. No plugin migration recommended. |
| `release-notes` | `release-build`; release workflow reaches it through `release-ci-build` → `release-build`. Consumes Crossgrain `TaskContext` and writes the declared changelog artifact after release/ref/distribution checks. | A workflow may reference the existing task, but must not reimplement its artifact and validation contract in shell. | A possible later release capability action only if the typed artifact/TaskContext, ref/tag, validation, exact changelog bytes and failure behavior are preserved. Not a hosted publishing migration. |
| `backlog-config-check` | `backlog-config-check` task; included in root `check`. | Reference the existing task. YAML cannot replace the schema plus cross-field check without another implementation owner. | Keep as a repo-specific validator/task. A plugin is unnecessary unless a separately supported reusable capability is justified. |
| `tox-config-check` | `tox-config-check` task; included in root `check`. | Reference the existing task. The command normalizes `tox.ini` using `ConfigParser`, then applies repository schema rules. | Keep as a repo-specific validator/task; no plugin currently justified. |
| `lint-repo` | `lint-repo` task and root `check`; CI invokes the normal Crossgrain checks. It discovers and aggregates repository lint commands. | A workflow can compose existing leaf tasks, as root-check already demonstrates, but cannot assume that a list of shell lines has the same discovery, ordering, output and exit behavior. | Keep the aggregator until an explicit decomposition and parity plan proves all callers. This is not a plugin candidate by default. |
| `commit-message` | `lint-commit-message` task with `git-hook.commit-msg` trigger and hook-stdin behavior. Adds the co-author trailer, then validates the message. | Keep the task/hook dispatch contract. A workflow reference is possible only if the trigger forwards the same message-path/stdin protocol and ordering. | Keep as a Crossgrain task, as requested. Do not make YAML own commit-message parsing or trailer mutation. |
| `lint-changed` | `lint-changed` task, invoked by `.github/workflows/ci.yml`. Reads GitHub event data, computes changed paths, conservatively falls back to full lint, excludes skill-pinned paths and writes the docs-only output. | Not a standalone literal workflow step: it depends on hosted event data and an output-file contract. | Keep in the hosted CI/task integration. A typed action would require an explicit event/context and output contract; no action is presently implemented. |
| `lint-staged` | `lint-staged` task and pre-commit hook context. It operates on the staged index rather than the worktree. | Do not replace with `git diff` plus shell globs. A workflow must receive the exact staged snapshot, including partial-stage bytes, or fail closed. | Keep the current task. A plugin is only a candidate after exact index identity/content APIs and disposable-repository parity tests exist. |
| `check-links` | `links` task; delegates maintained Markdown checking to `lychee`; staged lint separately has offline local-link behavior. | A simple task reference is appropriate. A direct shell step is only equivalent if file discovery, URL policy, offline/staged behavior and exit semantics are specified. | Keep delegation to `lychee` behind its task. No plugin needed for the executable itself. |
| `lint-jinja` | `jinja-lint` task; delegates to `djlint --profile=jinja` over deterministically discovered `.j2` files while excluding generated/tool directories; included in root `check`. | Reference the task. A shell rewrite must preserve discovery/exclusions, sorted arguments, empty-template status and `djlint` stdout/stderr/status. | Keep as a delegated tool task. No plugin needed unless template lint becomes a supported cross-repository capability. |
| `json-schema-check` | `json-schema-check` task; recursively discovers `*.schema.json`, meta-validates each schema and reports per-file errors. | Reference the existing task. A shell step that invokes the same Python command is still a wrapper, not a migration. | Keep as a repo-owned validator/task; no plugin needed today. |
| `release-ci output-commit` | `release-ci-build` task in `.github/workflows/release.yml`; writes `GITHUB_OUTPUT`. | Not a local workflow replacement; the output protocol belongs to the hosted job. | Keep in the hosted release path. |
| `release-ci verify` | `release-ci-verify` task in the hosted release workflow; validates release metadata, tag identity and distributions. | A local workflow must not replace the hosted verification boundary. | Keep in hosted release CI; no local plugin migration approved. |
| `release-ci conda-build` | `release-ci-conda-build`; invokes delegated `rattler-build` in hosted release CI. | Keep the hosted build caller and artifact contract. | Keep delegated build behavior in hosted release CI. |
| `release-ci smoke` | `release-ci-smoke`; exercised by Linux/macOS/Windows release matrix against built distributions. | A local workflow cannot preserve hosted matrix coverage by itself. | Keep the smoke matrix in hosted release CI. |
| `release-ci publish-github` | `release-ci-publish-github`; credentialed GitHub release publishing. | Not eligible for local workflow migration. | Keep in the existing protected hosted workflow and permission boundary. |
| `release-ci publish-prefix` | `release-ci-publish-prefix`; Prefix publishing through the hosted release/OIDC boundary. | Not eligible for local workflow migration. | Keep in the existing protected hosted workflow and OIDC/environment boundary. |

## What can move into workflow files now

1. **Composition of existing tasks.** The `.crossgrain/workflows/docs.yaml` and `root-check.yaml` pilots are the correct shape: named YAML workflows point at existing task keys and compile into the current DAG. The task implementation remains in its owner. `pre-push.yaml` similarly expresses an opt-in composition, subject to its trigger/context support.
2. **Small, stable shell-only steps.** These are appropriate only when the operation is truly a local one-off and the workflow can declare a fixed shell and literal script without recreating repository-specific scanning, typed artifact, event, or exact Git-context semantics. The current registered tools commands do not present a clear removal candidate under this test.
3. **Task references instead of command reimplementation.** Existing tools-backed tasks can be referenced in new workflows while retaining their implementation. This improves orchestration, not tools-app migration.

There is no reason to copy the root task table from `crossgrain.toml` into a workflow directory: tasks remain Crossgrain task definitions, while workflow YAML owns workflow composition. Existing `check`, CI, and release task callers should not be replaced solely to make more YAML files.

## Plugin candidates and required gates

A plugin is not a generic destination for every Python function. It is warranted only when an operation needs a stable, typed, reusable capability boundary beyond an existing task or delegated executable.

- **Potential future candidate:** release-note generation/validation (`release-notes`), limited to a local build capability with declared inputs/artifact output. It could use a TASK-68 action provider, but still needs `TaskContext`/artifact parity, tag/ref and distribution validation parity, output-byte parity, failure/stdio parity, and no change to hosted publication. The current task remains the safer owner.
- **Potential but high-risk candidate:** staged lint (`lint-staged`). Require exact staged-index provenance and bytes (including partial staging), rename/deletion/symlink handling, no worktree fallback, matching exit/output behavior, hook stdin/context preservation, and disposable-repository tests. Keep task behavior until all are proven.
- **Potential but high-risk candidate:** changed-file CI behavior (`lint-changed`). Require event parsing and conservative fallback parity, maintained/skill path selection, docs-only output artifact parity and hosted CI tests. It remains hosted/task integration; workflow YAML alone cannot supply that contract.
- **Not plugin candidates by default:** schema validators and `djlint`/`lychee` wrappers. Keep repository-specific policy in tasks and executables delegated through those tasks. Promote to a plugin only if a reusable capability with a versioned typed contract is independently needed.
- **Not local plugin candidates:** release publishing, artifact transfer, OIDC, GitHub permissions and cross-platform smoke jobs. Their current ownership is hosted CI.

TASK-68 is complete and supplies typed plugin actions; TASK-69 remains open for static data-only macros. The missing same-job output binding and Lua runtime are separate future workflow extensions. Even after those features land, each tool needs its own owner, acceptance criteria and parity evidence; a plugin action does not automatically retire a CLI command or caller.

## Parity evidence and unresolved risks

The existing workflow pilots provide orchestration-level evidence: `root-check.yaml` plans the same task selection/prerequisite order as `check`, and docs workflow tests compare workflow and direct-task status/output with a deterministic process stub. This proves task-reference composition; it does **not** prove parity for replacing any `tools` implementation.

For a future command replacement, compare old and new paths in disposable repositories or controlled process stubs for:

- all direct users and callers (task wrappers, hook triggers, CI/release workflows, tests, and documented entry points);
- exact arguments, environment, working directory and path selection, including empty/deleted/renamed/partially staged cases where relevant;
- exit code, stdout/stderr, declared outputs/artifacts, mutations and failure/rollback behavior;
- task prerequisites, environment selection, cache mode and TaskContext/artifact identity;
- supported OS behavior and tool availability; and
- a rollback path that restores the previous task/caller without reconstructing deleted code.

Unresolved before any Narthex-app deletion: no complete post-removal caller inventory/parity run has been performed; a workflow action exists but same-job output bindings and a Lua runtime do not; changed/staged context safety is a hard gate; release outputs and permissions stay hosted; and no maintainers have separately approved deletion of `tools/` or its entry points. Keep the app and callers intact until those items are resolved.

## Recommendation

Do not undertake a blanket `tools/` → `.crossgrain/*.yml` rewrite. Treat `.crossgrain/workflows` as an additive composition layer. If the next requested increment is actual implementation migration, first complete command-specific parity evidence and select exactly one bounded behavior. A release-notes capability is the best future plugin-design candidate; staged/change lint is not a low-risk first replacement. No command or caller was changed by this review.
