---
id: decision-8
title: Keep backlog management outside the Crossgrain core
date: '2026-12-09T19:10:00Z'
status: proposed
---

## Context

The project needs planning without making the task runner own issue storage or team workflows.

## Decision

Prefer Backlog.md or another external system for work items, status, assignments, and discussion. Crossgrain may orchestrate an external integration or validation command.

## Consequences

This is a proposed architectural direction, not an approved feature commitment. Integrations should remain optional and avoid becoming task-graph semantics.
