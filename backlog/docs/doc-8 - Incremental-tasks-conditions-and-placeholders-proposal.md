---
id: doc-8
title: Incremental tasks conditions and placeholders proposal
type: specification
created_date: '2026-12-10T13:10:00Z'
---

## Status and scope

This is a design proposal, not implemented Crossgrain functionality or an approved final syntax. It records the ideas in TASK-17 through TASK-20. Crossgrain remains an orchestrator of ordinary commands and external checkers; this is not a new scripting language, a replacement for alint, or a requirement to use Prefect.

**TASK-55 review:** treat this document's placeholder and condition syntax as historical candidates only. Doc-12 settles the safe argv boundary, doc-13 and doc-31 distinguish incremental/Git contexts, and doc-14 remains normative for structured conditions. The proposal's `simpleeval` direction is rejected; no expression evaluator or dependency is accepted.

Today task inputs are used for watch, caching, and affected selection. `crossgrain affected SELECTOR --base REF --run` selects and runs tasks, but it does not supply changed-file lists to their commands. Commands execute through a shell. Named outputs from direct prerequisites are already provided through environment variables, including structured JSON. Do not confuse those artifacts with file-glob inputs.

## Distinguish the use cases

- **Task selection:** selectors and tags choose initial tasks; prerequisites still run. Git-based affected selection conservatively chooses tasks, not individual command arguments.
- **Incremental execution:** an opted-in task receives an explicitly defined subset of files. Other tasks retain full-run semantics.
- **Conditions:** a declarative gate decides whether a task executes. A condition is not a file input, a cache hit, or a replacement for affected selection.
- **Cache:** a successful cached result is not itself proof that a task was unaffected by a Git comparison. The current cache is local and not hermetic.

## Safe commands and placeholders

An argument-vector form could coexist with the current `command` form. Lists must expand into distinct arguments, not a shell fragment. Require a whole argument to contain a list placeholder; define whether scalar placeholders may be embedded. Exact field names remain open:

```toml
# Illustrative only: argv and incremental are not implemented.
[tasks.lint-python]
argv = ["ruff", "check", "--", "{affected_files}"]
inputs = ["project/**/*.py", "ruff.toml"]

[tasks.lint-python.incremental]
files = ["project/**/*.py"]
full-run-on-change = ["ruff.toml"]
```

Candidate placeholders include `{files}` for all matching existing files; `{affected_files}`, `{added_files}`, `{modified_files}`, and `{deleted_files}` for a defined change context; and `{staged_files}` for a separately defined Git-index context. Candidate scalar values include `{workspace_root}`, `{project_root}`, `{task_dir}`, `{project_name}`, and `{task_name}`. Named `{input:distributions}` and `{output:coverage}` could expose declared artifacts.

Questions to resolve before implementation:

- Reject unknown placeholders and ambiguous artifact names before side effects. Define behavior for project-only values in a root task, a missing artifact, and an empty list. Consider explicit skip, run, or error policies rather than one global rule.
- Do not concatenate untrusted file names into shell code. Preserve spaces, leading dashes, Unicode, newlines, and special shell characters; `--` helps with option parsing but is not shell quoting. Specify POSIX and Windows behavior and workspace/symlink boundaries.
- Detect command-line size limits. Batching is only safe when a task opts in and its operation supports it; otherwise fail clearly or use a supported response file or structured interface. Do not silently drop paths.
- Define ordering and deduplication, path bases, overlapping globs, ignored files, and whether recursive matching includes hidden files. Keep logs and plans useful without exposing environment secrets.

## Incremental file selection

Git affected runs and local incremental runs have different sources of truth. A Git-based run needs an explicit base and must account for staged, unstaged, untracked, deleted, and renamed files as appropriate to its stated contract. An index-based task must read index contents, not unstaged working-tree contents. Keep staged, working-tree, and CI baselines separate.

An optional local mode could compare input fingerprints against the task's **last successful** baseline. It should run all relevant files on the first run or when its state is invalid. Only update state after success, with an atomic update and an explicit concurrency strategy. A failure must not advance the baseline. Specify how to handle files modified during execution; do not mark unseen changes as processed.

Treat renames as deletion plus addition unless a richer representation is justified. Changed-file lists for Ruff should omit deleted files; cleanup tasks still need deletion records. A structured change record might carry added, modified, and deleted paths plus whether the run is full. Invalidate to a full run when a declared global dependency such as tool configuration changes. Consider tool and environment identity as well as configuration; document anything that remains untracked. If a Git base or snapshot is unavailable, use an explicit error or conservative full run, not an empty success.

Per-file execution is suitable only when a tool's semantics permit it. Test suites, import analysis, and cross-file transformations may need a full run. Generated-file tasks need an explicit mapping and safe deletion of stale outputs; do not reuse an aggregate output or cache record without proving it is complete. Define `--fresh`, watch, repeated runs, concurrent runs, and changes to prerequisites before implementing. See TASK-8 for broader cache correctness.

## Declarative conditions

A small structured `when` section could eventually test file existence or inherited environment values. These examples are illustrative:

```toml
[tasks.lint-python.when]
files-exist = ["project/**/*.py"]

[tasks.publish-check.when.env]
CI = "true"
```

Define AND/OR semantics, path scope, case handling, missing environment values, diagnostics, and the exact evaluation point. Conditions may depend on files created by prerequisites, so preflight, prerequisite execution, cache lookup, and watch re-evaluation need careful ordering. The plan should explain conditions without performing task side effects.

A skipped producer must not let a consumer silently use absent or stale required artifacts. Decide whether the consumer is blocked or explicitly skipped and how optional inputs work. Do not add general-purpose condition expressions or arbitrary evaluator commands by default. If Git-change conditions are introduced, require a defined base, include deletions, and fail or run conservatively on an unknown comparison.

## Optional typed Python task context

A public Python API could read and validate `CROSSGRAIN_INPUTS_JSON` and `CROSSGRAIN_OUTPUTS_JSON`, exposing typed `Path`, role, format, and direct-prerequisite producer metadata. The environment is untrusted and can be forged; typed access is not a security boundary. Specify missing and malformed values, duplicate artifact names, behavior outside a Crossgrain task, test injection, and compatibility with shell and other languages.

A context manager is optional: ordinary typed access should work without `with`. Add lifecycle behavior only for real resource ownership. Entering or exiting must not silently change the working directory, delete outputs, suppress exceptions, or bypass Crossgrain's output checks. Keep repository-specific helpers outside the installed Crossgrain package. TASK-4 also covers potential generated script helpers.

## Proposed order

1. TASK-17: design safe argument vectors and placeholder contracts.
2. TASK-18: design opt-in incremental execution and change contexts, building on TASK-17 and considering TASK-8.
3. TASK-19: independently resolve declarative conditions and skip propagation.
4. TASK-20: design typed Python task context, coordinating with TASK-4.

No implementation, remote upload, or publication is implied by recording these proposals.
