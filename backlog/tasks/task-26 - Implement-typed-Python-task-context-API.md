---
id: TASK-26
title: Implement typed Python task context API
status: Done
assignee: []
created_date: '2026-12-15T00:00:00Z'
updated_date: '2026-12-15T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-8 - Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/docs/doc-20 - Typed-Python-task-context-API-design.md
  - backlog/tasks/task-4 - Investigate-generated-script-utilities.md
  - backlog/tasks/task-20 - Design-typed-Python-task-context-API.md
type: task
ordinal: 26000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement the typed Python task context API designed in doc-20. Provide a small public `crossgrain.task_context` (or finalized name) module that reads `CROSSGRAIN_INPUTS_JSON` / `CROSSGRAIN_OUTPUTS_JSON` and exposes typed artifact metadata for task scripts, without moving repository-specific scripts into the package.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Add a public module exposing typed artifact/context objects (`Path`, role, format, producer) for direct prerequisite inputs and task outputs; distinguish named artifacts from manifest glob inputs.
- [x] #2 Validate JSON/env contract shape with clear typed errors for missing env vars, malformed JSON, wrong types, and missing artifact names; do not leak unrelated env values.
- [x] #3 Support `from_env()` / `from_json()` / `try_from_env()` (or equivalent) for runtime use and unit-test injection without mutating `os.environ` or the filesystem.
- [x] #4 Keep the API side-effect free (no cwd change, no output deletion, no exception suppression) and preserve existing shell/non-Python env contract compatibility.
- [x] #5 Add unit/integration tests covering parsing, lookup errors, injection, direct-prerequisite-only scope, and executor contract compatibility.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented the doc-20 task context API as `crossgrain.task_context` (canonical)
with `crossgrain.api` and top-level `crossgrain` re-exports. The module provides
frozen `TaskArtifact`/`TaskContext` objects for direct prerequisite inputs and
declared outputs (`path`, `role`, `format`, `producer`), `from_env()` /
`from_json()` / `try_from_env()` constructors, typed errors
(`TaskContextNotAvailable`, `TaskContextError`, `TaskArtifactNotFound`), and
JSON shape validation without env/filesystem side effects. Added unit tests for
parsing/validation/injection/lookup behavior and an executor integration test
confirming the real `CROSSGRAIN_*_JSON` contract (direct-prerequisite scope).
<!-- SECTION:FINAL_SUMMARY:END -->
