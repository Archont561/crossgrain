---
id: TASK-73
title: Add Lua data steps and unified workflow checks
status: In Progress
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-58
  - TASK-63
  - TASK-68
  - TASK-71
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/docs/doc-33 - Lua workflow steps and tools replacement feasibility.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
type: task
ordinal: 73000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement trusted, statically declared Lua data-transformation steps directly in Crossgrain workflows using Lupa. Lua and literal shell steps remain nodes in the existing task DAG and executor; Lua can transform declared values but cannot construct or mutate the graph or create a second scheduler. Extend `crossgrain check` to validate workspace/project TOMLs, workflow files, task references, and declared Lua/shell sources before execution.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Add a closed Lua workflow-step syntax with stable identity, declared typed inputs/outputs, direct dependency bindings, source path/content identity, and documented version behavior.
- [x] #2 Execute each Lua step through the existing Crossgrain DAG/executor with a fresh runtime and narrowly defined globals for immutable inputs, declared outputs, logging, and only approved workspace capabilities.
- [x] #3 Validate workflow syntax, bindings, output types, TOML manifests, Lua syntax, shell-step shape, and task references during `crossgrain check`, before any workflow side effects.
- [x] #4 Keep dependencies and outputs visible in the plan; support typed data passing between prior steps; prohibit runtime graph mutation, hidden dependencies, arbitrary scheduling, shell interpolation, and remote/GitHub `uses` actions.
- [x] #5 Keep Lua caching disabled unless a complete versioned fingerprint is specified and implemented. Bound logs and data sizes, map errors to stable workflow/job/step diagnostics, and do not claim in-process Lua is a sandbox.
- [ ] #6 Add unit/integration coverage for type/schema failures, syntax/runtime errors, declared globals, output contract violations, ordering, preflight-before-side-effects, cancellation/resource behavior, and shell/Lua platform checks.
<!-- AC:END -->

## Implementation Notes

- The user explicitly requested adding `lupa >=2.9, <3` to Pixi. That dependency exists, but runtime integration is not yet implemented.
- This is a built-in Crossgrain workflow step, not a plugin, plugin pack, macro system, or external runner.
- Scripts are trusted local code with caller OS permissions. Removing globals alone is not sandboxing.

## Completion Evidence

Implemented the closed `lua` step syntax (`lua.script`, typed `inputs`/`outputs`, direct `with` bindings), source hashing, plan-visible types/edges, and Lupa execution through the existing `ExecutionService` DAG. Lua runs with a fresh runtime, read-only recursive inputs, declared outputs, bounded structured logging/data, a best-effort instruction hook, and caching disabled. `crossgrain check` discovers and compiles workflows (including registered actions) and checks Lua syntax, task/output bindings, and shell availability before running configured checks. Added reference documentation and tests for the typed pipeline, syntax failures, immutable inputs, missing/mistyped outputs, data limits, instruction hook, plan metadata, and preflight ordering. On this Linux environment: 422 Crossgrain tests passed, 3 skipped; targeted Ruff/format and workflow JSON Schema checks passed. Remaining TASK-73 work: explicit cancellation/resource and supported-platform matrix coverage; in-process Lua remains trusted code, not a sandbox, and cannot be reliably hard-cancelled.
