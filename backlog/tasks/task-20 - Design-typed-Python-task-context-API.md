---
id: TASK-20
title: Design typed Python task context API
status: Done
assignee: []
created_date: '2026-12-10T13:10:00Z'
updated_date: '2026-12-14T00:00:00Z'
labels: []
dependencies: []
references:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/docs/doc-20 - Typed-Python-task-context-API-design.md
  - backlog/tasks/task-4 - Investigate-generated-script-utilities.md
type: spike
ordinal: 20000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Explore a public Python API for scripts to read Crossgrain task artifact metadata, using the existing structured environment contract rather than moving repository-specific scripts into the installed package.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define typed Path, role, format and producer access for direct prerequisite inputs and task outputs; distinguish glob inputs from artifacts.
- [x] #2 Specify JSON validation, missing or malformed values, name collisions, environment trust, behavior outside Crossgrain and unit-test injection.
- [x] #3 Evaluate a context-manager interface only for useful resource lifetime semantics; ensure no implicit working directory change, output deletion or suppressed exceptions.
- [x] #4 Specify compatibility and versioning of the environment contract while keeping shell and other language integrations supported.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-20 - Typed-Python-task-context-API-design.md` defining a
small `crossgrain.task_context` Python API over the existing
`CROSSGRAIN_INPUTS_JSON` / `CROSSGRAIN_OUTPUTS_JSON` contract. The design
specifies typed `TaskArtifact`/`TaskContext` access (`Path`, role, format,
producer; direct-prerequisite inputs vs own outputs), explicit distinction from
manifest glob inputs, JSON validation/error behavior (missing/malformed/wrong
type/lookup miss), env-trust boundaries (untrusted convenience layer, not a
security boundary), `from_env`/`from_json`/`try_from_env` construction for
runtime and unit-test injection, and a no-side-effect rule for optional
context-manager use (no cwd change, no output deletion, no exception
suppression). It preserves the existing env contract as the compatibility
surface (additive evolution, JSON authoritative, flat env vars and
shell/non-Python access remain supported) and includes an implementation test
plan. Design-only; no runtime implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
