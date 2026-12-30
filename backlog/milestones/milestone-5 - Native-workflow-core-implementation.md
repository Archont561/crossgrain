---
id: MILESTONE-5
title: Native workflow core implementation and dogfood pilot
status: Done
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 5000
---

## Goal

Implement the explicitly approved local YAML task/shell workflow core in staged slices, beginning with static validation and discovery, then compile/run through Crossgrain's existing DAG, and finish with manual CLI dispatch and the additive read-only docs-task pilot.

## Included tasks

- [x] [TASK-62](../tasks/task-62%20-%20Implement-workflow-schema-validation-and-discovery.md)
- [x] [TASK-63](../tasks/task-63%20-%20Compile-workflow-core-into-existing-task-DAG.md)
- [x] [TASK-64](../tasks/task-64%20-%20Add-manual-workflow-CLI-and-docs-dogfood-pilot.md)

## Dependencies and sequencing

TASK-62 is the static contract and discovery foundation. TASK-63 depends on TASK-62 and integrates task references and explicit literal shell steps with the existing planner/executor. TASK-64 depends on TASK-63 and adds manual dispatch, plan/run parity, and the additive read-only docs-task dogfood workflow.

## Exit criteria

- Manual local workflow core supports strict YAML/JSON Schema/semantic validation, plan-only compilation, and run through the one existing Crossgrain DAG/executor.
- Task references preserve existing task identity, cache, conditions, and context behavior. Shell steps use only fixed supported shell profiles, literal script files, explicit workspace-contained working directories, and no cache or interpolation.
- Manual invocation is explicit. Discovery/listing is side-effect free. Plan and run resolve the same workflow and inputs.
- The read-only docs-task pilot proves parity without replacing root tools, callers, Lefthook, or hosted CI/release ownership.
- Existing task, hook, selector, cache, plugin, and hosted-workflow boundaries remain intact. No watch, plugin action, macro, Git-hook dispatch, hook installer, Lua runtime, `tools/` migration, or hosted workflow execution is included in this milestone.

## Progress evidence

TASK-62, TASK-63, and TASK-64 are complete. Static validation/discovery, invocation-local DAG compilation, fixed-profile manual shell/task execution, and the manual workflow CLI all use existing Crossgrain validation/planning/execution contracts. The additive docs-readonly pilot passes read-only plan/dry-run and direct-task selection/status/output parity checks. The full Crossgrain package suite passes (343 passed, 3 skipped); Ruff, formatting, Markdown lint, backlog config validation, and wheel packaging/runtime discovery checks pass. Root `tools/`, Lefthook, and hosted CI/release ownership remain unchanged. Later triggers, watch, plugins/actions, macros, Lua, and automation remain out of scope.
