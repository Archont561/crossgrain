---
id: TASK-25
title: Benchmark and optimize cache-aware DAG scheduling
status: To Do
assignee: []
created_date: '2026-12-08T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - backlog/tasks/task-8 - Strengthen-cache-correctness-and-concurrency-guarantees.md
  - backlog/tasks/task-23 - Design-explainable-project-and-task-impact.md
type: spike
ordinal: 25000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Measure and improve Crossgrain's cache-aware execution of a selected task DAG. The runner already computes a prerequisite-first plan and schedules ready, independent tasks concurrently up to the configured jobs limit; the default limit is one. This task evaluates end-to-end planning, fingerprinting, cache lookup, scheduling, and process overhead. It does not propose replacing declared task edges with inferred dependencies or weakening cache correctness for speed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Document current run semantics: selected tasks and prerequisite closure, deterministic topological plan, readiness scheduling, configured concurrency, cache-hit behavior, failure/block propagation, and continuation of unrelated tasks.
- [ ] #2 Build representative synthetic DAG fixtures for chains, wide fan-out, fan-in, shared prerequisites, and mixed-duration independent tasks; include cold-cache, warm-cache, and mixed-hit runs.
- [ ] #3 Measure planning, fingerprint/cache lookup, scheduler, process startup, and total wall-clock costs separately where practical; record environment and repeatability limits.
- [ ] #4 Verify cache hits still satisfy prerequisite edges only when declared outputs meet the existing cache validity contract; verify failures never create reusable cache entries and do not release dependent tasks.
- [ ] #5 Compare sequential and parallel runs across job limits, confirming identical task selection, dependency order constraints, results, and required outputs; do not use unstable timing thresholds as ordinary CI pass/fail gates.
- [ ] #6 Identify the measured bottlenecks and propose the smallest optimizations, such as reducing redundant graph/fingerprint work or improving ready-task scheduling, without changing task semantics.
- [ ] #7 Record benchmark fixtures and a before/after result for any proposed optimization; require correctness parity and retain cache-disable/fresh-run controls.
- [ ] #8 Keep output restoration, remote caching, retries, resource-aware scheduling, and task execution on inferred dependencies out of scope unless measurements justify separate proposals.
<!-- AC:END -->
