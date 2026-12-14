---
id: TASK-16
title: Complete Git-backed offline Isolock profiles
status: Done
assignee: []
created_date: '2026-12-09T19:31:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-7 - Isolock-Pixi-sandbox-evaluation.md
  - docs/src/content/docs/how-to/offline-development.mdx
  - https://archont561.github.io/isolock/docs/guides/adoption
  - https://archont561.github.io/isolock/docs/reference/profiles-materialize
type: enhancement
ordinal: 16000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Integrate Isolock 0.2.2 so Crossgrain's five Linux Pixi environments can be restored from the `isolock/v1` Git storage ref and materialized without registry access. Keep the editable Crossgrain source checkout outside the payload. Finish with a real clean-checkout restore and offline task run; do not claim completion while the GitHub ref is absent or the docs Bun package closure is unsupported.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Pin Isolock 0.2.2 in Pixi and update the lockfile without broad dependency updates.
- [x] #2 Define Linux `linux-64` profiles for default, docs, release, gherkin, and jinja; omit the editable `crossgrain` workspace package and pin Isolock/Pixi seed digests recorded from downloaded artifacts (independent upstream checksum review remains open).
- [x] #3 Generate all five profile plans and the default profile bootstrap from portable GitHub storage configuration; validate manifest structure and SHA-256 field syntax (not source-byte matches); ignore CAS and materialized state.
- [x] #4 Document the Git-only transport boundary, offline restore commands, publisher ordering, Linux-only scope, and untrusted task-network limitation.
- [x] #5 Resolve why Isolock 0.2.2 rejects the repository Bun lockfile, or provide an explicitly reviewed supported offline representation without silently changing dependency resolution.
- [x] #6 Populate `https://github.com/Archont561/crossgrain.git` at `isolock/v1` with reviewed input and profile payloads using non-force publication; verify the remote ref contains every locked artifact.
- [x] #7 In a clean Linux checkout with cold caches, bootstrap the verified Isolock/Pixi seeds using only Git for transport, restore all five profiles, and run representative Crossgrain CLI/test tasks with registry access disabled.
- [x] #8 Confirm docs typecheck/build succeeds offline before marking the docs profile complete; if JS lock support remains blocked, narrow the claim and keep a separate follow-up.
- [x] #9 Add a manual Isolock publication workflow that verifies the configured GitHub source and `isolock/v1` ref, separates payload and profile publication, and restricts writes to the default code branch.
<!-- AC:END -->

## Implementation Notes

- Isolock 0.2.2 / chaste-bun 0.6.0 rejects the root Bun lockfile v2 (`lockfileVersion` 1) (Archont561/isolock#183). Duplicate-descriptor plan nondeterminism was worked around by deterministic dedupe in the derived lock (Archont561/isolock#184). The JS materializer rejects real `@types/*` tarballs whose top-level directory is not named `package/` (Archont561/isolock#185).
- Docs JS closure: derived docs-rooted v1 Bun lock (`.isolock/npm/docs/bun.lock`) + `isolock.catalog.json` + `isolock.toml` JS wiring; root `bun.lock` unchanged. The 12 `@types/*` tarballs were root-normalized (file contents preserved; dependency resolution unchanged) to satisfy #185. Reviewed payloads and all five Linux profiles are published to `origin/isolock/v1` (non-force). Docs profile plan `221426830d88cac5d724bf536ff2630cf29baa6ccda46ca46bff115781888e75` published by workflow run 49181917901.
- AC #7 proof (2026-12-13, clean git clone of `main` @ 1efffca, cold HOME/caches): `sh scripts/restore_isolock_profiles.sh --remote` restored all 5 profiles (default/docs/release/gherkin/jinja, linux-64) via Git transport + locked/offline sync. Under `unshare -rn` (no network; registry/DNS unreachable) with the restored default profile: `PYTHONPATH=$PWD/crossgrain/src $(readlink -f .pixi/envs/default/bin/python) -m crossgrain validate` => `Valid: 2 projects, 43 tasks`; representative pytest passed (`crossgrain/tests/crossgrain/services/test_affected.py`, `test_cache.py`, `crossgrain/tests/crossgrain/cli/test__app.py`, 9 passed).
- AC #8 proof (same clean restored checkout, `unshare -rn`): docs profile activated + materialized JS vendor `node_modules` symlinked into `docs/`; `bun run typecheck` (`tsc --noEmit`) passed; `bun run build` (`next build`, 26 static pages) passed with `NEXT_TELEMETRY_DISABLED=1`.
