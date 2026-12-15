---
id: doc-26
title: Optional backlog integration investigation
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is an investigation for TASK-10. It is not implemented Crossgrain
functionality.

This repository uses Backlog.md-style files under `backlog/` for tasks and docs.
Crossgrain currently has no runtime dependency on Backlog.md and no backlog-aware
task selection. Any integration must remain optional.

## Problem

Teams may want to connect planning artifacts (backlog items) with Crossgrain
projects/tasks (e.g. "which checks apply to this task?"). The risk is coupling
Crossgrain's deterministic task engine to an external planning tool's mutable
model, auth, or storage.

## Ownership boundary

| Concern | Owner |
| --- | --- |
| Workspace/project/task graph, execution, cache, policy orchestration | Crossgrain |
| Backlog item lifecycle (status, assignee, ACs, notes) | Backlog.md / planning tool |
| Optional mapping between backlog items and Crossgrain selectors | Separate adapter/script (or explicit config owned by the repo) |

Crossgrain must not become the system of record for backlog items.

## Storage boundary

- Backlog.md stores markdown task/doc files in the repository (filesystem). This
  is the only storage mode considered in scope for a local adapter.
- Crossgrain must not require a hosted backlog service, database, or network API.
- If a future adapter reads backlog files, it reads them as ordinary files; no
  hidden sync state inside Crossgrain cache.
- Any derived index may be regenerated and must not be authoritative.

## Synchronization and authentication

- **Local filesystem mode (default candidate):** no authentication, no network
  sync. The adapter reads `backlog/tasks/*.md` and maps fields explicitly.
- **Hosted/external backlog mode:** out of scope for initial design. If ever
  considered, credentials must be external (env/CI secret manager), never stored
  in Crossgrain config/lock/cache, and network access must be explicit and opt-in.
- No background sync daemon owned by Crossgrain.
- No write-back to backlog items during `crossgrain run/check` unless an explicit
  command is invoked.

## Candidate integration shape

A separate adapter/script, not core runtime behavior:

```sh
# Illustrative only: not implemented.
crossgrain-backlog affected --task TASK-10 --run check
python scripts/backlog_select.py --task TASK-10
```

Possible mapping inputs (explicit, repo-owned):

- task references a project name / selector in frontmatter or a sidecar mapping
  file;
- adapter resolves selector and invokes Crossgrain with normal CLI args.

Rules:

- Mapping is explicit. Backlog item IDs are never implicit task dependencies.
- Crossgrain task graph does not gain `depends_on_backlog` semantics.
- Missing/unknown backlog item is an adapter error, not a Crossgrain core error.
- Adapter may be tested independently of Crossgrain internals.

## What Crossgrain may expose (optional)

Small, generic hooks are acceptable if they remain backlog-agnostic:

- stable JSON output for plan/affected selection (already a general CLI concern);
- project/task metadata queries.

No Backlog.md-specific fields in `crossgrain.toml`.

## Test plan (for implementation)

- Unit: mapping parser resolves backlog item -> selector/project; unknown IDs
  fail clearly.
- Integration: adapter invokes Crossgrain CLI with expected selector; no network.
- Regression: core Crossgrain tests run with no `backlog/` directory present.
- Security: no credentials read/written by core; adapter docs mention env vars
  only for optional external mode.

## Recommendation

Keep integration as an external script/adapter. Do not add Backlog.md fields to
the Crossgrain manifest or scheduler. If demand is proven, standardize only a
generic "external selector provider" interface, not a Backlog.md-specific core
feature.
