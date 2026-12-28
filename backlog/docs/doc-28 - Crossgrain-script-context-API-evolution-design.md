---
id: doc-28
title: Crossgrain script context API evolution design
type: proposal
created_date: '2026-12-13'
---

## Status and scope

This design resolves TASK-41 after the typed artifact API (TASK-26), generated
Python/POSIX helpers (TASK-29), and the Narthex application-boundary design
(doc-29). It recommends **no new task-identity context and no Python
`require_env` helper at this time**. The design changes no runtime behavior.

Crossgrain remains an ordinary-process task orchestrator. Declared files remain
the task-to-task data boundary. Artifact context is convenience metadata from
the process environment, not proof of provenance, a path-safety guarantee, or a
security boundary.

## Current contract

- `crossgrain.task_context.TaskContext` exposes named direct-prerequisite inputs
  and declared task outputs. Each `TaskArtifact` provides `path`, `role`,
  `format`, and `producer` metadata.
- `TaskContext.from_env()` reads `CROSSGRAIN_INPUTS_JSON` and
  `CROSSGRAIN_OUTPUTS_JSON`; generated helpers v1 also support the established
  flat `CROSSGRAIN_INPUT_*` / `CROSSGRAIN_OUTPUT_*` variables. The names and
  JSON shapes are established compatibility contracts.
- `TaskContext.from_env(environ=...)` accepts an explicit mapping for tests.
  Missing variables raise `TaskContextNotAvailable`; malformed or invalid
  payloads raise `TaskContextError`. `try_from_env()` returns `None` if either
  variable is absent and still rejects malformed data when both are present.
- Generated Python helpers are thin wrappers over the public task-context API.
  Generated POSIX helpers resolve flat artifact variables and expose
  `cg_require_env`, which checks one named variable, reports a missing/empty
  variable on stderr without echoing its value, and prints a present value for
  the caller to capture.
- Context values are untrusted process input. Parsing improves diagnostics but
  does not prove that a path exists, is inside a workspace, or came from the
  declared producer.

Do not confuse the Crossgrain task field `require-env` with a required
operating-system environment variable: it selects a named Pixi environment for
a task. It is not a Python or shell helper for checking arbitrary variables.

## Decision: no task identity/root payload now

Do not add task name/key, project name, workspace root, or task working
directory to `TaskContext`, flat variables, or a new JSON envelope. No current
in-repository task script demonstrates a concrete need for these values.
Crossgrain's command app can receive workspace/project context through its own
Narthex providers, but that app context does not cross into child processes;
Narthex `Depends` is not a reason to expand the script-process contract. Keep
the task artifact API narrow and stable.

If a future external script demonstrates a specific unmet need, design that
field separately with a versioned/additive transport, explicit workspace-root
and project-task semantics, path-with-spaces coverage, standalone behavior, and
compatibility tests. Do not reserve a speculative `CROSSGRAIN_TASK_CONTEXT_JSON`
format now. Close TASK-42 as not needed; reopen only against a concrete
consumer and accepted contract.

## Decision: no Python `require_env` helper now

Do not add a Crossgrain Python helper for arbitrary required environment
variables. Ordinary Python scripts can use their normal environment API and
validate the specific variable they consume. Narthex app commands should use
explicit typed `Option(env=...)` declarations or narrowly scoped providers;
these are suitable for command-line applications but do not imply a new
Crossgrain task-script API. The existing generated POSIX `cg_require_env`
remains available for shell scripts. There is no demonstrated cross-language
need that outweighs another public helper and generated-helper versioning.

Keep diagnostics value-free: name the missing variable if useful, never print
its supplied value or enumerate unrelated environment state. Close TASK-43 as
not needed; reopen only if a concrete Python task-script consumer demonstrates
that ordinary environment access and Narthex providers are insufficient.

## Narthex and capability-plugin boundaries

Repository-tool commands that consume declared artifacts may receive the
existing `TaskContext.from_env()` through Narthex `Depends`, as described in
doc-29. Commands without artifact inputs remain directly invocable and must not
require task context. CI event data, release settings, secrets, and other
non-artifact inputs use their explicit Narthex options/providers and retain
their own validation and trust semantics.

A future Crossgrain capability plugin may use the artifact API when its command
is artifact-aware, but plugin context and task-script `TaskContext` are
separate contracts. Do not add repository services, task identity, arbitrary
environment values, or plugin activation data to `TaskContext`.

## Compatibility and security

- Do not change `CROSSGRAIN_INPUTS_JSON`, `CROSSGRAIN_OUTPUTS_JSON`, flat
  artifact variables, or the generated `crossgrain-script-utils v1` contract.
- Keep missing-context and malformed-context errors distinct and actionable;
  direct invocation without a task context must not be mistaken for an empty
  successful task context.
- Keep `from_env(environ=...)` as the deterministic test seam. Do not expose or
  log the full process environment.
- Treat every context value and path as untrusted. Consumers retain
  responsibility for expected-path checks and filesystem validation.
- No implicit cwd changes, output creation/deletion, subprocess wrappers, or
  in-memory/pickle task-output channels. Declared files remain the only
  cross-task data boundary.

## Logging recommendation (TASK-44)

**No-go for a Crossgrain cross-language logging API or generated logger helper.**
Use each language's native stderr primitive for diagnostics and reserve stdout
for task results or machine-readable data:

- Python: `print(message, file=sys.stderr)` or the standard `logging` module
  configured explicitly by the script.
- POSIX shell: `printf '%s\n' "$message" >&2`.

These conventions need no Crossgrain runtime or helper dependency. A script may
include an explicitly supplied display label, but it is caller-provided text,
not verified task identity. `TaskContext` supplies artifact metadata only and
must never automatically prefix logs with task/project identity or serialize
its paths and values.

The current runner executes child processes with inherited stdout/stderr.
Lifecycle events are reported under a lock, but independent child output streams
are not captured or serialized; with `jobs > 1`, their lines can interleave and
ordering is nondeterministic. Crossgrain has no task-run `--quiet` or `--verbose`
option whose behavior a script logger must mirror. Narthex's app console is
command-level output and does not establish a cross-language logging contract
for child task processes.

Do not promise atomic multi-line records, task-prefixed output, quiet-mode
suppression, or secret redaction by a helper. Logging code must not enumerate or
emit the process environment, and callers remain responsible for not logging
secrets. If reliable per-task stream grouping or prefixes become a requirement,
that is a runner-level output-capture/routing design with explicit buffering,
ordering, and backpressure semantics—not a generic script logger—and should be
proposed separately. Keep exit status and stdout semantics unchanged.

## Relationship to existing work

- TASK-20 / TASK-26 define and implement the typed Python artifact context.
- TASK-4 / TASK-29 define and implement generated Python/POSIX utilities.
- TASK-17 / TASK-18 cover safe argv/placeholders and incremental file-scoped
  execution; keep those inputs distinct from named artifact context.
- TASK-45 documents Narthex app boundaries and `Depends` usage in doc-29.
- TASK-49 / doc-30 define the separate capability-package/plugin proposal; its
  plugin context must not broaden this artifact contract by default.

## Resolved decisions

- Task identity and roots: **no-go** without a concrete external-script use-case.
- Python required-environment helper: **no-go**; use normal Python validation,
  Narthex options/providers for apps, or existing POSIX helper as appropriate.
- Cross-language logging: **no-go for a shared helper/API**; use native stderr
  output, and treat any caller-supplied prefix as unverified presentation data.
- Artifact variables and generated helper v1: **keep unchanged**.
