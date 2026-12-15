---
id: TASK-37
title: Split cache fingerprint, store, and lock responsibilities
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/tasks/task-8 - Strengthen-cache-correctness-and-concurrency-guarantees.md
  - backlog/docs/doc-19 - Cache-aware-DAG-scheduling-benchmark-and-optimization.md
  - crossgrain/src/crossgrain/services/cache.py
type: task
ordinal: 37000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`CacheService` currently combines fingerprint calculation, cache-key policy, record persistence, hit validation, and OS-specific lock handling. Split these responsibilities into small testable units while preserving the existing local non-hermetic cache contract.

Pattern fit: Strategy for fingerprint/key policy, Repository/Store for record persistence, Adapter for platform lock implementation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Extract fingerprint/key calculation and cache record persistence into focused collaborators with clear interfaces.
- [x] #2 Isolate platform-specific lock handling behind a small adapter/protocol while keeping existing lock/wait semantics.
- [x] #3 Preserve cache eligibility, invalidation, atomic store, and concurrency behavior; existing cache/execution tests remain green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Extracted `TaskFingerprintPolicy` in `crossgrain/src/crossgrain/services/cache.py` to own task fingerprint computation and cache key path derivation; module-level `fingerprint(...)` delegates to it for compatibility.
- Extracted `CacheRecordStore` to own cache record reads, hit validation, invalidation, and atomic store writes (including the existing double-check fingerprint guard).
- Isolated lock handling behind `FileLock` plus a `LockAdapter` protocol with `PosixLockAdapter`/`WindowsLockAdapter` implementations selected by platform; `CacheService.locked()` delegates to the file lock while preserving timeout/error semantics.
- Kept `CacheService` as the stable facade (`ticket/hit/store/invalidate/locked/refresh/output_hashes`, `LOCK_TIMEOUT_SECONDS`, `directory`) so execution/watch/core callers and existing tests remain compatible.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented TASK-37 by splitting cache responsibilities inside `services/cache.py` into focused collaborators: `TaskFingerprintPolicy` (fingerprint/key policy), `CacheRecordStore` (record persistence/hit/atomic store), and `FileLock` with platform lock adapters (POSIX/Windows). `CacheService` remains the compatibility facade used by execution and tests, and module-level `hash_path`/`fingerprint` exports remain stable. Verification: `ruff format`/`ruff check --select F821,F822,F823,E9,I001` clean for touched files; `pytest -q crossgrain/tests` passed (262 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
