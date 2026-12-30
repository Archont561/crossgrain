---
id: doc-12
title: Safe task argv and placeholders design
type: specification
created_date: '2026-12-13T00:00:00Z'
---

## Status and scope

This is a design proposal for TASK-17. It is not implemented Crossgrain
functionality. It refines the "safe commands and placeholders" section of
`doc-8` (Incremental tasks, conditions, and placeholders proposal).
Crossgrain remains an orchestrator of ordinary commands and external checkers;
this is not a scripting language and not a replacement for `alint`.

**TASK-55 review:** doc-31 proposes workflows composed from existing tasks,
explicit shell steps, typed plugin actions, and static data-only macros. Workflow
values are never interpolated into shell text or the legacy `command` form;
shell-step values enter through validated environment mappings, while task argv
values use whole-argument placeholders. Plugin actions consume their registered
typed bindings. Doc-31 is the integration authority for context provenance, path
safety, empty lists, and cache identity; maintainer approval remains pending.

## Current behavior (grounding)

- `TaskDefinition.command` is a required non-empty string (`models.py`). It is
  executed as shell text via `subprocess.run(command, cwd=cwd, env=env,
  shell=True)` (`adapters/processes.py`).
- Pixi wrapping (`TaskCommandInvoker.command_for`) prefixes the existing command
  with a shell-quoted Pixi executable/environment and appends `-- {command}`.
  The task command itself remains shell text.
- `cwd` is the project directory for project tasks and the workspace root for
  root tasks (`services/workspace.py`).
- `inputs` are workspace-bounded glob patterns relative to `cwd`; they are used
  for cache fingerprints and affected selection, not passed to commands.
- Named outputs are declared in the manifest; output paths must stay inside the
  workspace and cannot overlap. Direct prerequisite outputs are exposed as
  `CROSSGRAIN_INPUT_<TOKEN>` / `CROSSGRAIN_INPUTS_JSON` and own outputs as
  `CROSSGRAIN_OUTPUT_<TOKEN>` / `CROSSGRAIN_OUTPUTS_JSON`.
- Output names already collide when their normalized token is the same
  (`domain_utils.token()`).

## Goals

- Provide a safe, structured command form that avoids shell interpolation for
  file names and structured values.
- Keep existing `command` tasks working unchanged.
- Define a small typed placeholder vocabulary with explicit validation and
  diagnostics.
- Make path handling, empty-list behavior, and cross-platform execution rules
  testable before implementation.

## Non-goals

- No shell templating language, condition expressions, or arbitrary eval.
- No implicit globbing by the shell for `argv` tasks.
- No change to the meaning of `inputs` as cache/affected metadata unless a later
  task explicitly extends it.
- No remote execution, sandboxing, or secret-management feature.

## Command form

### Compatibility

`command` remains supported exactly as today:

```toml
[tasks.lint]
command = "ruff check ."
```

A new `argv` field may be added as an argument vector:

```toml
[tasks.lint]
argv = ["ruff", "check", "--"]
```

Rules:

- Exactly one of `command` or `argv` must be present. Both present or neither
  present is a manifest validation error.
- `argv` must be a non-empty array. Each element is either a string literal or a
  single placeholder object (see "Placeholder syntax"). Empty strings are allowed
  only as literal arguments if explicitly passed (discouraged; tests should
  cover), but the array itself may not be empty.
- `argv` is executed without a shell (`shell=False` semantics). The process
  adapter must pass arguments as a vector.
- Existing `command` continues to execute through the shell adapter for backward
  compatibility. `argv` and `command` must not be mixed in one task.

### Pixi interaction

For `argv` tasks, Pixi wrapping must also be argv-based, not string
concatenation:

```text
[PIXI_EXE, "run", "--locked"? , "--environment=<name>", "--", <argv...>]
```

This avoids quoting bugs and preserves argument boundaries. `command` tasks keep
the existing shell-wrapping behavior.

### Environment/working directory

`cwd`, `env`, `require_env`, dependency output env vars, and JSON env vars are
unchanged. `argv` affects argument construction only.

## Placeholder syntax

### Allowed forms

A placeholder is a whole argv element, not a substring:

```toml
argv = ["ruff", "check", "--", { files = { glob = "src/**/*.py" } }]
```

Rejected (validation error, never interpolated):

```toml
argv = ["ruff check {files}"]          # placeholder inside string
argv = ["--config={workspace_root}"]    # scalar placeholder embedded in string
command = "ruff check {files}"         # no placeholders in shell command
```

Rationale: whole-element expansion makes list expansion unambiguous and prevents
shell-injection-by-concatenation.

The exact surface syntax may be either a structured object (TOML table) or a
constrained string token. This design prefers a structured object for list/scalar
placeholders because TOML already types it and avoids a mini-language. A compact
string form may be added later only if it maps 1:1 to the same typed model.

### Placeholder kinds

Scalar placeholders expand to exactly one argument:

| Placeholder | Meaning | Root task | Missing/invalid |
| --- | --- | --- | --- |
| `workspace_root` | Absolute workspace root path | allowed | error only if workspace cannot be resolved (should not happen for loaded task) |
| `project_root` | Absolute project directory | validation error | fails with task key and hint |
| `task_dir` | Absolute task cwd (`cwd` used by execution) | allowed (= workspace root) | should not happen |
| `project_name` | Project name | validation error | fails with task key and hint |
| `task_name` | Task name (local name, no project prefix) | allowed | should not happen |
| `task_key` | Full task key (`name` or `project:name`) | allowed | should not happen |

Named artifact placeholders expand to one absolute path argument:

| Placeholder | Meaning |
| --- | --- |
| `output = "<name>"` | Absolute path of a declared task output named `<name>` |
| `input = "<name>"` | Absolute path of a direct prerequisite output named `<name>` (the same namespace as `CROSSGRAIN_INPUT_*`) |

Rules for named artifacts:

- Names use the manifest's output names. The same normalization/collision rules as
  existing output env tokens apply.
- `input` may only reference outputs of direct prerequisites of the task. It must
  not search transitive prerequisites implicitly (ambiguous and surprising).
- Unknown names, ambiguous names, or names that collide after token normalization
  are validation errors before execution.
- For `output`, the referenced output must be declared by the current task.
- Values are absolute filesystem paths (`Path(...).absolute()` / resolved workspace
  path) serialized as strings, matching the existing env var behavior.

List placeholders expand to zero or more arguments, each as a separate argv
element:

| Placeholder | Meaning |
| --- | --- |
| `files = { glob = "<pattern>" }` | Existing files matching a workspace-bounded glob, relative to `task_dir` unless documented otherwise |
| `inputs` | Existing files matching the task's declared `inputs` globs (convenience; same matching rules) |

`affected_files` / `added_files` / `modified_files` / `deleted_files` /
`staged_files` are **reserved for TASK-18 and TASK-25 design work** and must be rejected
by TASK-17 implementation until their change-context contracts are defined. This
avoids silently treating "affected" as "all inputs".

## Resolution rules

### Path base and boundary

- Relative glob/pattern resolution base is `task_dir` (task cwd), consistent with
  current `inputs` resolution.
- Every resolved path must pass the same workspace-boundary check as `safe_path`
  (`resolved.is_relative_to(workspace_root)`). A pattern that escapes the
  workspace is a validation error.
- Resolved file arguments are passed as paths relative to `task_dir` by default?
  **Design choice (recommended): pass absolute paths.** Rationale: absolute paths
  are unambiguous when commands are wrapped or when future execution contexts
  change; they also match `CROSSGRAIN_OUTPUT_*`/`CROSSGRAIN_INPUT_*`. The
  tradeoff is longer argv; mitigation is command-line length handling.
  An implementation may offer an explicit `relative_to = "task_dir" | "workspace_root"`
  option later, but the default must be documented and stable.
- Symlinks: resolution uses the same path-safety rule as today (resolve and check
  containment). A symlink target that escapes the workspace is rejected. A symlink
  inside the workspace that points inside the workspace is allowed only if the
  resolved path is within root; the passed argument should be the matched path's
  resolved/contained form (implementation must pick one and test it).

### Matching semantics

- Matching uses Python glob semantics consistent with existing cache/affected code
  (`glob.glob(..., recursive=True)`), including `**`.
- Results are deduplicated and sorted lexicographically by normalized POSIX-style
  relative path (or by absolute path if absolute mode is chosen) for determinism.
- Hidden files are included only when the glob pattern explicitly includes them;
  default behavior should match Python glob semantics and be documented.
- Only existing filesystem entries that are files (or symlinks to files) are
  returned for file-list placeholders. Directories are excluded unless a future
  placeholder explicitly requests directories.
- Missing matches are not an error by themselves; they produce an empty list.

### Empty-list behavior

Default: an empty list expands to no argv elements. This is safe only for commands
that accept "no files" sensibly.

Because this can be dangerous (for example, a formatter with no paths may walk the
whole tree), each list placeholder must support an explicit policy:

```toml
argv = ["ruff", "check", "--", { files = { glob = "src/**/*.py", on_empty = "error" } }]
```

Allowed `on_empty` values:

- `error` — fail before execution with a clear message (recommended default for
  per-file tools).
- `skip` — report the task as skipped (only valid when the task's contract
  allows skipping; skip propagation follows the TASK-19 and TASK-18 rules, not this task).
- `pass` — expand to zero args and execute anyway (explicit opt-in).

TASK-17 design recommendation: default to `error` for `files`/`inputs` list
placeholders in version 1, require explicit `pass` to preserve "run with no paths"
behavior. This is conservative and avoids accidental whole-repo scans.

### Option termination (`--`)

Crossgrain does not auto-insert `--`. Commands that accept file paths should place
`--` explicitly before file list placeholders:

```toml
argv = ["ruff", "check", "--", { files = { glob = "**/*.py" } }]
```

Validation should warn (or optionally fail in strict mode later) when a file-list
placeholder appears without a preceding `--` literal in a position where the tool
is likely to interpret paths as options. The initial implementation may make this a
non-fatal diagnostic only; do not guess tool-specific semantics.

### Unusual names and adversarial filenames

- File names may contain spaces, quotes, shell metacharacters, newlines, leading
  `-`, Unicode, and backslashes. `argv` execution must pass them as single
  arguments without shell parsing.
- Newline and NUL bytes in argument values: NUL cannot be passed to POSIX
  `exec*`; reject with a clear validation/runtime error before execution. Newline
  is valid in an argv element on POSIX but dangerous for line-oriented tooling;
  allow at argv level but document. Windows argument encoding has additional
  constraints; tests must cover.
- Leading `-` filenames are safe only when the command uses `--` or path
  normalization; Crossgrain should recommend `--` in docs/diagnostics.
- Duplicate matches after normalization are removed.

## Command-line length handling

Before execution, the resolved argv length/size should be checked against the
platform limit where practical (`os.sysconf('SC_ARG_MAX')` / Windows limits).

Rules:

- Do not silently drop or truncate arguments.
- If the limit would be exceeded, fail with a clear error that includes the task
  key, placeholder, argument count, and approximate size.
- Batching/chunking is **not** automatic. It is allowed only when a task opts in
  and declares chunking semantics (future extension), because partial execution
  can change tool behavior (exit codes, caches, reports, formatting).
- A future `response_file`/`@file` strategy may be supported for tools that accept
  it, but must be explicit per task/placeholder.

## Validation and diagnostics

Validation happens at manifest-load time where possible and before side effects at
run time for dynamic placeholders.

Errors must include task key, field (`argv[N]`), placeholder kind, and the
problem:

- unknown placeholder kind/field
- both `command` and `argv` set / neither set
- empty `argv`
- placeholder inside string
- non-whole-element placeholder token
- `project_root`/`project_name` used in root task
- unknown output/input artifact name
- ambiguous artifact name / token collision
- direct-prerequisite boundary violation for `input = ...`
- workspace boundary escape
- missing required scalar value
- NUL byte in argument
- command-line length limit exceeded
- invalid `on_empty` policy

Dry-run / plan output should show resolved argv (or a bounded preview) with secret
values redacted? Task env secrets are already not printed by default; argv should
not print environment values. For file lists, show count and a bounded sample
(e.g. first/last N paths) to keep logs usable.

## Cross-platform behavior

- `argv` execution uses `subprocess` without `shell=True` on both POSIX and
  Windows.
- Path arguments are passed as filesystem-native strings (`str(Path(...))`) unless
  a specific placeholder option requires POSIX formatting.
- No POSIX shell quoting is applied to argv elements; quoting is only relevant to
  the legacy shell `command` path.
- Windows: do not rely on POSIX shell builtins; document that shell features
  require `command` (or an explicit shell argv such as `["bash", "-lc", ...]` if
  the user chooses). The default `argv` path must not invoke a shell.
- Tests must run on Linux and Windows CI. macOS coverage follows the normal
  platform matrix.

## Security considerations

- Never interpolate file names or placeholder values into a shell command.
- Treat manifest values as configuration, but treat discovered file names as
  untrusted path data.
- Reject workspace escapes and NUL bytes.
- Do not expose `env` secrets in dry-run/plan logs.
- Keep the existing rule: do not run untrusted manifests/templates.

## Test plan (AC #4)

### Unit tests

- Manifest validation: accepts `argv`; rejects both/neither `command`/`argv`;
  rejects non-array argv, empty argv, non-object/non-string elements, unknown
  fields, embedded placeholders.
- Placeholder resolution: workspace/project/task scalars; root-task project scalar
  error; task_key/name; output/input artifact paths.
- Artifact name errors: unknown name, ambiguous transitive input, token collision,
  non-direct prerequisite.
- List expansion: deterministic ordering, dedupe, empty list + each `on_empty`
  policy, missing-match behavior.
- Path boundary: rejects `..` escape, absolute-outside-root glob result, symlink
  escape.

### Adversarial filename tests

Create files with spaces, quotes, `#`, `$`, `;`, backtick characters, parentheses,
Unicode, leading `-`, and (POSIX-only) newline in names. Assert:

- argv receives each filename as a single argument (no splitting/globbing).
- command is not executed through a shell for argv tasks.
- no file is dropped or merged.
- NUL in generated argument is rejected.

### Prerequisite artifact tests

- `input = "dist"` resolves to the direct prerequisite's declared output path.
- missing prerequisite output declaration fails before execution.
- collision between two prerequisite output names fails.
- output/input JSON env vars remain consistent with resolved values.

### Dry-run / plan tests

- dry-run shows command/argv preview without executing.
- logs include bounded file-list preview/count, not env secret values.
- invalid placeholder fails before any subprocess is started.

### Cross-platform execution tests

- Linux/macOS: argv task executes without shell; special filenames preserved.
- Windows: argv task executes without shell; path separators handled; no POSIX
  shell quoting assumptions.
- Pixi-wrapped argv task builds an argument vector (no string concat).

## Implementation notes (for later tasks)

- Add `argv` to `TaskDefinition` / manifest validation.
- Add a small resolver that returns `list[str]` (or a typed argv model) given
  workspace/task/context.
- Extend `TaskCommandInvoker` to return either shell command or argv vector.
- Extend process adapter with `run_argv(argv, cwd, env)`.
- Keep cache fingerprints based on declared inputs unless TASK-18 changes the
  contract explicitly.
- Coordinate with TASK-18 for change-context placeholders and TASK-20 for Python
  context API.
