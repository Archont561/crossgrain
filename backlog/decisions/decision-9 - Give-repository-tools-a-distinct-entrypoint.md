---
id: decision-9
title: Give repository tools a distinct console entrypoint
date: '2026-12-13T00:00:00Z'
status: accepted
---

## Context

The repository-local Narthex app is packaged as `crossgrain-tools` but is
currently available only through `python -m tools`. The installed Crossgrain
user CLI already owns the `crossgrain` executable, while upstream Narthex's
developer tools own `narthex`. A direct, memorable command for repository
automation should not collide with either app.

## Decision

Expose the root `tools/` Narthex app as the `crossgrain-tools` console
entrypoint, targeting `tools.app:main`. Keep `python -m tools` as a supported
invocation and retain it in Crossgrain task declarations so those commands use
the task environment's Python interpreter. Keep the import package named
`tools` and physically located at repository root; do not re-export it under a
second module name, move it under `packages/`, or use Narthex's `narthex`
executable.

## Consequences

Direct interactive users can invoke `crossgrain-tools`; task automation keeps
its established `python -m tools` command form. The entrypoint adds no runtime
dependency to the installed Crossgrain CLI and does not turn the repository app
into a capability plugin. Tests and package metadata must keep the console
entrypoint distinct from `crossgrain` and `narthex`.
