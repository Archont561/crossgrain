---
id: TASK-16
title: Complete Git-backed offline Isolock profiles
status: In Progress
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
- [ ] #5 Resolve why Isolock 0.2.2 rejects the repository Bun lockfile, or provide an explicitly reviewed supported offline representation without silently changing dependency resolution.
- [ ] #6 Populate `https://github.com/Archont561/crossgrain.git` at `isolock/v1` with reviewed input and profile payloads using non-force publication; verify the remote ref contains every locked artifact.
- [ ] #7 In a clean Linux checkout with cold caches, bootstrap the verified Isolock/Pixi seeds using only Git for transport, restore all five profiles, and run representative Crossgrain CLI/test tasks with registry access disabled.
- [ ] #8 Confirm docs typecheck/build succeeds offline before marking the docs profile complete; if JS lock support remains blocked, narrow the claim and keep a separate follow-up.
- [x] #9 Add a manual Isolock publication workflow that verifies the configured GitHub source and `isolock/v1` ref, separates payload and profile publication, and restricts writes to the default code branch.
<!-- AC:END -->
