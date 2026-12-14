# Crossgrain

[![CI](https://github.com/Archont561/crossgrain/actions/workflows/ci.yml/badge.svg)](https://github.com/Archont561/crossgrain/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/crossgrain/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/Archont561/crossgrain/blob/main/LICENSE)

Crossgrain is an experimental, workspace-aware task runner for coordinating ordinary commands across projects. Define projects and tasks in `crossgrain.toml`; Crossgrain plans prerequisites and runs the resulting task graph. It does not install or manage environments.

## Install

```sh
pip install crossgrain
```

Requires Python 3.11 or newer.

## Quick start

Create a `crossgrain.toml` workspace manifest, then run:

```sh
crossgrain validate
crossgrain list
crossgrain plan check
crossgrain check
```

Crossgrain coordinates tasks; it does not provision toolchains or environments. Use your existing environment manager (for example Pixi, `uv`, or a virtual environment) to install and run tools.

## Documentation

- [Repository](https://github.com/Archont561/crossgrain)
- [Installation guide](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/how-to/install-crossgrain.mdx)
- [First workspace tutorial](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/tutorials/first-workspace.mdx)
- [Pixi integration](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/how-to/pixi-integration.mdx)
- [Prototype limitations](https://github.com/Archont561/crossgrain/blob/main/docs/src/content/docs/explanation/limitations.mdx)

## Status

Crossgrain is a prototype. Generic release planning/publish commands are scaffolds; repository release automation is handled separately in CI.

## License

[MIT](https://github.com/Archont561/crossgrain/blob/main/LICENSE). Third-party
notices for vendored material are in
[THIRD_PARTY_NOTICES.md](https://github.com/Archont561/crossgrain/blob/main/THIRD_PARTY_NOTICES.md).
