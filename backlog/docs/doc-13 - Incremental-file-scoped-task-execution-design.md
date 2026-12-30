---
id: doc-13
title: Incremental file-scoped task execution design
type: specification
created_date: '2026-12-13T00:00:00Z'
---

## Status and scope

This is a design proposal for TASK-18. It is not implemented Crossgrain
functionality. It builds on:

- [Incremental tasks, conditions, and placeholders proposal](doc-8%20-%20Incremental-tasks-conditions-and-placeholders-proposal.md) (doc-8)
- [Safe task argv and placeholders design](doc-12%20-%20Safe-task-argv-and-placeholders-design.md) (doc-12, TASK-17)
- Cache correctness contract (TASK-8)

Crossgrain remains an orchestrator of ordinary commands. Incremental execution
is an opt-in performance mode for tasks whose tools can safely operate on a file
subset. Correctness comes before skipping work.

**TASK-55 review:** doc-31 defines the exact distinctions among `task.inputs`,
`affected_tasks`, derived `affected_files`, `git-base`, `git-merge-base`, `git-index`,
`working-tree`, and `explicit`. The existing `affected --base` contract remains
`git-base`; index/commit snapshots and context-bound cache identity are prerequisites
for execution, never implicit fallback to working-tree paths.

## Current behavior (grounding)

- `inputs` are glob patterns relative to task cwd. They are used for cache
  fingerprints (`services/cache.py`) and affected selection (`services/affected.py`).
  They are not passed to commands.
- `crossgrain affected --base REF --run` selects conservatively affected tasks
  (`git diff --name-only -z --no-renames <base^{tree}> --` plus
  `git ls-files --others --exclude-standard -z`) and runs selected tasks. It does
  not pass changed-file lists to commands.
- Cache records are local/non-hermetic (`.crossgrain/cache/<task-key-hash>.json`),
  keyed by task fingerprint (command, cwd, input file digests, manifests/project
  sources, env, require-env/pixi, outputs, dependency output digests). Cache hits
  skip execution only when fingerprint and output hashes match.
- Watch reruns when the task fingerprint snapshot changes.
- `--fresh` disables cache reuse for that run (`ExecutionService.run`); it does
  not currently mean "ignore incremental baseline" because no baseline exists.

## Goals

- Allow an opted-in task to receive a deterministic, safe subset of files.
- Keep full-run semantics as the default.
- Separate task selection, file-subset execution, and cache reuse.
- Define conservative behavior for unknown comparisons, missing baselines, global
  config changes, deletions, renames, and cross-file tasks.

## Non-goals

- No automatic inference of whether a tool is safe for per-file execution.
- No per-file cache records in v1 unless a later design proves them safe.
- No replacement of ordinary `command`/`argv` task execution.
- No remote/distributed baseline.

## Concepts

### Task selection vs incremental execution

- **Task selection** decides which tasks are in scope (explicit selector, tags,
  affected selection, watch-triggered rerun). It is conservative.
- **Incremental execution** decides which file arguments an in-scope task
  receives. It is opt-in per task and may choose a full run.
- A task may be selected but still execute as a full run.
- A task must not be skipped only because incremental selection produced an empty
  file subset unless the task explicitly declares that empty means "nothing to do".

### Full run

A full run means the task receives its normal full file scope (for example all
files matching configured `files` globs) and is executed with normal task/cache
semantics. Full run is the safe fallback.

### Change context

A change context is the source used to classify paths as added/modified/deleted
(or "changed" when kind is unknown). Change contexts are explicit and must not be
mixed implicitly.

## Manifest shape (illustrative)

```toml
[tasks.lint-python]
argv = ["ruff", "check", "--", { files = "incremental" }]
inputs = ["src/**/*.py", "ruff.toml"]

[tasks.lint-python.incremental]
mode = "opt-in"                # future-proof; v1 only opt-in
files = ["src/**/*.py"]          # candidate file scope
full_run_on_change = ["ruff.toml", "pyproject.toml"]
on_empty = "skip"                # explicit: no matching changed files => skip
on_missing_baseline = "full-run" # conservative default
on_unknown_change = "full-run"   # conservative default
```

Notes:

- This shape is illustrative; names may change during implementation.
- `files` defines the incremental candidate scope. It may default to task
  `inputs` only when the implementation can prove the inputs are file-selection
  globs and not broader cache-only dependencies; explicit `incremental.files` is
  preferred.
- `full_run_on_change` is evaluated against changed paths (and against dependency
  invalidation signals) before file-subset selection.
- `incremental` is ignored for tasks that do not reference incremental
  placeholders.

## Change contexts (AC #2)

Crossgrain must support these contexts as separate modes:

| Context | Source of truth | Intended use | Notes |
| --- | --- | --- | --- |
| `git-base` | Git comparison against an explicit base revision/tree | `affected`/CI/local explicit base | Required. |
| `git-index` | Git staged/index state | pre-commit/staged checks | Must not read unstaged working-tree contents. |
| `working-tree` | Current filesystem vs last-success baseline | local reruns/watch optimization | Not a Git diff. |
| `explicit` | Caller-provided changed path list | tests/tooling integration | No Git lookup. |

Rules:

- The context is selected explicitly by CLI/API. No implicit fallback from one
  context to another.
- `git-base` requires a base (`--base`). It uses a resolved tree object
  (`base^{tree}`) as today. If the base cannot be resolved, fail with a clear
  error (or `full-run` only when the caller explicitly requested conservative
  fallback; default is error for `git-base` commands).
- `git-index` compares staged changes (`HEAD`/index as appropriate for the mode).
  It must classify staged adds/modifies/deletes/renames from index metadata.
  Unstaged modifications are out of scope for this context.
- `working-tree` uses local baseline fingerprints (see below), not Git status.
  It may be unavailable when no baseline exists.
- If comparison data is unavailable or incomplete (no Git repo where Git context
  requested, shallow/invalid base, unreadable index, unsupported rename metadata
  when rename info is required), behavior is controlled by `on_unknown_change`:
  default `full-run` for safety; commands may opt into explicit error.

## Change record (AC #3, supports TASK-25)

Each context produces a normalized change record:

```text
{
  context: "git-base" | "git-index" | "working-tree" | "explicit",
  full_run: bool,
  reason: "...",            # when full_run is true
  files: [
    { path, status, old_path? }  # status: added|modified|deleted|renamed|unknown
  ]
}
```

Rules:

- Paths are workspace-relative POSIX-style strings, normalized like existing
  change paths.
- `renamed` is represented as `old_path` + `path` when rename data is available.
  For tools that only accept existing paths, the runner may also project a rename
  to `deleted(old_path)` + `added/modified(path)`; projection is explicit.
- Deleted paths are included in the record even when they are not passed as
  command file arguments.
- `unknown` status is conservative: it can force full run depending on task
  policy.
- The record is available to dry-run/plan output and tests. It is not exposed as
  shell text.

## Baseline and last-success state (AC #1)

### Baseline key

A local incremental baseline is stored per task key and per context namespace.
The baseline record must include:

- task key
- context (`working-tree` only for local baseline v1)
- workspace root identity
- task fingerprint inputs used for the baseline (at minimum: incremental file
  scope, full-run dependency globs, command/argv identity, env/require-env/pixi
  identity as applicable)
- per-file content digest (or equivalent stable fingerprint) for files in scope
- record version

The record lives under `.crossgrain/` (for example `.crossgrain/incremental/`),
not in the cache record, because it answers a different question than "can we
reuse outputs?".

### First run / no baseline

- If there is no valid local baseline for a `working-tree` incremental run, the
  task performs a full run (`on_missing_baseline`, default `full-run`).
- An empty baseline is different from no baseline: a missing record means unknown;
  "empty baseline" means previously successful run over an empty matching scope.

### Atomic last-success update

- Baseline is updated only after a successful task execution (exit code 0 and
  declared outputs present).
- Update is atomic (write temp + fsync + rename) and protected by the same
  per-task lock discipline used for cache operations.
- A failed run must not advance the baseline.
- A cancelled/interrupted run must not advance the baseline.

### Concurrent runs

- Concurrent invocations of the same task key serialize baseline read/decision/
  write under the task lock.
- While waiting for the lock, the runner must recompute the change context/baseline
  decision (similar to cache `refresh()`) so it does not act on stale state.
- Different task keys may run concurrently subject to normal scheduler rules.

### Changes during execution

- The runner captures the baseline snapshot used for the decision.
- After execution succeeds, it computes current file fingerprints and stores the
  new baseline only if the execution context is still valid:
  - recommended v1 rule: store baseline from the post-run snapshot of the full
    incremental scope; if files changed during execution, the next run will see
    those changes as modified (because fingerprints differ) and rerun them.
  - never mark unseen changes as processed.
- If the task command itself modifies source files in scope, those modifications
  become changes for the next incremental run unless they were part of the
  intended output contract. This must be documented.

## Full-run triggers (AC #3)

A task must run fully when any of these apply:

- task is not incremental-opt-in
- context is unavailable and policy is `full-run`
- no baseline / invalid baseline (`working-tree` context)
- any changed path matches `full_run_on_change`
- any changed path is a manifest/policy/tool-config dependency declared as
  full-run trigger
- the task's own command/argv/env/require-env/pixi identity changed since the
  baseline
- dependency outputs changed in a way that requires reprocessing all files and
  task is not proven file-partitionable
- change kind is `unknown` and policy is conservative
- requested by `--fresh-full` / equivalent explicit mode (see below)

Global dependencies (`full_run_on_change`) should include tool configuration and
workspace/project manifests relevant to the task. For v1, this is explicit config;
there is no hidden auto-detection.

## File-subset selection

When incremental mode is active and no full-run trigger applies:

1. Build the candidate file set from `incremental.files` globs (workspace-bounded,
   deterministic order, same matching rules as doc-12).
2. Intersect/relate candidate files with the normalized change record.
3. Produce the command file list by kind:
   - `modified`/`added`: include current path if it exists and is in scope.
   - `renamed`: include new path if in scope; include old-path deletion handling
     separately if the task owns generated outputs.
   - `deleted`: do not pass as an input file to tools that require existing files;
     route to cleanup/output-deletion logic when applicable.
4. Apply `on_empty` policy.

### `on_empty`

- `skip`: do not execute command; report skipped with reason.
- `pass`: execute command with no file-list args (only when explicitly set).
- `error`: fail before execution.

Default recommendation: `skip` for pure lint/check incremental tasks; `error` is
also acceptable. Do not default to `pass`.

## Deleted outputs and cleanup (AC #4)

Some tasks generate per-file outputs (for example source -> generated artifact).
For such tasks, deleting a source file may require deleting the corresponding
output.

Rules:

- No implicit cleanup for ordinary check tasks.
- Cleanup is allowed only for tasks that declare an explicit output mapping
  contract (TASK-23/this design extension): source pattern -> output path template.
- Cleanup deletes only declared workspace-bounded output paths derived from
  deleted/renamed-old source paths.
- Cleanup runs before/with the incremental execution plan and is logged.
- If mapping is ambiguous or resolves outside workspace, fail.

Without an explicit mapping, Crossgrain cannot know which output is stale.

## Cross-file tasks (AC #4)

Per-file incremental execution is safe only when tool semantics are local to the
selected files.

Must default to full run (or reject incremental opt-in) for:

- type checking / whole-program analysis
- test suites where selection is not tool-native and proven safe
- linkers/bundlers/global code generators
- tasks whose correctness depends on undeclared cross-file edges

Allowed examples (when configured): Ruff/formatter per-file linting, single-file
codegen with explicit mapping, file-local validators.

The manifest should require an explicit `mode = "per-file"`/equivalent opt-in so
users acknowledge the contract.

## Watch and --fresh (AC #4)

- `watch` continues to use fingerprints for "did something relevant change?".
  Incremental execution may be used when watch triggers a rerun of an opted-in
  task, but the change context must be explicit (`working-tree` baseline by
  default for watch).
- `--fresh` means "ignore cache hits" (existing behavior). It does not delete the
  incremental baseline.
- Add a distinct control for incremental baseline reset, e.g. `--fresh-incremental`
  or `--no-incremental-baseline` (name TBD). This forces a full run and may clear
  or ignore the baseline for that task.
- `--fresh` plus incremental mode: rerun command (no cache hit) but still allowed
  to pass incremental file subset unless baseline reset was requested.

## argv integration (TASK-17)

Incremental execution supplies file lists to argv placeholders defined by doc-12:

- `files = "incremental"` / equivalent structured placeholder resolves to the
  selected incremental subset (or full scope on full run).
- `changed_files`, `added_files`, `modified_files`, `deleted_files` are reserved
  names; TASK-18 defines their semantics for explicit change contexts.
- `staged_files` resolves only in `git-index` context.
- Deleted paths are excluded from file-argument lists unless a placeholder
  explicitly requests deletions.

No shell command interpolation is allowed.

## Diagnostics and safety

- Plan/dry-run output must show: context, full-run vs incremental, reason, file
  counts, and a bounded sample of paths.
- Errors must identify task key, context, baseline state, and invalid path/config.
- Never log env secret values.
- Never pass paths outside workspace.
- Never silently treat "unknown comparison" as "no changes".

## Test plan (AC #5)

- Ruff-style per-file linting: changed Python file subset passed via argv; unchanged
  files omitted; full run on formatter/config dependency change.
- First run/no baseline => full run; baseline stored only on success.
- Second run with no relevant changes => skip (if policy skip) or no command run
  as configured.
- Modified/added file => only those files passed to argv.
- Deleted file => removed from argv; cleanup only when explicit mapping exists.
- Renamed file => old+new handled per mapping/tool contract.
- Untracked file in git-base context => included as added/changed.
- Unusual paths: spaces, leading `-`, Unicode, and path-normalization edge cases are
  preserved and bounded by workspace checks.
- Failure => baseline not advanced.
- File changed during execution => next run detects it.
- Concurrent same-task runs => serialized; no stale-baseline reuse.
- Invalid baseline/corrupt record => conservative full run.
- `--fresh` reruns but does not discard the incremental baseline; a reset flag forces a full run.
- Watch rerun uses explicit working-tree context.
- Existing non-incremental task behavior unchanged.
