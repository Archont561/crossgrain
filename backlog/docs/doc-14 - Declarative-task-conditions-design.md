---
id: doc-14
title: Declarative task conditions design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is a design proposal, not implemented Crossgrain functionality or an approved
final syntax. It satisfies TASK-19 by specifying declarative task conditions: when
a task may be skipped, how conditions compose, when they are evaluated, how skips
propagate, and what diagnostics they produce.

Crossgrain remains an orchestrator of ordinary commands and external checkers.
Conditions are structured configuration evaluated by the runner. There is no
expression language, no shell snippet, no subprocess evaluator, and no embedded
script. TASK-55 rejects the proposal's `simpleeval` direction. This document remains
normative for task-local condition schema, timing, and skip propagation; doc-31
specifies only cross-workflow boundaries.

Conditions are distinct from:

- **task inputs** (`inputs`) — files used for cache fingerprints, watch snapshots,
  and affected matching. An input is not a skip gate.
- **selectors and tags** — they choose initial tasks; prerequisites still run.
- **cache hits** — a cache hit means a previous successful result is reusable; a
  condition skip means the task is not applicable in the current context.
- **affected-task selection** — affected selection decides which selected tasks are
  relevant to a change set; conditions decide whether a selected/planned task should
  execute.

## Current behavior (grounding)

- `TaskDefinition` (`crossgrain/src/crossgrain/models.py`) has no condition field.
  Tasks always execute unless blocked by a failed/blocked prerequisite or satisfied
  by cache.
- `ExecutionService.run` (`services/execution.py`) builds a plan, validates
  `require_env`/Pixi constraints, then executes tasks in DAG order. A task is
  `blocked` only when any prerequisite is `failed` or `blocked`. Otherwise it runs
  (or returns `cached` on a hit).
- `PlanningService`/`GraphService` compute prerequisite closure only; they do not
  evaluate runtime gates.
- `WatchService` reruns when input/project-source fingerprints change. It has no
  condition concept.
- `affected` selects tasks conservatively from changed paths and declared inputs; it
  does not evaluate conditions.
- `crossgrain explain` / plan output shows selected order and prerequisite edges, not
  skip reasons (there is no skip state today except cache/blocked/failed).

## Goals

- Provide a small, deterministic, declarative way to skip tasks that are not
  applicable to the current workspace state or environment.
- Make skip reasons visible in plan, run, watch, and affected output.
- Keep evaluation safe (no arbitrary code), workspace-bounded, and fail-closed on
  invalid configuration.
- Define skip propagation so dependents cannot silently consume missing required
  artifacts.

## Non-goals

- No expression language, templating, boolean DSL strings, or user-defined
  evaluators.
- No implicit coupling to cache, affected selection, or input globs.
- No remote/stateful condition sources.
- No automatic inference of conditions from inputs.
- No implementation in this task.

## Manifest shape (illustrative)

```toml
# Illustrative only: conditions are not implemented.

[tasks.lint-python]
command = "uv run ruff check project tests"
inputs = ["project/**/*.py", "tests/**/*.py", "ruff.toml"]

[tasks.lint-python.when]
# AND: every declared predicate must pass.
files_exist = ["project/**/*.py", "tests/**/*.py"]

[tasks.publish-check]
command = "uv run python -m build"

[tasks.publish-check.when.env_equals]
CI = "true"

[tasks.docs]
command = "uv run mkdocs build --strict"

[tasks.docs.when]
any = [
  { files_exist = ["docs/**/*.md"] },
  { files_exist = ["mkdocs.yml"] },
]
```

The `when` table is optional. A task with no `when` behaves exactly as today.

## Condition schema (AC #1)

### Scope

`when` is a task-local declaration. It is evaluated for that task only. It does not
change task identity, dependency edges, selectors, project ownership, or artifact
names.

The schema is strict (unknown keys are errors, matching existing manifest
discipline). Condition values must be fully structured data; strings are never
interpreted as expressions.

### Predicates

The initial predicate set is intentionally small:

| Predicate | Type | Meaning |
| --- | --- | --- |
| `files_exist` | list of non-empty glob/path strings | True when **every** listed pattern matches at least one existing filesystem path after resolution. |
| `any_files_exist` | list of non-empty glob/path strings | True when **any** listed pattern matches at least one existing filesystem path after resolution. |
| `env_present` | list of non-empty env var names | True when **every** named variable exists in the effective evaluation environment (value may be empty only if explicitly allowed by a future option; default is "set and non-empty"). |
| `env_equals` | map of non-empty env var name to string | True when **every** named variable exists in the effective evaluation environment and its value is exactly equal to the declared string. |

No other predicates are valid in the initial design. In particular there are no
`env_matches` regular-expression predicates, no `not`, no shell predicates, and no
`files_absent` in the initial schema (absence is easy to misread and can be added
later only with explicit semantics).

### Glob resolution

- Patterns are resolved relative to the task working directory (`task.cwd`), the same
  base used for task `inputs` and `outputs`.
- Resolution uses the same workspace-boundary rules as existing path handling
  (`safe_path`-equivalent): a pattern or match that escapes the workspace root is a
  configuration/error condition, not a match.
- Patterns use the same glob syntax/normalization family as existing task inputs.
  Matching is deterministic: normalize path separators to `/` for matching, sort
  matches in lexical order, and remove duplicates.
- `files_exist` / `any_files_exist` test filesystem existence at evaluation time.
  They do not consult Git, the cache, or declared task outputs.
- A pattern with invalid syntax is a configuration error diagnosed before
  execution side effects.
- Empty pattern lists are invalid (`files_exist = []` is an error). A condition that
  should always pass should be omitted; a condition that should always skip cannot
  be expressed as a silent empty match.

### Boolean composition

Composition is structural and explicit:

- The top-level `when` table is an **AND**: every declared predicate/key must pass.
- `all`: optional list of condition objects; true when every child object passes.
  Use for grouping inside `any`.
- `any`: optional list of condition objects; true when at least one child object
  passes.
- `all` and `any` lists must be non-empty when present. Empty groups are invalid;
  omit them rather than relying on vacuous truth or falsehood.
- A condition object may contain predicates and/or nested `all`/`any` groups, but
  nesting depth is limited by a small fixed cap (recommended: 3 levels) to prevent
  unreadable configuration; exceeding the cap is a configuration error.
- Evaluation is short-circuiting for runtime efficiency only; diagnostics must still
  be deterministic and report the failing/passing predicate(s) relevant to the
  outcome. Short-circuiting must not change the result.
- There is no implicit OR across top-level keys and no string expression form such as
  `"files_exist && env.CI == 'true'"`.

The minimal normal form is the top-level AND. `all`/`any` exist only for the small
cases that cannot be expressed as a flat AND.

### Deterministic diagnostics (AC #1)

Condition evaluation produces a structured result, not just a boolean:

- `status`: `passed` | `skipped` | `invalid`
- `task`: task key
- `reason`: stable machine-readable code (for example `condition.files_exist.no_match`,
  `condition.env_equals.mismatch`, `condition.env_present.missing`,
  `condition.invalid.schema`)
- `predicate`: the predicate kind/path in the condition object
- `details`: resolved pattern/value observations (without secret env values)

Rules:

- Never execute arbitrary evaluators.
- Never print secret env values in diagnostics. For `env_equals` / `env_present`,
  report variable names and whether the value was missing/different/present; do not
  echo the actual value unless the user explicitly opts in via a future debug mode
  (out of scope).
- Diagnostics must be deterministic for the same workspace state and environment.
- `crossgrain plan`/explain surfaces condition presence and the last-evaluated reason
  when available; it must not execute the task command to evaluate conditions that
  require runtime-only state unless the command is explicitly in an execution mode.
  For pure `files_exist` conditions, plan can evaluate them read-only. For `env_*`
  conditions, plan may evaluate against the current process environment and must label
  the result as environment-dependent.
- Invalid conditions are configuration errors (`invalid`) and fail closed before task
  execution.

## Evaluation timing (AC #2)

Conditions are evaluated at task-execution decision time, after prerequisite outcomes
are known and before command side effects.

The evaluation point is:

1. **Selector/plan** — select tasks and compute prerequisite closure as today.
   Conditions do not remove tasks from the plan graph; they annotate whether a task is
   eligible to execute when reached.
2. **Manifest/config validation** — invalid condition schema, invalid globs, empty
   lists, unknown keys, and workspace-escaping patterns fail before execution starts.
3. **Workspace/Pixi environment check** — existing `require_env` / Pixi checks run
   as today for the selected graph. A condition does not bypass an incompatible
   environment check for a task that would still be executed.
4. **Prerequisite execution** — prerequisites run first per normal DAG rules.
5. **Condition evaluation** — when a task is ready (all prerequisites succeeded),
   evaluate its `when` condition.
6. **Cache lookup / execution** — only if the condition passed. A skipped task does
   not consult cache, does not create/update cache records, and does not run.
7. **Watch evaluation** — on every watch iteration, conditions are evaluated again
   from current filesystem/environment state. A task that previously skipped may become
   eligible to run when its condition becomes true; a task that previously ran may become
   skipped.

Ordering details:

- **Conditions may depend on files created by prerequisites.** Therefore `files_exist`
  is evaluated after prerequisites succeed, not during initial planning. Plan-time
  display may show a provisional result, but execution is authoritative.
- **Environment conditions** read the effective task environment as Crossgrain would
  construct it for execution (process env plus task `env` overrides, subject to
  existing Pixi/env constraints). They must not read arbitrary shell state.
- **Output discovery** happens only after a command runs. Conditions cannot inspect
  produced outputs except indirectly through normal filesystem existence on a later
  evaluation (and only if the files exist at that point).
- **Affected selection** remains a selector/input concern. A task excluded by affected
  selection is not run and its condition is not evaluated. A task included by affected
  selection may still be skipped by `when`.
- **`--fresh`** bypasses cache hits only; it does not bypass conditions.

## Skip propagation (AC #3)

A condition skip is a distinct task outcome: `skipped` (reason: condition). It is not
`cached`, not `success`, and not `failed`.

### Default rule

If a task is skipped by condition:

- The skipped task records a deterministic skip diagnostic.
- Direct dependents that require that task's successful completion are **blocked**
  with reason `prerequisite skipped: <task>` unless they are themselves explicitly
  eligible to be skipped under a defined policy.

This is fail-closed for required artifacts. A consumer must not silently proceed with
absent or stale required outputs.

### Missing required artifacts and side-effect safety

- A skipped producer does not create, delete, or overwrite outputs.
- Crossgrain must not synthesize fake success/cache records for a skipped task.
- If a dependent declares/uses an artifact from a skipped prerequisite and that
  artifact is required for the dependent's command contract, the dependent is blocked.
  The diagnostic must name the missing producer result and the artifact/path when
  known.
- Existing stale outputs on disk are not treated as fresh results. The planner/executor
  must not "adopt" them because the producer was skipped.

### Optional input and explicit skip propagation (design option)

Some workflows may want "skip downstream if optional upstream was skipped". This is
only safe when explicit. The design reserves an opt-in consumer-side policy:

```toml
# Illustrative only.
[tasks.package.when]
all = [
  { files_exist = ["dist/**"] },
]
on_prerequisite_skip = "skip" # or "block" (default)
```

Default is `block`. `skip` is allowed only when the dependent itself has no required
artifact dependency on the skipped prerequisite's outputs. If a dependent opts into
`skip` but its command/artifact contract requires the skipped output, validation or
execution fails closed.

This field is part of the design for TASK-19 but can be deferred in implementation;
the default blocked behavior is the required safe baseline.

### Interaction with existing states

- `failed` prerequisite => dependent `blocked` (existing behavior).
- `blocked` prerequisite => dependent `blocked` (existing behavior).
- `skipped` prerequisite (condition) => dependent `blocked` by default (new behavior).
- A task with a passing condition follows normal cache/run behavior.

### Test fail-closed cases (AC #3)

The implementation/test plan must cover at least:

- condition false => task skipped, command not run, no cache record written;
- skipped producer with dependent expecting output => dependent blocked, no command;
- skipped producer with dependent opted into explicit skip and no required artifact =>
  dependent skipped with deterministic reason;
- condition true but command fails => normal failure (not skip);
- invalid condition schema => config error before execution;
- condition uses workspace-escaping pattern => config error;
- prerequisite fails before condition evaluation => dependent blocked as today;
- prerequisite creates file that satisfies dependent condition => dependent runs after
  prerequisite success;
- stale output from previous run exists but producer skipped => dependent blocked, not
  treated as success.

## Git-change conditions (AC #4)

Git-change conditions are optional and should not be part of the minimal initial
implementation unless TASK-18/TASK-23 foundations are present. If they are added,
they must follow these rules.

### Shape (illustrative)

```toml
# Illustrative only.
[tasks.lint.when]
git_changed = { base = "origin/main", patterns = ["project/**/*.py"] }
```

`base` is explicit. There is no implicit default branch, no `HEAD~1` guess, and no
"current merge base" fallback unless separately specified and audited.

### Required semantics

- The comparison context must be explicit (`git-base`/index/working-tree class,
  aligned with TASK-18 terminology). A condition cannot silently switch contexts.
- Changed-path evaluation uses normalized change records (added/modified/deleted/
  renamed/unknown) as defined by TASK-18.
- **Deleted paths count as changed.** A pattern match against a deleted or
  rename-old path satisfies a "changed" predicate when the task is responsible for
  cleanup or validation of removals.
- Renames are evaluated conservatively: both old and new paths are eligible matches
  unless the predicate explicitly declares otherwise.
- Unknown comparison result is fail-closed: if Git base resolution, diff, or
  untracked-status collection fails, the condition evaluates to `invalid`/error (or a
  conservative "run" policy only where explicitly configured). It must never evaluate
  to "not changed".
- An unavailable Git repository/worktree for a Git-change condition is an error with a
  diagnostic that names the missing comparison context.
- Git-change conditions are not evaluated in `crossgrain plan` as a silent empty
  result; plan must either show that evaluation requires the declared Git context or
  perform the declared comparison read-only.

### Conservative fallback

When a Git-change condition cannot be proven false, Crossgrain must behave
conservatively:

- comparison unavailable => error or explicit full-run equivalent, never skip;
- dirty-worktree ambiguity outside the declared context => error/conservative run;
- unsupported rename/status form => treat as unknown change and run conservatively.

This prevents a narrow Git comparison from suppressing required checks.

## Watch mode (AC #2 / interaction)

- Watch snapshots remain input/project-source fingerprints as today.
- Condition-only changes are not automatically watched unless their referenced files
  are already within watched inputs/sources. The design therefore recommends that
  `files_exist` patterns used as gates also be declared as inputs when watch-mode
  responsiveness matters; the docs must call this out.
- On rerun, each task's condition is evaluated again. A task can transition
  `skipped -> ready-to-run` or `ready-to-run -> skipped` across watch iterations.
- Watch output includes the condition reason when a task is skipped.

## Plan/explain output

Plan and execution output should expose condition state without exposing secrets:

```text
lint-python  [selected] condition=passed (files_exist: 2 patterns matched)
publish-check [selected] condition=skipped (env_equals: CI missing/different)
package      [selected] blocked (prerequisite skipped: publish-check)
```

The exact formatting is implementation-defined, but the reason code and relevant
predicate must be present.

## Validation and safety

- Validate `when` during manifest/config loading (schema, types, unknown keys, empty
  lists, invalid globs, invalid nesting).
- Reject unknown predicate names.
- Reject workspace-escaping patterns.
- Reject non-string env names/values.
- Do not evaluate shell commands.
- Do not leak env values in logs/errors.
- Keep condition evaluation read-only.

## Test plan (AC #3 / implementation guidance)

Unit tests:

- schema acceptance/rejection for every predicate and unknown keys;
- boolean composition (`all`/`any`, nesting limit, empty `any` rejection);
- `files_exist` / `any_files_exist` glob resolution, duplicate removal, sort, workspace boundary;
- `env_present` / `env_equals` with missing, empty, equal, different values;
- deterministic diagnostics and no secret leakage.

Integration tests (CLI/runtime):

- task skipped when condition false, command not executed;
- dependent blocked by default when prerequisite skipped;
- explicit dependent skip policy (if implemented) only for non-required artifacts;
- prerequisite-created file satisfies post-prerequisite `files_exist`;
- watch iteration evaluates condition again after file appears/disappears;
- `--fresh` does not bypass condition;
- affected-selected task still skipped by false condition;
- Git-change condition unavailable base => fail-closed/conservative error.

Fail-closed cases (required):

- invalid schema;
- invalid glob;
- workspace-escaping pattern;
- unknown comparison context / unavailable Git base for Git-change condition;
- skipped producer required by dependent.

## Implementation notes (for later tasks)

- Add `when` to `TaskDefinition` in `models.py` as a strict typed model.
- Carry parsed condition into `Task`/execution plan data.
- Evaluate in `ExecutionService` after prerequisite readiness and before cache/command.
- Add a `skipped` task outcome distinct from blocked/failed/cached/success.
- Extend plan/watch/affected output formatting to show condition reasons.
- Keep Git-change conditions behind the TASK-18 change-record model; do not implement
  custom Git parsing in condition evaluation.

No implementation is performed by TASK-19.
