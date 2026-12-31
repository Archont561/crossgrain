---
id: doc-33
title: Lua workflow steps and tools replacement feasibility
type: design
created_date: '2026-12-13'
---

## Lua workflow steps and `tools/` replacement feasibility

## Decision

A GitHub-Actions-inspired **local workflow composition layer** is feasible, and a trusted Lua step implemented with Lupa could fit into it. It should remain a static Crossgrain workflow node, validated before execution and run by the existing executor. It is not a GitHub Actions compatibility layer: no remote `uses`, hosted runner, implicit secrets, expression language, or alternate scheduler.

A blanket replacement of `tools/` is **not recommended**. Workflows are good at ordering and connecting stable operations; Lua is an optional implementation language for a small subset of local, deterministic behavior. Neither is a good wholesale replacement for Python command/API contracts, Git index and hook semantics, hosted GitHub event/release boundaries, or delegated developer tools. Keep `tools/` and callers until an individual command has parity evidence and an explicit removal decision.

This is a design review only. The separately requested `lupa >=2.9, <3` Pixi dependency is present, but this review adds no Lua runtime code, workflow schema, or migration. The dependency addition is not evidence that Lua is a sandbox or that `tools/` is approved for removal.

## What the current workflow can already do

The current workflow model has named jobs and step lists; job `needs` are statically checked and compiled into the existing task DAG. A step can reference an existing task, run a literal fixed-profile shell script, or invoke a registered typed plugin action. Manual, foreground watch, and selected local Git-hook triggers are not the same thing as GitHub-hosted triggers.

TASK-68 action steps have declared typed inputs and outputs. A plugin action's output can become a declared **job output**, then a dependent job can bind that output through `needs`. The compiler type-checks these bindings and the executor resolves them after the producer succeeds. This does not currently provide direct `steps.previous.outputs.x`-style bindings between two steps in the same job. Shell steps have runtime environment bindings but do not declare outputs. A workflow can still order task references and actions, but the current step data plane is incomplete for a general transformation pipeline.

Execution also has a partial logging foundation: task lifecycle events report run/cached/done/failed/blocked states, and subprocess stdout/stderr inherit the invoking process streams. In-process plugin action callbacks have no structured workflow logger; callback exceptions are converted to a sanitized failure message and action callbacks do not receive an output/logging service. A usable Lua step therefore needs an explicit logger contract rather than relying on accidental `print` behavior.

## Proposed direction: explicit Lua step, not arbitrary `uses`

The existing plugin action descriptor has a provider-defined, fixed input/output schema. A generic action such as `lua.run(script, inputs, outputs)` cannot safely pretend its arbitrary per-step outputs are statically typed under that fixed descriptor. One of these designs must be chosen:

1. **Curated plugin actions:** a plugin registers fixed, versioned operations with fixed typed schemas and may implement an operation in Lua internally. This fits TASK-68 directly but is not a general user-authored Lua step.
2. **First-party `lua` workflow step (recommended if general scripts are wanted):** a closed step variant declares its source and per-invocation typed input/output ports. Compilation synthesizes a static invocation node from that declaration, records the script identity and port schema, and sends the node through the existing DAG/executor. Its run callback may use Lupa, but it must not schedule work or modify the graph.

The first-party step is the clearer fit for the requested “Lua script with globals.” Its exact syntax should be chosen in a separate implementation task. An illustrative shape only (not accepted/current schema):

```yaml
- id: summarize
  lua:
    script: .crossgrain/lua/summarize.lua
    inputs:
      title: {type: string, from: {workflow: title}}
    outputs:
      summary: {type: string}
```

The script would receive a fresh environment per step, for example:

```lua
log.info("summarizing " .. inputs.title)
outputs.summary = string.upper(inputs.title)
```

Before adopting a syntax, specify how the compiler expresses same-job step-output references. The binding must name an earlier producer and output, be a direct visible DAG edge, and have matching declared types. Do not permit dynamic lookups of arbitrary jobs/steps or string interpolation into shell commands. Keep cross-job `needs` and workflow inputs explicit.

## Lua globals and execution contract

Treat Lua scripts as trusted local code with the caller's process permissions. Lupa embeds a Lua runtime in the Python process; removing convenient globals does not create an OS permission boundary, and exposing Python objects or callbacks carelessly can make the bridge broader than intended.

A first version should provide only plain, recursively converted values and narrow host functions:

- `inputs`: immutable, typed values resolved from workflow inputs and direct declared dependencies;
- `outputs`: a fresh write-only result table whose keys and values are checked against the step's declared output schema;
- `log.debug/info/warn/error(message)`: structured messages tagged with workflow, job, step, and run identity; values are not implicitly serialized into logs;
- optionally, narrow `fs.read`/`fs.write` functions that accept only declared workspace-contained input/output paths, if a real use case requires them.

Do not expose raw Python objects, Python `eval`/`exec`, unrestricted `require`, Python package imports, or ambient `os`, `io`, `debug`, process, shell, and network APIs as part of the supported contract. A missing global is not security enforcement: a script can still be hostile or exploit the host process. The feature must say plainly that plugin/Lua code is trusted and not sandboxed. Do not offer secrets automatically.

Each step should have a fresh runtime and no implicit shared globals. Convert only the closed workflow value types (string, boolean, integer, enum, path, paths) across the boundary. Reject unsupported/cyclic values and impose practical limits on source size, input/output size, log volume, and nesting. Map syntax/runtime failures to a stable failed step with workflow/job/step plus source location when available; avoid echoing inputs or traceback locals. Validate outputs before downstream nodes start.

Cancellation and resource behavior are unresolved engineering gates. Verify Lupa's memory-limit controls and their behavior on every supported platform; design CPU/instruction limits and cancellation rather than assuming memory limits stop infinite loops. A timeout that cannot safely interrupt an in-process runtime is not a complete control. For untrusted scripts, use a separately designed OS sandbox/process boundary; do not call in-process Lupa safe.

## Logging design

Make workflow logging part of the step context and executor event model:

- lifecycle: `RUN`, `DONE`, `FAILED`, `BLOCKED`, and duration, using existing task events;
- user messages: structured level, run ID, workflow/job/step identity and message, emitted through one host-owned sink;
- subprocess output: preserve stdout/stderr behavior while associating it with the current node where practical;
- bounds: truncate or reject excessive messages and avoid logging binding values by default;
- failures: preserve exit/status and source location without dumping Python/Lua frames or secrets.

A Lua `log` global should write to this sink. It should not mutate outputs, create dependencies, or change scheduling. Since local execution is not a GitHub runner, do not promise GitHub annotation syntax or log grouping compatibility.

## Data passing, ordering, and plans

Complete a minimal step-to-step data plane before using Lua for multi-step tools:

1. Add explicit `step_output` bindings for an earlier step in the same job; validate the producer exists, appears earlier, declares that output, and matches the consumer's input type (including enum subsets and path rules).
2. Compile each producer reference to an explicit DAG dependency. Do not infer hidden edges from script text, global tables, environment variables, or filesystem scanning.
3. Make step outputs invocation-local values only. Validate them immediately and never persist/cache them by default.
4. Keep `plan`/`dry-run` side-effect free and value-redacted. Display script path or stable script identity, version/hash, declared types, producer edges, host compatibility, and cache mode, not input values or source-derived secrets.
5. Run the compiled node only through the existing `ExecutionService`; no Lua-controlled scheduler, nested task runner, mutation of a live graph, or dynamic job creation.

Avoid a general GitHub expression language. Explicit typed bindings are easier to validate and safer to show in plans. A Lua script may transform bound values but cannot declare new workflow inputs or alter graph topology at runtime.

## Cache and reproducibility

Lua steps should initially be uncached. Enabling cache later requires a complete versioned fingerprint of the Lupa/Lua runtime and configuration, step contract, script bytes, resolved typed inputs, declared file reads, relevant environment, and upstream outputs. Unknown filesystem, environment, clock, randomness, process, or network effects force cache opt-out. Declared effects are metadata, not enforcement. If script files are used, include their content digest in identity and report source changes in plans; do not key only by path.

## Packaging and maintenance cost

The root Pixi config now has `lupa >=2.9, <3` under `[pypi-dependencies]`; the updated lock resolves CPython 3.13 wheels for the current `linux-64`, `osx-arm64`, and `win-64` targets. This verifies the current locked targets, not every supported Python minor/build combination. Lupa is a native Python extension and would add wheel/ABI, platform, release, vulnerability, and test-matrix maintenance to any distribution that uses it.

Because the dependency is in Pixi's root/global PyPI dependency table, it can affect more Pixi environments than a dedicated Lua runtime needs. If Lua becomes optional, prefer a dedicated Pixi feature/extra or optional package boundary and keep core-only environments free of Lupa. Before shipping, test install/import and execution on every supported OS and Python version and determine source-build behavior where wheels are unavailable. Keep the source/runtime version in action identity.

## Can it replace `tools/`?

No, not as a bulk migration. The tools inventory in doc-32 contains distinct capability and trust boundaries:

| Area | Lua/workflow suitability | Disposition |
|---|---|---|
| Root `check` composition and task orchestration | Good fit for explicit task references and ordering; not a reason to rewrite task implementations. | Keep tasks as owners; let workflows compose them. |
| Small pure local transformations with explicit typed inputs/outputs | Potential fit for a Lua step after direct step bindings, logs, error semantics, and parity tests exist. | Select one narrow operation only; keep Python implementation during comparison and rollback. |
| Backlog/tox/JSON-schema validators | Possible to reimplement, but not a good first target: schemas, diagnostics, path discovery and current Python dependencies are established behavior. | Keep existing validators/tasks or delegate to the existing validation tool. A Lua wrapper calling Python is not a replacement. |
| `lint-repo`, `lint-jinja`, `check-links` | Mostly aggregation/delegation to `djlint`/`lychee` and repo-specific discovery/status handling. | Workflow may compose existing tasks; keep delegated executables and task wrappers. |
| `lint-staged` and commit-message hook | Exact staged-index bytes, partial staging, protocol/stdin, mutation order, and fail-closed semantics matter. | Keep Crossgrain task/hook behavior. No shell/Lua approximation without exact index APIs and disposable-repository parity. |
| `lint-changed` | Depends on GitHub event interpretation, conservative full-lint fallback, selection policy, and output-file protocol. | Keep in the hosted CI/task integration; local Lua cannot replace the event boundary. |
| `restore-isolock-profiles` | Restores environments and may use remote storage. | Keep as explicit Pixi/Isolock tooling, not an automatic workflow/Lua step. |
| Release notes/build verification | Some local generation logic could be a typed action, but depends on Crossgrain artifacts, ref/tag validation, exact changelog output, and distributions. | Candidate for a separately parity-gated local capability only; preserve Python/TaskContext until proven. |
| Release `output-commit`, matrix build/smoke, GitHub publish, Prefix/OIDC publish | Hosted job outputs, cross-platform matrix, artifact transfer, credentials and OIDC are platform-owned. | Keep in `.github/workflows/*`; local Crossgrain workflows and Lua do not replace the hosted boundary. |

Workflow steps could eventually call existing tasks and Lua implementation nodes in one DAG. That is a **gradual ownership migration**, not replacement of the Narthex app merely because a command can be written in Lua. Preserve all CLI entry points and callers until each command has an explicit replacement owner and approval.

## Safe adoption gates

For any proposed `tools/` command migration:

1. Inventory direct callers (Narthex CLI, Crossgrain tasks, hooks, CI/release workflows, tests and docs) and identify the current owner.
2. State exact input/output, mutations, exit codes, stdout/stderr, environment, working directory, Git context, OS coverage and failure behavior.
3. Pick one low-risk local behavior; implement the alternate path behind an opt-in task/workflow while retaining the existing path.
4. Compare both paths in controlled fixtures/disposable repositories, including empty inputs, errors, rename/delete and partial-index cases when applicable; assert bytes, artifacts, status and logs.
5. Review security/trust, runtime packaging, resource/cancellation behavior, performance and cache identity.
6. Require a maintainer decision for owner/caller changes, a rollback path, and a later explicit removal approval. Do not delete `tools/` in the design/spike stage.

## Recommendation

Proceed only with the **workflow data/logging design** as a bounded extension proposal, then pilot a trusted Lua step if a concrete command benefits. The design must add direct typed step-output edges and a structured logger first; fit Lua execution into the existing static DAG and executor; keep cache disabled; and document non-sandbox trust. Do not create a blanket Lua port of `tools/`. Keep Python and delegated tools as implementation owners unless command-specific parity proves an actual benefit and the maintainer separately approves the migration.

## Later user direction on reusable extensions

The user subsequently clarified that additional behavior should be shared as copyable workflow presets, not by adding a new docs plugin. The repository now has first manual, task-backed project/workspace documentation workflows. TASK-72 tracks packaging these as explicit presets and a safe copy flow; it keeps the existing task/workflow executor, preserves `tools/`, and does not authorize Lua implementation. This direction applies to the documentation-generation extension proposal and does not by itself remove the existing `crossgrain-github` plugin.

## Revised MILESTONE-6 target

The user has now approved a broader acceptance target than this original review: all complex local workflows are implemented in Crossgrain; Lua provides flexible typed data manipulation; `crossgrain check` validates TOML, workflows, Lua, and shell; GitHub workflow YAML is a thin Pixi caller; and the final layout has no plugins, no `tools/`, and no `packages/crossgrain`. The user explicitly confirmed Crossgrain-managed hooks only, with no Lefthook. TASK-73 and TASK-74 track implementation and parity-gated consolidation. The design cautions above remain: static graph, visible dependencies, trusted in-process Lua (not a sandbox), cache disabled until complete fingerprinting, and hosted credential/runner boundaries retained.
