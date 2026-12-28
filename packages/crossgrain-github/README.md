# Crossgrain GitHub capability

This package is the monorepo scaffold for the optional GitHub contribution-template capability described in [doc-30](../../backlog/docs/doc-30%20-%20Crossgrain-capability-packages-and-plugin-architecture-design.md).

The scaffold is intentionally not registered as a Crossgrain plugin yet. GitHub-template behavior remains in the core package until the public plugin context, compatibility contract, and migration tests are implemented. Keep this package independent: it must not import private Crossgrain CLI or service modules.

## Development

Run `crossgrain-github:test` and `crossgrain-github:check-boundaries` from the repository workspace. The Python package is buildable on its own with its `pyproject.toml`.
