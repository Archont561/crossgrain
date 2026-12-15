---
id: TASK-37
title: Split cache fingerprint, store, and lock responsibilities
status: To Do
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
- [ ] #1 Extract fingerprint/key calculation and cache record persistence into focused collaborators with clear interfaces.
- [ ] #2 Isolate platform-specific lock handling behind a small adapter/protocol while keeping existing lock/wait semantics.
- [ ] #3 Preserve cache eligibility, invalidation, atomic store, and concurrency behavior; existing cache/execution tests remain green.
<!-- AC:END -->
