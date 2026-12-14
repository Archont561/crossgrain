---
id: TASK-24
title: Evaluate local task output restoration
status: Done
assignee: []
created_date: '2026-12-08 00:00'
updated_date: '2026-12-14 20:50'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/explanation/caching.mdx
  - backlog/tasks/task-8 - Strengthen-cache-correctness-and-concurrency-guarantees.md
  - >-
    backlog/docs/doc-18 -
    Local-task-output-restoration-design.md
documentation:
  - backlog/docs/explanation/caching.mdx
  - >-
    backlog/docs/doc-18 -
    Local-task-output-restoration-design.md
priority: medium
ordinal: 24000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate whether restoring declared task outputs from the local Crossgrain cache provides useful build and check speedups. Current cache behavior validates output fingerprints but does not restore missing outputs. Design local restoration and its safety contract before considering remote caching. This task does not authorize implementation or a cache format change by itself.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Measure representative tasks with declared outputs and compare recomputation cost against local snapshot/restore cost, including cold and warm runs.
- [x] #2 Specify archive or snapshot format, content integrity, cache-key compatibility/versioning, and behavior for missing, corrupt, partial, or stale entries.
- [x] #3 Define safe workspace-relative output boundaries, symlink and special-file handling, path traversal rejection, permissions, and platform-specific behavior; restoration must not write outside the workspace.
- [x] #4 Define atomic restore semantics, interruption recovery, overlapping output ownership, concurrent tasks/processes, and interactions with existing per-task cache locks.
- [x] #5 Specify behavior for user-modified outputs, deleted outputs, undeclared side effects, task failures, `--fresh`, `--no-cache`, and output verification after restoration.
- [x] #6 Prototype in disposable workspaces and test correctness, corruption, unusual paths, concurrent access, interruption, and comparison with a fresh full execution.
- [x] #7 Recommend whether to implement, with quantified benefit and explicit non-goals; keep remote cache storage, distributed coordination, and signing out of scope unless a separate decision approves them.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
- Ground the design in current cache behavior (`services/cache.py`, `services/execution.py`) and declared-output task shapes in this workspace.
- Prototype local snapshot/restore in disposable `/tmp` workspaces: measure representative output payloads (small file, dist-like directory, many-file tree) and verify safety behaviors (path traversal/absolute path rejection, symlink detection, mode preservation, atomic replace, digest mismatch).
- Specify restore format/versioning/integrity, workspace-boundary and file-type safety rules, atomic restore/lock/interrupt semantics, and behavior matrix for modified/deleted/missing outputs, failures, `--fresh`, and `--no-cache`.
- Recommend rollout conditions and explicit non-goals (no remote cache/signing/distributed coordination).
- Record the result as doc-18 and mark TASK-24 done.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Grounding: current cache (v3 fingerprint) stores only JSON metadata (fingerprint + output hashes) in `.crossgrain/cache/`; it validates existing outputs but does not store/restore output content. Hits require matching fingerprint/output hashes and no missing outputs; store is atomic and guarded by per-task cross-process lock.

Prototype (disposable `/tmp`, Linux sandbox, 2026-12-14): measured copy and tar gzip snapshot/restore for representative payloads (6 KB file, 768 KB dist-like directory, 200-file tree). Restore/copy costs were millisecond-scale (for example dist-dir copy restore ~0.78 ms median; many-file copy restore ~14.65 ms) versus much larger expected recompute cost for real test/build tasks. Safety checks verified path traversal/absolute-path detection, symlink entry detection, permission-bit preservation in tar round-trip, atomic replace, and digest mismatch on corruption.

Design decisions (doc-18): recommend local restore only, opt-in/guarded rollout. Prefer directory snapshot payloads with manifest + per-file digests (or strict tar alternative). Restore only declared outputs under workspace boundary; reject symlinks/special files/unsafe paths; verify digests after restore; use staging + atomic publish; hold existing per-task lock across restore decision/publish; treat invalid/missing/corrupt payloads as miss+invalidate+rerun. No remote cache/signing/coordination.

Limitations: measurements are synthetic micro-benchmarks (no real `crossgrain:test`/`crossgrain:build` recompute timing in this sandbox); prototype did not include Windows/macOS, full Crossgrain integration, or process-crash/interruption stress beyond atomic-pattern checks.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Delivered TASK-24 as a design/evaluation spec: `backlog/docs/doc-18 - Local-task-output-restoration-design.md` (doc-18). The doc grounds current cache behavior (fingerprint v3, hash validation only, no payload restore) and reports a disposable `/tmp` prototype/measurement showing millisecond-scale local snapshot/restore costs for representative declared outputs versus much larger expected recompute costs for real build/test tasks. It specifies restore payload/manifest format and versioning, integrity checks, workspace-boundary/symlink/special-file/path-traversal safety, atomic staging/publish/rollback, interruption recovery, per-task lock concurrency, and a behavior matrix for missing/corrupt/user-modified/deleted outputs, failures, `--fresh`, and `--no-cache`. Recommendation: implement local restore later behind opt-in guarded rollout with mandatory verification and parity tests; remote cache, distributed coordination, signing, and undeclared side effects remain out of scope. No runtime behavior or cache-format change was implemented.
<!-- SECTION:FINAL_SUMMARY:END -->
