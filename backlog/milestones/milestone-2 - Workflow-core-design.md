---
id: MILESTONE-2
title: Workflow core design
status: Done
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 2000
---

## Goal

Define the local workflow discovery, safe schema/validation, plan-only compilation into the existing task DAG, and coherent context/condition semantics.

## Included tasks

- [x] [TASK-56](../tasks/task-56%20-%20Design-native-workflow-discovery-schema-and-planning.md)
- [x] [TASK-57](../tasks/task-57%20-%20Reconcile-workflow-context-and-condition-semantics.md)

## Dependencies and sequencing

TASK-17, TASK-18, and TASK-19 are complete. Complete TASK-56 before TASK-57.

## Exit criteria

- TASK-56 and TASK-57 design acceptance criteria are complete and their prerequisite designs are reconciled.
- Discovery, planning, and execution boundaries are explicit; no second scheduler or implicit execution is proposed.

## Completion evidence

TASK-56 and TASK-57 are complete as design-only work in doc-31. The v1 workflow boundary, validation/planning contract, file contexts, bindings, and condition semantics are reconciled with docs 12–14. Vale, Markdown lint, offline local-link checking, YAML front matter parsing, and `git diff --check` passed. Maintainer approval and any implementation authorization remain outstanding under TASK-55.
