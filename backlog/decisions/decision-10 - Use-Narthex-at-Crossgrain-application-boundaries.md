---
id: decision-10
title: Use Narthex at Crossgrain application boundaries
date: '2026-12-13T00:00:00Z'
status: accepted
---

## Context

Crossgrain has two distinct command applications: the installed user-facing
`crossgrain` CLI and this repository's automation app under root `tools/`. Both
need typed command declarations and dependency wiring, but neither should move
business logic or task orchestration into a CLI framework. Narthex `0.1.0` is
an Alpha/prototype release, so the adoption carries explicit dependency risk.

## Decision

Use Narthex directly at both application boundaries. Keep CLI modules as the
composition layer and keep Crossgrain domain/services, task planning/execution,
and the public artifact `TaskContext` framework-independent. Treat the installed
CLI migration and repository-tools app as separately useful tracks; either can
remain without the other. Keep the repository app at root `tools/`, separate
from Crossgrain capability-package/plugin discovery.

Pin Narthex runtime and developer-tool packages to `0.1.0` in application
metadata and the locked development environment. Keep MCP disabled in both
apps. Do not expose task execution, release/publish, workspace mutation, or
secret-bearing commands through MCP without a separate authorization and threat
model decision.

## Consequences

Crossgrain takes an exact-pinned Alpha runtime dependency for the installed CLI
and retains the developer CLI only in the repository development environment.
Upgrades require deliberate review and CLI, task-context, repository-tool, and
cross-platform tests. Narthex may own parsing, help, dependency wiring, and
command output; Crossgrain remains the only task orchestrator and owner of
business behavior. See doc-29 for the current implementation and compatibility
contract.
