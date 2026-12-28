---
id: decision-11
title: Stage the core package move and GitHub capability scaffold
date: '2026-12-13T00:00:00Z'
status: accepted
---

## Context

TASK-49 recommends moving the Crossgrain core under `packages/`, followed by a contained GitHub-template pilot. The plugin context, compatibility policy, and activation lifecycle still require implementation design. The repository-local Narthex app is a separate boundary and must remain in root `tools/`.

## Decision

- Move the existing core project to `packages/crossgrain` while preserving the `crossgrain` Python import name, distribution name, CLI command, project ID, and public behavior.
- Add a buildable `packages/crossgrain-github` project scaffold as the first capability candidate, and include package projects in the root Crossgrain workspace.
- Keep the scaffold inert: do not add a plugin entry point, plugin discovery, activation/configuration, or extract GitHub-template behavior until the public immutable context and plugin API compatibility/lifecycle contract are specified.
- Do not create placeholder documentation, release, or shared-template distributions. Evaluate those boundaries only after the GitHub pilot and concrete reuse evidence.
- Keep root `tools/` in place and independent of Crossgrain capability packages.

## Consequences

The core package path changes without changing the installed CLI or Python import path. The GitHub scaffold is independently buildable and has its own workspace tasks and import contract, but is not yet installed or activated as a runtime plugin. TASK-50 implements this first stage; plugin behavior and GitHub-template extraction require a separate follow-up.
