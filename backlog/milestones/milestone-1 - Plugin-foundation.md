---
id: MILESTONE-1
title: Plugin foundation
status: To Do
created_date: '2026-12-13'
updated_date: '2026-12-13'
type: milestone
ordinal: 1000
---

## Goal

Deliver the base optional plugin contract and GitHub capability pilot. This is a separate implementation track and enables the workflow-action design.

## Included tasks

- [ ] [TASK-51](../tasks/task-51%20-%20Implement-plugin-context-and-github-capability-pilot.md)

## Dependencies and sequencing

TASK-50 is complete. This milestone can run alongside MILESTONE-2; TASK-58 must wait for TASK-51.

## Exit criteria

- TASK-51 acceptance criteria are complete, including immutable context/settings, compatibility and lifecycle behavior, safe optional loading, and the GitHub capability pilot.
- Core-only installation and existing CLI behavior remain compatible; plugin actions do not contribute dynamic task-graph behavior.
