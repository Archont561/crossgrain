# Crossgrain GitHub capability

<!-- Maintainer-authored guidance for the optional GitHub capability package. -->

## Scope

- Project root: `packages/crossgrain-github` (relative to the workspace root).
- This is an optional Crossgrain Pluggy capability. Its CLI is activated from the consuming workspace's root `crossgrain.toml`, not from this package's project manifest.
- Keep the plugin independent of Crossgrain private CLI, service, and adapter modules. Integrate through `crossgrain.api` and Narthex's public command-group API only.
- The plugin runs with the caller's OS permissions. Neither the plugin API nor Pluggy is a security sandbox.

## Behavior and safety

- Keep all template names and destinations explicitly allowlisted under `.github/`.
- Generation must remain explicit, previewable, non-destructive by default, and protected against unsafe paths and symlinks.
- Preserve the `generate github-templates` and `generate github-template` compatibility aliases while the `github` plugin is enabled. Remove them only in a planned breaking release after consumers have been notified and given a release window to install and enable the plugin explicitly.
- Do not add task-graph contributions or a second execution mechanism to this capability.

## Tasks and validation

- `crossgrain-github:check-boundaries`
- `crossgrain-github:test`

The package tests cover template safety and an enabled-plugin end-to-end CLI flow. Keep plugin activation and immutable-context behavior covered by the core plugin tests.
