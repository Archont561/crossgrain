---
id: doc-8
title: Isolock 0.2.1 release evaluation for Crossgrain
type: guide
created_date: '2026-12-08T00:00:00Z'
updated_date: '2026-12-08T00:00:00Z'
references:
  - backlog/docs/doc-7 - Isolock-Pixi-sandbox-evaluation.md
  - backlog/tasks/task-16 - Investigate-Isolock-integration-with-Crossgrain-environments.md
---

## Decision and executed result

The initial evaluation did not run v0.2.1. At the user's request, I then resolved Isolock 0.2.1 through Pixi for the `default` environment on `linux-64` and completed a full producer-to-clean-consumer publish/restore against a local bare Git remote. The default Linux profile restored successfully and passed offline Pixi/Python and Crossgrain CLI smoke checks. This is direct evidence for that profile, not a blanket support claim.

The GitHub release page still shows a release date of 2026-12-11, later than the declared evaluation date 2026-12-08. However, Pixi resolved the 0.2.1 conda package from the configured Prefix channel during this run. I record both observations rather than treating the page date as a reason to discard the executed result.

The `pixi.toml` range remains `>=0.2.0,<0.3`; `pixi.lock` now selects 0.2.1 only for `default/linux-64`. Other environments and platforms remain at 0.2.0. The generated project-level `isolock.toml` remains unchanged and uses an absolute seed path; the experiment used an isolated temporary profile.

## What the repository currently needs

Crossgrain's checked-in `pixi.lock` includes the editable PyPI workspace package `crossgrain = { path = "crossgrain", editable = true }`. Its Pixi environments are `default`, `docs`, and `release` (among others); the checked-in Isolock scaffolding is still standalone, Linux-only, pinned to 0.2.0, and has an absolute local `file://` seed source. It is not a portable restoration configuration.

Crossgrain's `require-env` implementation checks `PIXI_ENVIRONMENT_NAME`. Isolock activation itself does not set that Pixi marker. In the executed test, however, running the restored workspace through `isolock exec ... -- pixi run ...` invoked real Pixi activation and the child received `PIXI_ENVIRONMENT_NAME=default`. A bare `isolock exec ... -- python ...` received neither that marker nor `ISOLOCK_PIXI_ENVIRONMENT`. Do not confuse the two activation paths.

The earlier 0.2.0 experiment remains valid historical evidence: the editable source package blocked planning, a small profile exposed the Conda-only wheelhouse defect, and Pixi rejected the tested projected-root invocation. The 0.2.1 test below specifically used a named workspace-package omission and Pixi commands routed through `isolock exec`.

## v0.2.1 upstream behavior and Crossgrain test

The GitHub release page lists v0.2.1 and describes changes corresponding to the reports below. I installed and exercised the published package for the Linux default profile; the test setup and evidence follow.

- **Conda-only profiles:** Issue [#102](https://github.com/Archont561/isolock/issues/102) is marked fixed in v0.2.1. A Python profile only needs a wheelhouse when it actually contains PyPI wheels. This addresses the specific unnecessary-wheelhouse failure from the small experiment, not by itself Crossgrain's full profile restore.
- **Editable workspace package:** Issue [#98](https://github.com/Archont561/isolock/issues/98) and merged [PR #113](https://github.com/Archont561/isolock/pull/113) describe `omitted-workspace-packages`. Profiles can explicitly omit named source packages while retaining the locked third-party closure. An undeclared source package still fails. The omitted `crossgrain` package itself is not present after restore; it must be supplied/built separately if the restored environment needs to import it.
- **Restore-before-exec:** Issue [#100](https://github.com/Archont561/isolock/issues/100) says `isolock exec --restore` fetches from configured storage, verifies and materializes before launching. Offline restore is available as a sibling option; no public registry fallback is promised. This addresses the manual bootstrap gap, subject to testing the actual Crossgrain storage/profile setup.
- **Pixi invocation:** Issue [#99](https://github.com/Archont561/isolock/issues/99) rejects making an arbitrary restored launcher prefix pretend to be a real Conda environment. Merged [PR #117](https://github.com/Archont561/isolock/pull/117) directs workspace-manifest Pixi commands inside `isolock exec` to the actual locked workspace. I verified this with Crossgrain's manifest: `pixi run --locked --offline` executed Python and imported locked dependencies from the clean restored profile. I did not get a successful `pixi install` result in the follow-up attempt; that command timed out after 10 minutes with no output, and I terminated it.
- **Activation metadata:** Issue [#101](https://github.com/Archont561/isolock/issues/101) defines Isolock activation as distinct from Pixi activation. Bare Isolock activation does not set `PIXI_ENVIRONMENT_NAME`, `CONDA_PREFIX`, or `CONDA_DEFAULT_ENV`; a child run via the restored Pixi workspace did receive `PIXI_ENVIRONMENT_NAME=default`. Therefore Crossgrain's `require-env` guard can recognize the selected name in the tested `isolock exec ... -- pixi run ...` workflow. Do not manually spoof the marker outside actual Pixi activation.

Release page: [Isolock releases](https://github.com/Archont561/isolock/releases). Its v0.2.1 release notes enumerate changes including #108, #112, #113 and #117. The release page and issue comments are upstream statements, not an independent Crossgrain acceptance run.

## Executed producer-to-consumer test

The test ran in an isolated fixture under `.isolock-eval-v021/` so it did not replace Crossgrain's checked-in Isolock scaffolding.

1. `pixi update isolock --environment default --platform linux-64` resolved Isolock 0.2.1 from Prefix; `pixi run --locked isolock --version` printed `isolock 0.2.1`. The default Linux lock entry changed; `pixi.toml` and the version range did not.
2. Built a scratch producer and bare local Git storage remote. The profile used Crossgrain's copied `pixi.toml`/`pixi.lock`, selected `default` on `linux-64`, and declared `omitted-workspace-packages = ["crossgrain"]`. Isolock and Pixi seed binaries were pinned by observed SHA-256 and ingested as reviewed local artifacts.
3. Published the seed artifacts first (commit `e0f01311e3b89a716ac774e684cabd15d0e75cda`), then all 137 locked Conda/PyPI artifacts and the two lockfile inputs (payload commits `30b8641efeb4307fbdca6d8b57c8cf654534d5d8` and `c231b38d93b033432df7a6cfc2edf4901cf4790e`). Isolock generated plan digest `28461d02204fab76fb3d46bec607eec59460709a10a2966a0e71ad3e491878d8`; `plan --ci` reported locked inputs matched and all dependencies satisfied, while reporting the declared package omission. Published the profile to `refs/heads/isolock/v1` at `9edb686171b3f01e1ed65079a3b2fdf7d890f8d9`.
4. Made a clean consumer with the lockfiles and published plan, but no Isolock CAS/profile. `isolock exec --restore` fetched 141 selected blobs from the local storage remote and materialized the profile.
5. From that restored profile, `pixi run --locked --offline` successfully ran Python 3.13.18, imported pytest 8.4.2, PyYAML 6.0.3, pytest-bdd, and packaging 26.4. Through a source checkout supplied separately via `PYTHONPATH`, `python -m crossgrain validate` reported `Valid: 2 projects, 37 tasks`. The Pixi child saw `PIXI_ENVIRONMENT_NAME=default`; that marker came from real Pixi activation, not Isolock activation.

The local bare remote is `.isolock-eval-v021/storage.git` (177 MiB), with ref `isolock/v1`. The experiment used Linux x86-64 only. Producer ingestion downloaded original package archives to verify against the lock; consumer restoration fetched the published closure from the local Git remote. No packet capture was run, so this is not a network-isolation/security claim.

## Fixed, unsupported, and unverified

| Question | Status for Crossgrain |
|---|---|
| Isolock 0.2.1 available through configured Pixi channel | Confirmed; installed in default Linux environment and used for publication/restoration |
| Conda-only wheelhouse defect | Upstream says fixed in 0.2.1; this full profile included PyPI wheels, so that specific no-wheel case was not retested |
| Editable workspace package blocks planning | Resolved for this profile by explicit named omission; `crossgrain` itself was not in the payload and was supplied from a checkout for the CLI smoke test |
| Restore-before-exec from local storage | Passed; 141 selected blobs fetched into a clean consumer |
| `pixi run` from the restored workspace | Passed through `isolock exec`, including `--locked --offline` child runs and Crossgrain validation from the checkout |
| `pixi install --locked --offline` follow-up | Unverified: the invocation timed out after 10 minutes without output; process was terminated. Subsequent offline `pixi run` still passed |
| Crossgrain task environment marker | Passed for `default` under actual Pixi activation (`PIXI_ENVIRONMENT_NAME=default`); bare Isolock activation does not set it |
| `docs`, `release`, other named environments, macOS/Windows | Unverified; the completed publish/restore covers only `default/linux-64` |
| Portable seed/bootstrap setup | Unverified; the isolated test used a local seed source and does not repair the checked-in absolute-path scaffolding |

## Recommendation

The core 0.2.1 recovery path is now demonstrated for Crossgrain's full `default/linux-64` third-party dependency closure, using explicit omission of the editable project package and Pixi commands routed through `isolock exec`. This is a meaningful pass, not yet a supported all-environments/all-platforms adoption result.

Next, run the same producer/clean-consumer path independently for `docs` and `release`, resolve the `pixi install --locked --offline` timeout, test the intended target platforms, and decide/document how to build/install the omitted Crossgrain package. Only then promote the isolated profile into portable checked-in configuration and consider tightening the dependency range.
