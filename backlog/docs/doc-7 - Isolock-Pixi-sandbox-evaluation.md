---
id: doc-7
title: Isolock Pixi sandbox evaluation
type: guide
created_date: '2026-12-09T19:30:00Z'
updated_date: '2026-12-09T19:31:00Z'
---

## Scope

Evaluate Isolock 0.2.0, installed from the `archont561/archont561` Prefix channel, against Crossgrain's locked Pixi setup. The experiment used a disposable local bare Git repository, a producer, and clean consumers on Linux x86-64. It did not publish to GitHub, PyPI, or a Conda channel, and it did not test Windows, macOS or multiple Crossgrain environments.

## Initialization

`pixi run --locked isolock init` created `isolock.toml` and `isolock.ingest.json`. The default profile is `standalone` on `linux-64`; it pins only the running Isolock executable. It does not configure a Pixi profile or include the workspace's dependencies. The generated pin points to an absolute local `file://` path and is not portable. The files are scaffolding, not an adopted or publishable Crossgrain sandbox configuration.

## Real Crossgrain environment

In a disposable producer, a Pixi-backed profile was pointed at Crossgrain's real `pixi.lock`, including the editable local `crossgrain-prototype` dependency. After publishing seed binaries and lock inputs to a local storage branch, planning failed with `source packages are not permitted in a locked Pixi profile`. The full default environment, the other Pixi environments and the Bun workspace were not restored. The upstream profile guide explicitly lists Pixi source packages as unsupported.

## Small Conda and PyPI experiment

A separate Linux Pixi project used locked Conda Python, tomli and pip, plus a locked PyPI six wheel. The experiment verified and ingested the original archives by hash, published their bytes and the locked profile to a local Git storage branch, and cloned a fresh consumer. The consumer's generated shell bootstrap fetched 32 selected blobs from that local remote and materialized the profile.

After activation, Conda Python and tomli worked. PyPI six was available from a sealed local wheelhouse, but was not importable until running the profile's `pip install` wrapper. A profile without a Conda pip package could not run that wrapper. A previous profile containing Conda Python and tomli without any PyPI wheel failed materialization with `Python profiles require a locked wheelhouse`.

For an offline retest, the local storage remote was made unavailable and derived profiles, vendor trees, channels, workspaces, caches and projected environment were removed. With only the fetched CAS and reviewed seed data retained, `bootstrap.sh --offline` rebuilt the environment; the local pip wrapper installed six, and both `tomli` and `six` imported. Proxy variables pointed at a closed local port, but no operating-system network isolation or packet tracing was used.

## Integration constraints and observations

- The profile activation file changed PATH but did not set `PIXI_ENVIRONMENT_NAME` or `CONDA_PREFIX`. Crossgrain's current `require-env` guard would therefore reject a task after that activation unless the marker is separately provided; a marker alone is not proof of environment identity.
- Running the verified Pixi seed with `pixi run --as-is --offline` from the test consumer failed because Pixi 0.84.2 considered the projected environment moved. This may need a different integration or an upstream fix; no general workaround was verified.
- The 0.2.0 `ingest-pins` command printed a heading and trailing instructions around its JSON on stdout. Redirecting the complete output directly to a manifest failed schema validation; extracting the JSON object produced a usable manifest. The declared hashes were checked against downloaded artifacts, not independently audited for trust.
- Git transport fetched a broader storage snapshot, not only selected blobs. The test storage live tree was about 130 MiB and included the Pixi and Isolock seed executables.
- The Isolock launchers are not an operating-system or network security sandbox. Arbitrary programs can still perform I/O; use separate isolation when required.

## Conclusion

The earlier Isolock 0.2.0/0.2.1 experiment demonstrated local Git publication and offline restoration of a small compatible profile; its original Crossgrain Pixi lock was blocked by an editable local source package. The current 0.2.2 configuration omits the workspace package and can plan the five Linux profiles, but their current payloads remain absent. A separate throwaway roundtrip later passed for the earlier compact `default` fixture; it does not validate the current five profiles or production GitHub storage. Full repository sandboxing and multi-platform restoration remain unverified.

## Isolock 0.2.2 integration status

The repository now pins Isolock 0.2.2 and Pixi 0.84.2, declares Linux `linux-64` Pixi profiles for `default`, `docs`, `release`, `gherkin`, and `jinja`, and omits the editable local `crossgrain` package so the checkout remains the source under development. Profile plans, a default seed manifest, and the generated POSIX bootstrap are under `.isolock/`; the CAS and materialized outputs are ignored. The production storage source is `https://github.com/Archont561/crossgrain.git`, ref `isolock/v1`.

Local validation used a URL rewrite to the pre-existing local Isolock fixture repository; it did not publish to GitHub. `isolock config check` passed, and all five current profile plans were generated. They report 140, 152, 157, 31, and 33 selected artifacts respectively, with payloads still missing from the current generation. The production `isolock/v1` ref was not present during the direct plan attempt. Separately, a throwaway bare repository was initialized with an empty `isolock/v2` ref; Isolock 0.2.2 published fixture pins and a profile, and a cold checkout fetched 141 blobs, synced offline, and ran `crossgrain validate` successfully. That fixture predates the current five-profile configuration, so no current-profile cold restore or GitHub restore has been completed.

The manual `.github/workflows/isolock.yml` dispatch workflow now separates payload and profile publication, validates the configured GitHub source and `isolock/v1` ref, and restricts writes to the repository's default code branch. It has not been run against GitHub; the current manifests still require independent review and the production ref has not been populated.

The `docs` profile currently covers its Pixi environment only. Adding `javascript-lock = "bun.lock"` with Isolock 0.2.2 returned `invalid Bun lockfile` for the repository's lockfile, so the docs NPM closure is excluded rather than silently claiming it is offline. Until that is resolved, docs typecheck/build are not covered by this integration.

See the repository guide [Develop Crossgrain offline with Isolock](../../docs/src/content/docs/how-to/offline-development.mdx) and the upstream [getting started](https://archont561.github.io/isolock/docs/getting-started), [profile materialization](https://archont561.github.io/isolock/docs/reference/profiles-materialize), [ingestion](https://archont561.github.io/isolock/docs/guides/ingestion), and [adoption](https://archont561.github.io/isolock/docs/guides/adoption) guides for the current workflow and limitations.
