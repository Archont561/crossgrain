---
id: TASK-25
title: Benchmark and optimize cache-aware DAG scheduling
status: Done
assignee: []
created_date: '2026-12-08T00:00:00Z'
updated_date: '2026-12-14 21:45'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - backlog/tasks/task-8 - Strengthen-cache-correctness-and-concurrency-guarantees.md
  - backlog/tasks/task-23 - Design-explainable-project-and-task-impact.md
  - >-
    backlog/docs/doc-19 -
    Cache-aware-DAG-scheduling-benchmark-and-optimization.md
documentation:
  - >-
    backlog/docs/doc-19 -
    Cache-aware-DAG-scheduling-benchmark-and-optimization.md
type: spike
ordinal: 25000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Measure and improve Crossgrain's cache-aware execution of a selected task DAG. The runner already computes a prerequisite-first plan and schedules ready, independent tasks concurrently up to the configured jobs limit; the default limit is one. This task evaluates end-to-end planning, fingerprinting, cache lookup, scheduling, and process overhead. It does not propose replacing declared task edges with inferred dependencies or weakening cache correctness for speed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Document current run semantics: selected tasks and prerequisite closure, deterministic topological plan, readiness scheduling, configured concurrency, cache-hit behavior, failure/block propagation, and continuation of unrelated tasks.
- [x] #2 Build representative synthetic DAG fixtures for chains, wide fan-out, fan-in, shared prerequisites, and mixed-duration independent tasks; include cold-cache, warm-cache, and mixed-hit runs.
- [x] #3 Measure planning, fingerprint/cache lookup, scheduler, process startup, and total wall-clock costs separately where practical; record environment and repeatability limits.
- [x] #4 Verify cache hits still satisfy prerequisite edges only when declared outputs meet the existing cache validity contract; verify failures never create reusable cache entries and do not release dependent tasks.
- [x] #5 Compare sequential and parallel runs across job limits, confirming identical task selection, dependency order constraints, results, and required outputs; do not use unstable timing thresholds as ordinary CI pass/fail gates.
- [x] #6 Identify the measured bottlenecks and propose the smallest optimizations, such as reducing redundant graph/fingerprint work or improving ready-task scheduling, without changing task semantics.
- [x] #7 Record benchmark fixtures and a before/after result for any proposed optimization; require correctness parity and retain cache-disable/fresh-run controls.
- [x] #8 Keep output restoration, remote caching, retries, resource-aware scheduling, and task execution on inferred dependencies out of scope unless measurements justify separate proposals.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
- Ground the benchmark in current execution/planning/graph/cache code and the task-8/doc-10 semantics.
- Build disposable synthetic DAG fixtures (chain, fan-out, fan-in, diamond/shared prerequisites, mixed-duration independent tasks) and run cold/warm/mixed-hit cases through real `ExecutionService`.
- Measure planning, fingerprint/ticket, cache miss/hit/store, process startup, and end-to-end wall-clock costs separately; record environment and repeatability limits.
- Verify correctness invariants (cache-hit validity, prerequisite/failure blocking, unrelated-task continuation, sequential-vs-parallel parity, deterministic plan).
- Identify smallest safe optimizations and prototype one before/after in a disposable workspace without changing product code.
- Record findings in doc-19 and mark TASK-25 done.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Grounding: `ExecutionService` builds a prerequisite-first plan (`PlanningService`/`GraphService` DFS closure), validates runtime env constraints, then schedules ready tasks with a `ThreadPoolExecutor` up to `jobs` (default 1). Cache eligibility requires enabled cache, task cache, declared inputs, declared outputs, and declared prerequisite outputs. The execution path locks per task, refreshes fingerprint under lock, checks hit unless `--fresh`, invalidates on miss/failure path, executes, verifies declared outputs, and stores atomically only when fingerprint is unchanged. Failures/blockers do not release dependents; unrelated tasks continue.

Disposable `/tmp` benchmark (Linux, Python 3.11.2, 2026-12-14; small sample sizes, no CPU isolation, not a CI gate): fixtures covered chain/fan-out/fan-in/diamond/shared-prereqs/mixed-duration with cold, warm, and mixed-hit runs. Component medians (fan-out 9 tasks): planning 0.005 ms, fingerprint ~0.113 ms/task, ticket (includes fingerprint) ~0.117 ms/task, cache miss check ~0.003 ms/task, cache hit check ~0.036 ms/task, store ~1.297 ms/task, Python no-op process startup ~12.908 ms. Warm all-hits end-to-end was 5.837 ms (fan-out) / 3.307 ms (chain) versus cold 245.780 ms / 147.488 ms (`jobs=1`). Mixed-duration cold run improved from 384.603 ms (`jobs=1`) to 176.664 ms (`jobs=4`) with identical outputs/parity checks.

Correctness checks passed: warm cache hits, missing output forced rerun, failure returned false, dependent blocked, no cache record on failure, unrelated task continued, sequential vs parallel outputs identical, deterministic plan order. Mixed-hit runs showed only the invalidated task reran while other cache-valid tasks remained hits (including downstream tasks when upstream rerun produced identical output content).

Optimization prototype (disposable, no product-code change): defer ticket fingerprint until under lock (refresh computes once) to remove one redundant fingerprint per cache-eligible task. Before/after warm all-hits (21 tasks, 15 repeats): 12.943 ms median baseline vs 9.545 ms optimized (~26.25% faster, ~0.16 ms/task in this fixture), with parity checks passing (cold success, warm hit, failure blocks dependent, no cache record on failure). This is a candidate follow-up implementation; `store()` double-check remains intact.

Limitations: synthetic tiny-file workloads; absolute timings are environment-sensitive; no real large-repo fingerprint benchmark and no product code changed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Delivered TASK-25 as a measurement/design spike (`backlog/docs/doc-19 - Cache-aware-DAG-scheduling-benchmark-and-optimization.md`). The doc records current run semantics (selection/prerequisite closure, deterministic DFS plan, readiness scheduling, jobs default/override, cache-hit contract, failure/block propagation, unrelated-task continuation), synthetic DAG fixtures (chain/fan-out/fan-in/diamond/shared-prereqs/mixed-duration; cold/warm/mixed-hit), and disposable benchmark measurements separating planning, fingerprint/ticket, cache miss/hit/store, process startup, and end-to-end wall-clock costs with repeatability limits. Correctness checks confirmed cache-hit validity, missing-output rerun, no cache record on failure, dependent blocking, unrelated-task continuation, and sequential-vs-parallel output parity. The smallest safe optimization identified is removing one redundant pre-lock fingerprint by deferring ticket fingerprinting to the existing lock+refresh path; a disposable prototype showed 12.943 ms -> 9.545 ms median on a 21-task warm all-hits fixture (~26.25%) with parity preserved. No runtime code/semantics were changed and no unstable timing CI gate was added; remote cache, output restoration, retries, resource-aware scheduling, and inferred-dependency execution remain out of scope.
<!-- SECTION:FINAL_SUMMARY:END -->
