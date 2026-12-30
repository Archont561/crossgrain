---
id: MILESTONE-2
title: Workflow core design
status: To Do
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 2000
---

## Goal

Define the local workflow discovery, safe schema/validation, plan-only compilation into the existing task DAG, and coherent context/condition semantics.

## Included tasks

- [ ] [TASK-56](../tasks/task-56%20-%20Design-native-workflow-discovery-schema-and-planning.md)
- [ ] [TASK-57](../tasks/task-57%20-%20Reconcile-workflow-context-and-condition-semantics.md)

## Dependencies and sequencing

TASK-17, TASK-18, and TASK-19 are complete. Complete TASK-56 before TASK-57.

## Exit criteria

- TASK-56 and TASK-57 design acceptance criteria are complete and their prerequisite designs are reconciled.
- Discovery, planning, and execution boundaries are explicit; no second scheduler or implicit execution is proposed.
