---
id: doc-11
title: Generic release lifecycle design
type: specification
created_date: '2026-12-13T00:00:00Z'
---

## Status and scope

This is a design proposal (TASK-12), not an implementation plan for publishing.
Crossgrain must not gain generic publish/release side effects beyond the existing
repository-specific GitHub Actions workflow until this design is accepted and
implemented deliberately.

## What exists today

- **Release units / version manifests** are implemented: `crossgrain.toml`
  `[[release.units]]` declares a unit (name, strategy, version, projects,
  manifests). `crossgrain release units|status|bump|stamp|check` manage versions
  and stamp manifests (`pyproject`, `json`, `rattler-recipe`, `python-module`,
  `version-file` adapters).
- **Lifecycle commands are scaffolds**: `crossgrain release plan|prepare|publish`
  exist but return "not implemented".
- **Repository release workflow is real and repo-specific**:
  `.github/workflows/release.yml` builds/tests/smoke-tests artifacts, verifies
  tag == package version, publishes to PyPI (trusted publishing), publishes the
  conda package to prefix.dev (trusted publishing/OIDC), and creates a GitHub
  Release with Convco-generated notes. It is triggered by `vX.Y.Z` tags or
  manual rehearsal dispatch.

## Release units

A *release unit* is the Crossgrain-owned versioning object:

- identifies one releasable thing (or coordinated group) by name;
- owns the authoritative version and the manifest locations to stamp;
- may map to one or more workspace projects, but is not the same as a project;
- is the source for `bump`/`stamp`/`check` (already implemented).

Open design point: a unit may later declare artifact roles and publish targets,
but those must be explicit data, not inferred from project kind.

## Generic artifact roles

Generic release should describe artifacts by role, not by tool-specific filename.
Candidate roles:

- `python-sdist`, `python-wheel` (built distribution)
- `conda-package`
- `changelog` / release notes
- `checksums` / provenance / attestation
- `archive` / generic bundle

Rules:

- artifact roles are declared or produced by explicit build outputs/tasks;
- publish backends consume declared roles, never glob blindly outside an
  approved output contract;
- each artifact has a stable identity (name/path + digest) recorded in a release
  plan/manifest.

## Lifecycle phases (proposed)

1. **Plan** (read-only): resolve release unit, base ref/tag, next version or
   provided version, affected commits/packages, required checks, and the artifact
   set. Output a machine-readable plan. No mutation, no publish.
2. **Prepare** (mutating, local/reviewable): bump/stamp manifests, generate
   release notes / `changelog` updates, optionally create commit/branch/tag
   *only when explicitly requested*. All mutations must be visible in diff and
   reviewable.
3. **Verify** (read-only/checking): assert clean/expected commit, tag/version
   match, artifacts exist, checksums/provenance present, tests/smoke checks
   passed.
4. **Publish** (side effects, gated): upload/publish only an approved plan's
   artifacts to explicitly configured targets. Must require explicit human
   intent and a trusted execution context.

`release plan` may be safe to implement first. `prepare`/`publish` require
stronger guardrails.

## Approval and trust boundaries

- **Human approval boundary:** version selection, tag creation/push, and any
  external publish are explicit operator actions. No autonomous publishing.
- **Trusted context:** publishing runs only in a trusted CI environment with
  scoped credentials (OIDC trusted publishing or environment-scoped secrets).
- **Provenance:** published artifacts must come from a verified commit/tag and a
  reviewed build output; never from an unverified local working tree.
- **No secret leakage:** release commands must not print secrets; tokens/keys are
  injected by the environment, not stored in manifests.
- **Idempotency/safety:** publish operations should be explicit about
  existing-artifact behavior (`skip-existing`/fail) per target.
- **Rollback/recovery:** design must define how to recover partial publishes
  (e.g. PyPI done, conda failed) without moving version tags silently.

## Repository workflow vs future generic release API

The existing `.github/workflows/release.yml` is **repository-specific** and remains
the source of truth for this repo's releases:

- it knows this repo's package name/layout, Pixi envs, conda recipe, prefix.dev
  channel, PyPI trusted publishing, and GitHub Release conventions;
- it encodes repo policy (rehearsal mode, tag verification, smoke matrix);
- it may call Crossgrain for version/build/verify helpers.

A future generic Crossgrain release API must be:

- **declarative**: targets/artifacts/credentials declared in manifest/config, not
  hard-coded;
- **backend-pluggable**: PyPI, prefix.dev/conda, GitHub Releases, registries as
  backends behind stable roles/contracts;
- **dry-run first**: plan/verify are default-safe; publish is opt-in;
- **composable with repo workflows**: generic commands may be invoked by GitHub
  Actions, but GitHub Actions is not the only possible executor;
- **not a wrapper around this repo's script names**: repo scripts may evolve or be
  replaced by generic backends without changing the user-facing model.

## Non-goals

- No automatic publish on merge.
- No hidden version bumps.
- No generic secret management.
- No support for rewriting published artifacts/tags as a normal path.
