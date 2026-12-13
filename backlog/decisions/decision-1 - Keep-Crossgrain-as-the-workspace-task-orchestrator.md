---
id: decision-1
title: Keep Crossgrain as the workspace task orchestrator
date: '2026-12-09T19:09:00Z'
status: accepted
---

## Context

The workspace has multiple projects, external tools, and CI tasks. It needs one clear task graph without turning the runner into a package manager.

## Decision

Use canonical `crossgrain.toml` workspace and project manifests. Crossgrain plans and runs ordinary commands with explicit task dependencies, inputs, and outputs. Pixi provisions development environments; Crossgrain does not install tools or manage environments. Pixi named tasks are not used in this repository.

## Consequences

Project dependencies and task prerequisites remain distinct. Tools and checks are delegated. Crossgrain can reject an incompatible named Pixi environment but does not activate one.
