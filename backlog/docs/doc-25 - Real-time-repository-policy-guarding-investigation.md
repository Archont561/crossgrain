---
id: doc-25
title: Real-time repository policy guarding investigation
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is an investigation for TASK-7. It is not implemented Crossgrain
functionality.

`crossgrain watch` currently polls task inputs on an interval and reruns
selected tasks when fingerprints change (`services/watch.py`). It is an
orchestration convenience, not a real-time policy guard and not a security
boundary. Policy semantics belong to `alint` and configured external checkers;
Crossgrain orchestrates execution.

## Problem

Developers want fast feedback when a file change violates repository policy (e.g.
forbidden import, missing generated artifact, structural rule). Polling can be
too slow/noisy, while native filesystem watching can be platform-sensitive and
lossy. A design must not blur the line between "file changed" events and
"policy decision" ownership.

## Current behavior (grounding)

`WatchService.watch()`:

- snapshots planned task fingerprints (`PlanningService.plan(...).order` +
  `fingerprint()`);
- sleeps for `config.watch_interval`;
- reloads workspace/config, recomputes snapshot;
- if changed, emits "Change detected; rerunning." and executes selected tasks;
- on `CrossgrainError` during reload/snapshot, warns and continues;
- exits on `KeyboardInterrupt`.

Limitations: polling latency, no OS event coalescing, no per-file policy
classification, no partial graph invalidation beyond rerunning selected tasks,
and no distinction between "task inputs changed" and "policy-relevant change".

## Policy ownership

- **alint** owns structural policy definitions and rule semantics.
- **External checkers** own language/tool-specific checks.
- **Crossgrain** owns event observation, debounce/coalescing, task selection, and
  process orchestration.
- A guard mode must not embed policy decisions in filesystem watcher code except
  trivial routing ("which task(s) to run for this path").

## Event model (candidate)

Events are normalized file-change records:

```text
{kind: created|modified|deleted|renamed|overflow, path, time, source}
```

Rules:

- `overflow`/unknown means the watcher lost precision; trigger conservative
  rerun (full selected-scope check), not "no change".
- Renames may be emitted as rename or delete+create depending on backend; both
  must map to conservative task selection.
- Events are coalesced over a short debounce window (e.g. 100-500ms) to avoid
  duplicate runs.
- Paths are normalized relative to workspace root and filtered by workspace
  containment.
- Event handling is best-effort; missed events must degrade to polling or full
  rerun.

## Candidate backends

| Backend | Pros | Cons |
| --- | --- | --- |
| Polling (current) | Portable, simple, deterministic enough | Latency, wasted scans, poor for large trees |
| Native watcher (watchdog/FSEvents/inotify/ReadDirectoryChangesW) | Low latency, lower idle CPU | Platform quirks, queue overflow, rename semantics differ |
| Hybrid (native + periodic poll fallback) | Best practical reliability | More complexity |

Recommended prototype: hybrid. Native events trigger fast reruns; periodic poll
reconciles missed events.

## Failure behavior

- Watcher backend unavailable: fall back to polling with a warning.
- Overflow/queue loss: conservative rerun of selected policy tasks.
- Policy task failure: report failure, keep watching (unless `--once` mode is
  requested).
- Workspace/config reload error: warn and continue (current behavior).
- Repeated rapid failures: backoff to avoid tight crash loops.
- Never claim "policy passed" when events were dropped without reconciliation.

## Portability and performance constraints

- Must work on Linux/macOS/Windows (platform behavior differences documented).
- Ignore `.git/`, cache dirs, and configured excluded paths to limit noise.
- Bound memory: do not store unbounded event history.
- Bound CPU: coalesce bursts, avoid one-process-per-event; run selected tasks,
  not whole workspace by default unless configured.
- Handle large workspaces by scoping to selected projects/tasks/inputs.

## Prototype comparison with polling

Evaluate a prototype against current polling on the same repository:

- Median/p95 latency from file save to check start.
- CPU idle cost and CPU during burst edits.
- Missed-event behavior under rapid rename/delete/create.
- Correctness: same tasks selected after coalesced events as after polling.
- Portability: Linux/macOS/Windows behavior.

Current polling baseline: simple and reliable but latency is bounded below by
`watch_interval` and it rescans snapshots even when idle.

## Limitations

- Not a sandbox, not an enforcement boundary for malicious actors.
- Native watchers can miss events (overflow, network FS, container mounts).
- Fast feedback is not the same as correctness; full CI/policy runs remain
  authoritative.
- Some policy checks are expensive; real-time mode should select cheap/affected
  checks.

## Recommendation

Keep polling as the baseline. Prototype an optional hybrid watcher behind an
explicit flag (`--watch-backend=native|poll|hybrid`) that still delegates policy
to existing tasks/checkers. Do not implement OS-specific security claims or
policy evaluation inside the watcher.
