---
id: doc-4
title: Workspace automation and repository conventions
type: guide
created_date: '2026-12-09T19:09:00Z'
updated_date: '2026-12-09T19:10:00Z'
---

## Workspace and repository conventions

Crossgrain is an experimental workspace task runner. The canonical workspace manifest is `crossgrain.toml`; project manifests live under each discovered project root. Project dependencies and task prerequisites are different graphs. Crossgrain coordinates ordinary commands and does not provision environments.

## Layout

- `crossgrain/` contains the Python package, `src/`, `tests/`, executable Gherkin in `features/`, and its own manifest.
- `docs/` is a separate documentation project with a Crossgrain manifest and Bun dependencies.
- `scripts/` contains shared repository automation, including release workflow glue.
- `.github/workflows/` contains CI and release orchestration. Alint owns repository layout and workflow policy.
- `backlog/` stores Backlog.md records; the CLI is a development tool, not a Crossgrain dependency.

## Commands

```sh
pixi install --locked
pixi run --locked crossgrain validate
pixi run --locked crossgrain check
pixi run --locked crossgrain run lint-repo
pixi run --locked crossgrain run links
pixi run --locked -e docs crossgrain run docs:build
```

The `docs:build` and `docs:typecheck` tasks require the Pixi `docs` environment. Release build tasks require `release`. An optional task `require-env` compares the inherited Pixi environment name before executing the selected prerequisite graph or accepting cache hits. It is a convenience guard, not authentication or environment management.

## Hooks and checks

Install hooks in a Git checkout with `pixi run --locked lefthook install`. Pre-commit lints the Git index snapshot and checks links in staged Markdown and MDX offline; it does not scan unchanged documents when only a target is deleted. Commit messages are checked by Convco; pre-push runs tests except those marked `slow`. Full repository lint checks maintained local links offline; `crossgrain run links` also checks network URLs. Hosted CI and publication need independent verification.

## Release and license

Tag pushes and manual workflow runs drive repository release automation; manual runs default to rehearsal. Wheel, sdist and Convco release notes are generated; PyPI and GitHub publishing are separate gated jobs. This is not an implementation of generic `crossgrain release` commands. The workspace has a root MIT license; vendored styles retain their own licenses.
