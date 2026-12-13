# Crossgrain implementation

This directory contains the Python implementation behind the `crossgrain` command. The Python import package remains under `crossgrain` for this prototype migration; invoke the application with Crossgrain's command-line interface.

## Development

From the workspace root, use `crossgrain list` to inspect tasks and `crossgrain run 'PROJECT:TASK'` to run one. Consult the project `crossgrain.toml` for task commands and prerequisites. For Pixi-managed development environments, see the repository's [Pixi integration guide](../docs/src/content/docs/how-to/pixi-integration.mdx).
