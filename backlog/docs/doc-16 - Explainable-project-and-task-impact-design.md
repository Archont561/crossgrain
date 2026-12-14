---
id: doc-16
title: Explainable project and task impact design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is a design and validation proposal, not implemented Crossgrain functionality and
not approval to add an unrestricted policy DSL or enable aggressive skipping. It
satisfies TASK-23 by specifying a conservative, explainable model for selecting policy
and other tasks from workspace changes.

Crossgrain remains an orchestrator of existing tasks and external checkers. Impact
selection decides which declared work is required; it does not replace checker
semantics, policy ownership, or CI enforcement.

## Current behavior (grounding)

Current implementation (`services/affected.py`, `services/impact.py`,
`services/changes.py`, `cli/impact.py`, `cli/tasks.py`):

- **Change source:** `crossgrain affected` / `impact` use `git_changes(root, base)`.
  The Git adapter compares `merge-base(base, HEAD)` to `HEAD` plus staged/unstaged
  worktree changes and untracked files. It raises when the base revision is missing or
  the worktree is not a Git repository.
- **Project impact (`AffectedService.project_reasons`):** a changed path is assigned to
  the deepest project whose directory contains it. If a changed path matches no project
  directory, it is treated as an unknown workspace change and **every project** is
  conservatively marked affected. Project dependency propagation then marks dependents
  affected (`dependency <name> is affected`).
- **Task impact (`AffectedService.affected`):** for a selected task, reasons start with
  project reasons (project tasks) or with `workspace changes: ...` for root tasks when
  changes exist. Then each declared task `inputs` glob is matched against changed paths
  (relative to task `cwd`, using `fnmatch` against the changed path resolved under the
  workspace root). A matching input adds `declared input <path> matched <pattern>`.
  Prerequisite tasks are traversed and add `prerequisite <task> is affected`. A task is
  selected when it has any reason.
- **Impact CLI (`crossgrain impact --base ...`):** reports project-level reasons.
  `ImpactService` also adds a reason when a task is affected by cross-project
  inputs/prerequisites even without a declared project dependency edge.
- **Affected CLI (`crossgrain affected --base ... [--run]`):** reports selected affected
  tasks with reasons and can run them. It does not expose a stable JSON schema.
- **Selectors/plan:** selectors choose initial tasks; planning adds prerequisite
  closure. `--tag` filters selected tasks.
- **Project `sources`:** `ProjectMetadata.sources` exists (default `["**/*"]`) and is
  validated to stay within workspace bounds, but current affected selection uses project
  directory containment, not source-glob matching.
- **Cache inputs:** task `inputs` are used for cache fingerprinting and watch
  snapshots. Missing/undeclared inputs have specific cache behavior (`inputs = []`
  means no input files; omitted inputs means command/env-only fingerprint).
- **No stable JSON impact/affected contract** exists today.

## Goals

- Make impact selection conservative, explainable, and testable.
- Separate concerns that are currently conflated: project ownership, impact scope,
  cache-correctness inputs, and execution selection.
- Ensure narrow selection never silently omits required checks.
- Preserve existing full-run semantics unless a narrower mode is explicitly requested
  and proven safe by declared metadata.

## Non-goals

- No unrestricted policy DSL or policy engine in Crossgrain.
- No aggressive skipping by default.
- No replacement of checker-native baselines.
- No remote cache or build-system-specific package graph assumptions.
- No implementation in this task.

## Concepts and terms (AC #1)

The model distinguishes these concepts:

| Concept | Purpose | Current state |
| --- | --- | --- |
| **Project root/ownership** | Which project owns a path by directory containment. | Implemented by deepest project path prefix match. |
| **Project `sources`** | Declares files that belong to the source surface of a project. | Declared/validated; not used by current affected selection. |
| **Task `inputs` (cache correctness)** | Files whose content affects task result and cache fingerprint. | Implemented for cache/watch and used by affected as an input-match signal. |
| **Task impact scope** | Files/changes that should select a task when evaluating impact. | Not a separate field today; currently approximated by project ownership + task inputs + dependency propagation. |
| **Workspace-level paths** | Paths outside any project or shared/global config paths that may invalidate broad sets of work. | Unknown paths conservatively affect every project. |
| **Selection** | Initial tasks chosen by selector/tags/impact mode. | Implemented. |
| **Prerequisite closure** | Dependencies required to execute selected tasks. | Implemented by planning/graph. |
| **Invalidation** | A reason to widen selection or fail closed. | Partially implicit (unknown path => all projects). |

### Separation rule

- **Cache correctness inputs** answer: "can a previous successful result be reused?"
  They must be complete for correctness.
- **Impact scope** answers: "which tasks should be considered affected by this
  change?" It may be narrower only when explicitly declared safe.
- If impact scope is omitted, default to the conservative existing behavior (project
  ownership + declared task inputs + prerequisite closure + workspace/global
  invalidation). Do not infer a narrow scope from incomplete metadata.

## Proposed model (AC #1, AC #6)

### 1. Project-level impact

A project is directly affected when:

- a changed path is inside the project root (existing behavior), or
- a changed path matches the declared project `sources` when source matching is
  enabled for the comparison (future explicit mode), or
- an explicit project-level impact rule matches (future; not required now).

A project is indirectly affected when:

- a project dependency is affected (existing behavior), or
- a task owned by the project is affected through cross-project inputs/prerequisites
  (existing impact-service behavior).

Unknown project ownership for a changed path is workspace-global impact (see AC #2/#3).

### 2. Task-level impact

A task is directly affected when any of these are true:

- **Project impact:** task belongs to an affected project and task impact mode is
  project-scoped (default conservative mode).
- **Declared input match:** changed path matches a task input glob (existing behavior).
- **Explicit impact scope match:** changed path matches `impact.inputs`/`impact.paths`
  (future optional field) when explicitly configured.
- **Global invalidation:** a workspace/shared invalidation rule applies.

A task is indirectly affected when:

- a prerequisite task is affected (existing behavior), or
- a dependent policy requires it (not by default; only explicit dependency edges).

### 3. Task inputs for cache correctness

`inputs` remain the cache/watch correctness surface. No change to existing meaning.

Possible future addition (design only): `impact` block separated from `inputs`.

```toml
# Illustrative only.
[tasks.lint]
inputs = ["project/**/*.py", "pyproject.toml", "../../uv.lock"] # cache correctness
impact = { paths = ["project/**/*.py"] } # optional narrower selection scope
```

Rules:

- `impact.paths` may only narrow selection relative to a conservative baseline; it must
  not suppress global invalidation.
- If `impact.paths` is absent, use conservative default (project impact + task inputs +
  global rules).
- `impact.paths` must not be interpreted as cache inputs.
- Any new field requires schema validation and explicit docs before use.

### 4. Workspace-level paths and propagation

Workspace-level paths include:

- root `crossgrain.toml` and relevant workspace config;
- shared tool/config files used by many tasks (for example `.alint.yml`, lockfiles,
  hook/lint configs) when declared as global invalidation inputs;
- files outside any project root;
- unclassified paths (cannot be mapped confidently).

Propagation:

- project dependency graph: dependent projects inherit affected status (existing).
- task dependency graph: prerequisite closure is included when running selected tasks
  (existing planning behavior); affected explanation must distinguish direct impact from
  prerequisite inclusion.
- cross-project task deps/inputs: may affect owning projects (existing impact service).

## Invalidation and conservative fallback (AC #2, AC #3)

### Invalidation matrix

| Change / condition | Required behavior |
| --- | --- |
| File changed inside project root | Mark project affected; evaluate task-level reasons. |
| Changed file matches task input | Mark task affected with input-match reason. |
| Workspace manifest/root config changed (`crossgrain.toml`, workspace policy/tool config declared as global) | Global invalidation: select all tasks in scope or fail closed for impacted command. |
| Project manifest changed (`project/crossgrain.toml`) | Affect that project and dependents; tasks owned by project are eligible. |
| Policy configuration changed (for example `.alint.yml`, policy scripts) | Invalidate all tasks that declare or are mapped to that policy surface; if mapping unknown, global invalidation. |
| Lockfiles/shared tooling changed (`pixi.lock`, `uv.lock`, tool version files) when declared/global | Invalidate tasks that depend on that toolchain; if ownership unknown, conservative broad selection. |
| Unclassified path (no project owner, not recognized as safe shared path) | Conservative: affect all projects/tasks in selected scope. |
| Added/deleted/renamed files | Treat as changes. Deleted/renamed-old paths still count for impact. Renames may be represented as delete+add but must not be dropped. |
| Unknown change kind | Conservative broad selection or explicit error. |
| Unavailable Git comparison (not a repo, missing base, command failure) | Explicit error by default for `affected`/`impact`; no empty success. |
| Shallow/incomplete Git history where merge-base/diff is not trustworthy | Explicit error or conservative full selection; never narrow selection. |
| Invalid impact config (bad glob, unknown field, escaping path) | Config error before execution. |
| Undeclared impact scope for a narrow mode | Fall back to conservative default or reject narrow mode; never silently skip. |

### Conservative rules (AC #3)

- **No unexplained empty success.** If impact cannot be computed safely, commands exit
  with an error explaining why. "No selected tasks affected" is allowed only when
  comparison succeeded and no conservative rule applied.
- **Unknown means broad, not narrow.** Unknown ownership/kind/comparison => all selected
  tasks in scope (or error), depending on command contract.
- **Deletion is impact.** Deleted files can require cleanup, regeneration, or policy
  revalidation.
- **Renames are impact.** Both old and new names may match different scopes.
- **Config errors fail closed.** Invalid selectors/config/globs/paths are errors.
- **Narrow mode is opt-in.** Default behavior remains equivalent to conservative full
  selection semantics for required checks.

## Explanation model (AC #4)

Every affected/impact decision must be explainable as structured reasons.

### Reason categories

- `project.direct` — changed path is inside project root.
- `project.source` — changed path matched project source surface (when enabled).
- `project.dependency` — project dependency affected.
- `workspace.unclassified` — changed path outside known project ownership.
- `workspace.global_input` — shared/global config or tool input changed.
- `task.input` — declared task input matched changed path.
- `task.impact_scope` — explicit task impact scope matched (future).
- `task.dependency` — prerequisite/dependency task affected.
- `task.policy` — policy/task mapping selected task (future explicit mapping).
- `comparison.invalid` — comparison unavailable/incomplete; conservative fallback/error.

### Human output

Human output should group by task/project and show stable reason lines:

```text
crossgrain:check
  - project.direct: crossgrain/src/crossgrain/cli/tasks.py
  - task.input: crossgrain/src/crossgrain/cli/tasks.py matched crossgrain/src/**/*.py
  - task.dependency: prerequisite crossgrain:test is affected

crossgrain:test
  - project.direct: crossgrain/src/crossgrain/cli/tasks.py
```

For excluded tasks in an explain/plan mode, show:

```text
docs:build
  - excluded: no direct impact, no dependency impact, no global invalidation
```

### JSON output (stable contract)

Add a versioned JSON shape (illustrative):

```json
{
  "version": 1,
  "command": "affected",
  "base": "origin/main",
  "comparison": {
    "kind": "git",
    "status": "ok",
    "base_ref": "origin/main",
    "merge_base": "<sha>"
  },
  "changes": [
    {"path": "crossgrain/src/crossgrain/cli/tasks.py", "kind": "modified"}
  ],
  "selected": ["crossgrain:check"],
  "tasks": [
    {
      "task": "crossgrain:check",
      "affected": true,
      "direct": true,
      "reasons": [
        {
          "code": "task.input",
          "message": "declared input crossgrain/src/crossgrain/cli/tasks.py matched crossgrain/src/**/*.py",
          "path": "crossgrain/src/crossgrain/cli/tasks.py",
          "pattern": "crossgrain/src/**/*.py"
        }
      ]
    }
  ],
  "excluded": [
    {
      "task": "docs:build",
      "reasons": [{"code": "excluded.none", "message": "no matching impact reason"}]
    }
  ]
}
```

Rules:

- JSON field names/order/content are versioned and testable.
- Reason codes are stable; messages may be improved but should remain diagnostic.
- Include comparison status and conservative-fallback markers.
- Include enough data to diagnose unexpectedly broad/narrow plans (matched path, pattern,
  owning project, dependency source).

## Current command behavior and compatibility (AC #6)

### Current commands

- `crossgrain affected <selector> --base REF [--run] [--tag ...]`
  - selects tasks by selector/tags, computes conservative affected set, prints reasons,
    optionally runs selected affected tasks.
- `crossgrain impact --base REF [--json]`
  - reports project-level impact reasons.
- `crossgrain plan <selector> [--tag ...]`
  - shows prerequisite closure; no change comparison.
- `crossgrain run <selector> [--tag ...]`
  - executes plan (full selection by selector), not change-filtered.

### Compatibility constraints

- Keep existing command names and default full-run semantics.
- `run` without `affected` remains full selection.
- `affected --run` remains conservative.
- New fields/flags are additive and opt-in.
- Avoid new syntax unless needed; prefer extending existing `affected`/`impact`/`plan`
  explanation surfaces.
- Do not make `sources` matching change default behavior without parity evidence.

### Possible additive surfaces (design only)

- `crossgrain affected --json` for stable machine-readable reasons.
- `crossgrain impact --json` versioned schema (already exists partially; formalize).
- `crossgrain plan --base ...` or `crossgrain explain` impact mode as a future
  read-only explanation surface (only if it reuses the same impact engine).
- optional task `impact` config only after AC #5 parity and migration plan.

## Validation and parity tests (AC #5)

Validation must compare optimized/narrow selection against the full required-check set.

### Fixture matrix

Build disposable fixtures covering:

- project-only source change;
- project manifest change;
- root/workspace manifest change;
- shared policy config change (`.alint.yml`, lint config, workflow config);
- lockfile/tooling change;
- task input change;
- cross-project task dependency/input change;
- added file;
- deleted file;
- renamed file;
- untracked file;
- unknown/unclassified path outside projects;
- docs-only change;
- mixed changes across two projects;
- missing base / shallow clone / non-git directory.

### Parity rule

For each fixture, define:

- **full required set**: tasks/checks required by conservative full-run policy.
- **optimized set**: tasks selected by narrow/impact mode.

Pass criteria:

- optimized set includes every task in full required set (no false negatives), or the
  command fails closed.
- extra tasks in optimized set are allowed (false positives) but should be explained.

### What equivalence can and cannot be proven (AC #5)

Can be proven (within fixture scope):

- selected task set equality/superset relative to declared full required set;
- reason-code presence for direct/dependency/global invalidation cases;
- fail-closed behavior for unavailable/incomplete comparisons.

Cannot be proven universally:

- that undeclared side effects are irrelevant;
- that the behavior of an external tool depends only on declared inputs;
- that a narrow file subset is semantically equivalent for all tools (see TASK-18);
- that missing Git history/environment data would have produced the same comparison.

Therefore narrow selection is opt-in until parity evidence exists for a specific task
class/workflow.

## Adoption and compatibility path (AC #7)

1. **Phase 0 (now):** keep conservative defaults. Improve explanation quality and JSON
   contracts without changing selection semantics.
2. **Phase 1:** add explicit global invalidation config for shared inputs (workspace
   manifests, policy files, lockfiles) with tests.
3. **Phase 2:** add opt-in task-level impact scope (`impact.paths`) only for tasks that
   declare safe narrow semantics; default remains conservative.
4. **Phase 3:** enable file-level narrowing for selected task classes (format/lint
   style tools) after fixture parity and TASK-18 execution model.
5. **Phase 4:** consider default-on narrow selection only for proven-safe classes;
   keep global invalidation and fail-closed fallback.

Compatibility rules:

- existing manifests remain valid;
- missing new fields mean old behavior;
- no silent behavior change for existing `affected`/`impact` commands except additive
  explanation fields;
- CI required checks continue to use conservative/full paths until explicitly migrated.

## Risks and controls

- **False negative (missed required check):** mitigated by conservative fallback,
  global invalidation, and parity tests. This is the highest-severity risk.
- **False positive (too much work):** acceptable when explained; optimize later.
- **Unclear explanations:** mitigated by stable reason codes and JSON schema.
- **Config drift:** invalidation lists can become stale; require tests and ownership.
- **Git edge cases:** shallow clones, missing base, rename/delete quirks; fail closed.

## Implementation notes (for later tasks)

- Reuse TASK-18 normalized change records (`added/modified/deleted/renamed/unknown`)
  instead of plain path lists where possible.
- Add a reason model object (code/message/path/pattern/source) shared by impact and
  affected services.
- Keep `AffectedService` conservative by default; add opt-in narrowing behind explicit
  config/flags.
- Version JSON output and add golden tests.
- Coordinate with TASK-25 (scheduling) only after selection semantics are correct.

No implementation is performed by TASK-23.
