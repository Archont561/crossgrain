# GitHub capability scaffold

<!-- Maintainer-authored guidance for this not-yet-activated capability project. -->

## Scope

- Project root: `packages/crossgrain-github` (relative to the workspace root).
- This package is a scaffold only. It does not yet register a CLI plugin or contain the GitHub-template implementation.
- Keep this project independent of Crossgrain's private CLI, service, and adapter modules.

## Tasks

- `crossgrain-github:check-boundaries`
- `crossgrain-github:test`

The plugin context, API compatibility rule, and activation lifecycle must be established before extracting behavior or registering an entry point.
