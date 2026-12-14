---
id: doc-19
title: Cache-aware DAG scheduling benchmark and optimization
type: other
created_date: '2026-12-14 21:30'
---

## Scope

This spike measures the current cache-aware task DAG execution path in
Crossgrain and records the smallest safe optimization opportunities. It does not
change task semantics, does not infer dependencies, does not weaken cache
correctness, and does not add output restoration, remote caching, retries,
resource-aware scheduling, or unstable timing-based CI gates.

Grounding:

- `crossgrain/src/crossgrain/services/execution.py` (`ExecutionService`,
  `TaskCommandInvoker`)
- `crossgrain/src/crossgrain/services/planning.py` (`PlanningService`)
- `crossgrain/src/crossgrain/services/graph.py` (`GraphService`)
- `crossgrain/src/crossgrain/services/cache.py` (`CacheService`, `fingerprint`)
- `crossgrain/src/crossgrain/services/selectors.py` (`SelectorService`)
- `backlog/docs/doc-1 - Crossgrain-prototype-architecture.md`
- `backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md`
- `backlog/tasks/task-8 - Strengthen-cache-correctness-and-concurrency-guarantees.md`
- `backlog/tasks/task-23 - Design-explainable-project-and-task-impact.md`

## AC #1 - Current run semantics

Selected tasks and prerequisite closure:

- `SelectorService.select(selector, tags)` resolves the initial selected task set
  (root task name or scoped `project:task` / path-glob selector) and applies tag
  filters. It raises when no tasks match.
- `PlanningService.plan_selected(selected)` delegates to
  `GraphService.task_order(selected)`.
- `GraphService.task_order()` performs a depth-first walk over task dependencies
  (`task.deps` / declared prerequisite refs) and appends a task only after its
  prerequisites have been visited. The result is the prerequisite closure in
  deterministic topological order (selected tasks plus required prerequisites).
- The plan is built before execution (`ExecutionService.run()` computes it, then
  validates runtime requirements, then schedules).

Deterministic topological plan:

- Graph nodes and edges are deterministic (`GraphService.task_graph()` sorts
  nodes; edges follow node/dependency order).
- Task ordering is deterministic for the same selected list and manifest graph:
  DFS visits prerequisites in declared dependency order and records first
  completion in `result`.
- Cycle detection raises `CrossgrainError` for task cycles and project cycles.

Readiness scheduling:

- `ExecutionService.run()` keeps `pending` tasks from the plan order and a
  `running` future map.
- It scans plan order and submits a pending task only when all its direct
  prerequisites are in `success` state and `len(running) < jobs`.
- It waits with `concurrent.futures.wait(..., FIRST_COMPLETED)`, records
  success/failure, then loops.
- If tasks remain pending with no running futures and none became ready, it
  raises `"scheduler stalled"` (defensive invariant).

Configured concurrency:

- `jobs` comes from resolved settings (`CrossgrainSettings`, default `1`), with
  CLI/env/manifest precedence handled by settings resolution. `--jobs/-j`
  overrides for run/affected.
- The executor uses `ThreadPoolExecutor(max_workers=jobs)`.
- Default behavior is sequential (`jobs=1`).

Cache-hit behavior:

- Cache is local and non-hermetic (`cache.py`); it is a performance optimization,
  not a proof that a task was unnecessary.
- A task is cache-eligible only when cache is enabled, task cache is enabled,
  inputs are declared (`inputs is not None`), outputs are declared, and every
  prerequisite task declares outputs.
- `ExecutionService.execute()` computes a cache ticket (path + fingerprint), then
  takes a per-task cross-process lock. Under lock it refreshes the fingerprint,
  checks for a hit unless `--fresh` was requested, invalidates stale/miss
  records, executes on miss, verifies declared outputs exist, and stores a record.
- `CacheService.hit()` requires the stored fingerprint to match and stored output
  hashes to match current declared outputs, with no missing outputs.
- `CacheService.store()` atomically replaces the record only if the fingerprint
  is unchanged before and after writing (inputs stayed stable during execution).
- `--fresh` bypasses cache hits but still updates eligible cache records after a
  successful execution. `--no-cache`/disabled cache skips cache reads and writes.

Failure/block propagation:

- A command non-zero exit or missing declared outputs marks the task failed.
- Failed tasks do not produce reusable cache entries; the execution path
  invalidates before running and only stores on success.
- Pending tasks whose prerequisites include a failed or blocked task become
  `blocked` and are not run.
- The run returns `False` unless every task state is `success`.

Continuation of unrelated tasks:

- Failure does not stop unrelated ready/pending tasks unless they depend on a
  failed/blocked prerequisite. Independent tasks continue to completion.

## AC #2 - Synthetic DAG fixtures

Representative fixtures were built as disposable temporary workspaces (Python
construction using `FakeWorkspace` + real `ExecutionService`/`CacheService`;
tasks wrote small declared output files and used declared input files so cache
eligibility was active). Each fixture was run in cold-cache, warm-cache, and
mixed-hit modes.

| Fixture | Shape | Tasks | Notes |
| --- | ---: | ---: | --- |
| `chain_6` | linear chain | 6 | `s0 -> s1 -> s2 -> s3 -> s4 -> s5` |
| `fan_out_1_to_8` | one root, many dependents | 9 | `root` prerequisite for 8 leaves |
| `fan_in_8_to_1` | many roots, one sink | 9 | 8 independent sources -> `sink` |
| `diamond` | fan-out then fan-in | 4 | `a -> b,c -> d` |
| `shared_prereqs` | shared prerequisite / mixed graph | 6 | shared `base` plus two branches joining |
| `mixed_duration` | independent mixed-duration tasks | 7 | two 100 ms tasks, fast tasks, dependents |

Modes:

- Cold cache: empty `.crossgrain/cache` and missing outputs.
- Warm cache: same workspace after a successful run; no inputs/outputs changed.
- Mixed hit: warm state, then one selected task output removed to force that task
  to miss while others remain cache-valid.

## AC #3 - Measurements

Environment (disposable sandbox run, 2026-12-14):

- Python: 3.11.2
- Platform: Linux (`sys.platform=linux`)
- Workspace: temporary directories under `/tmp` (one per case)
- Command workload: `python3 -c ...` writing a small text output file; optional
  `time.sleep(0.1)` for mixed-duration tasks
- Repeatability limits: local shared sandbox, no CPU isolation, small sample
  counts (5-20 repeats depending on case), warmup run discarded for component
  micro-benchmarks. Numbers are directional, not stable CI thresholds.

### Component measurements (fan-out, 9 tasks)

| Component | Median | Min | Max | Notes |
| --- | ---: | ---: | ---: | --- |
| `PlanningService.plan_selected` | 0.005 ms | 0.004 ms | 0.137 ms | 20 repeats |
| Fingerprint per task | 0.113 ms | 0.111 ms | 0.118 ms | 10 repeats/task; tiny files |
| Cache ticket per task (`ticket()`, includes fingerprint) | 0.117 ms | 0.109 ms | 0.132 ms | 10 repeats/task |
| Cache miss check (`hit()`, no record) | 0.003 ms | 0.003 ms | 0.003 ms | 20 repeats/task |
| Cache hit check (`hit()`, record+outputs present) | 0.036 ms | 0.023 ms | 0.050 ms | 20 repeats/task |
| Cache store (`store()`, atomic replace) | 1.297 ms | 1.147 ms | 1.491 ms | 10 repeats/task; includes 2 fingerprint checks |
| Process startup baseline (`python3 -c \"pass\"`) | 12.908 ms | 12.272 ms | 14.088 ms | 10 repeats |
| End-to-end cold (`jobs=1`) | 245.780 ms | 218.955 ms | 272.754 ms | 5 repeats |
| End-to-end warm all hits (`jobs=1`) | 5.837 ms | 5.204 ms | 7.723 ms | 10 repeats |

### Component measurements (chain, 6 tasks)

| Component | Median | Min | Max | Notes |
| --- | ---: | ---: | ---: | --- |
| `PlanningService.plan_selected` | 0.004 ms | 0.003 ms | 0.008 ms | 20 repeats |
| Fingerprint per task | 0.115 ms | 0.104 ms | 0.134 ms | 10 repeats/task |
| Cache ticket per task | 0.121 ms | 0.106 ms | 0.127 ms | 10 repeats/task |
| Cache miss check | 0.003 ms | 0.003 ms | 0.003 ms | 20 repeats/task |
| Cache hit check | 0.023 ms | 0.022 ms | 0.024 ms | 20 repeats/task |
| Cache store | 1.270 ms | 0.981 ms | 1.427 ms | 10 repeats/task |
| Process startup baseline (`python3 -c \"pass\"`) | 10.820 ms | 10.431 ms | 12.990 ms | 10 repeats |
| End-to-end cold (`jobs=1`) | 147.488 ms | 145.474 ms | 163.844 ms | 5 repeats |
| End-to-end warm all hits (`jobs=1`) | 3.307 ms | 3.114 ms | 3.660 ms | 10 repeats |

### End-to-end fixture runs (cold/warm/mixed)

Cold/warm values below use the measured cold first run and the dedicated warm
series median (the benchmark harness also recorded a mixed cold+warm series; see
repeatability note above).

| Fixture | Cold first run `jobs=1` | Cold first run `jobs=4` | Warm median `jobs=1` | Mixed hit (one missing output) |
| --- | ---: | ---: | ---: | --- |
| `chain_6` | 143.868 ms | 146.952 ms | 3.427 ms | 27.792 ms (run `s0`, cached 5) |
| `fan_out_1_to_8` | 221.966 ms | 136.931 ms | 5.067 ms | 40.543 ms (run `root`, cached 8) |
| `fan_in_8_to_1` | 245.241 ms | 142.512 ms | 5.139 ms | 36.382 ms (run `src0`, cached 8) |
| `diamond` | 117.875 ms | 76.964 ms | 2.362 ms | 31.366 ms (run `a`, cached 3) |
| `shared_prereqs` | 153.823 ms | 110.079 ms | 4.197 ms | 29.191 ms (run `base`, cached 5) |
| `mixed_duration` | 384.603 ms | 176.664 ms | 3.825 ms | 130.360 ms (run `slow1`, cached 6) |

Observations:

- Warm all-hit runs are dominated by per-task fingerprint/lock/hit checks and are
  much cheaper than cold runs in these fixtures.
- Parallelism helps when independent work exists (`fan_out`, `fan_in`,
  `mixed_duration`), but not for a pure chain (`chain_6` is limited by
  dependencies).
- Mixed-hit runs rerun only the invalidated task and keep other cache-valid tasks
  as hits; downstream tasks remained cache hits when the rerun produced identical
  declared output content (fingerprint includes dependency output digests).

## AC #4 - Correctness verification

Disposable fixture checks (same benchmark run) confirmed:

| Check | Result |
| --- | --- |
| Chain cold run succeeds and produces expected output (`AB`) | pass |
| Chain warm run succeeds and reports cache hits | pass |
| Missing declared output forces rerun (cache record not trusted) | pass |
| Failed task returns failure and blocks dependent task | pass |
| Failure creates no reusable cache record | pass |
| Failed/blocked dependent task produces no output | pass |
| Unrelated independent task continues after another task fails | pass |
| Sequential vs parallel (`jobs=1`/`jobs=4`) produce identical outputs | pass |
| Plan order is deterministic across repeated planning | pass |

Cache-hit validity contract (code-grounded): a hit requires the stored
fingerprint to match the refreshed fingerprint and every declared output hash to
match the current output content with no missing outputs. Prerequisite edges are
still enforced by the scheduler; a task is not submitted until prerequisite
states are `success`. Cache hits therefore satisfy prerequisite edges only by
representing a previously successful execution whose inputs/declared outputs (and
dependency output digests captured in the fingerprint) still match.

## AC #5 - Sequential vs parallel comparison

Mixed-duration fixture (`slow1`/`slow2` = 100 ms each, other independent tasks
fast, one dependent on `slow1`, one dependent on `fast1`+`fast2`):

| Jobs | Wall-clock | Result |
| ---: | ---: | --- |
| 1 | 371.175 ms | success |
| 4 | 180.673 ms | success |

The parallel run overlapped independent slow tasks as expected. Outputs were
identical between sequential and parallel runs in the diamond/shared-prereq
correctness fixture (`seq_vs_par_outputs_identical=true`). No unstable timing
threshold is proposed as a CI pass/fail gate.

## AC #6 - Bottlenecks and smallest safe optimizations

Measured bottlenecks (this environment/fixture scale):

1. **Process startup dominates small-task cold execution.** A no-op Python command
   is ~11-13 ms; 20 independent no-op no-output tasks cost ~466 ms at `jobs=1`
   and ~234 ms at `jobs=4` (scheduler overhead is small relative to process cost,
   and parallelism helps).
2. **Warm hits are cheap but still pay repeated fingerprint work.** On a warm
   all-hit path, `ExecutionService` computes a ticket fingerprint, then
   recomputes it under lock via `refresh()` before the hit decision. This is one
   redundant full fingerprint per cache-eligible task on hit/miss paths.
3. **`store()` fingerprints twice** (before write and after temp-file write) to
   ensure inputs stayed stable during execution/write. This is a correctness
   guard and should not be removed without strong justification.
4. **Scheduler rescans plan order** each scheduling pass (`O(n * passes)` in
   effect). This was negligible at measured sizes; optimize only if larger DAGs
   show it matters.

Smallest safe optimization proposal (no semantics change): compute the cache ticket
path without precomputing the fingerprint, then compute the fingerprint once
under the per-task lock (`refresh()`). This preserves the existing
lock-then-refresh correctness rule and keeps `store()` unchanged.

Not proposed: inferred dependency execution, weakening cache invalidation,
skipping output/dependency fingerprint checks, removing store() stability checks,
remote cache, retries, or resource-aware scheduling.

## AC #7 - Before/after prototype (disposable)

A disposable prototype compared the current path with the path-only-ticket +
refresh-under-lock optimization on a synthetic 21-task fan-out workspace (all
cache hits, warm run, 15 repeats, same environment).

| Case | Median | Min | Max |
| --- | ---: | ---: | ---: |
| Baseline warm all hits (`jobs=1`, 21 tasks) | 12.943 ms | 11.800 ms | 16.422 ms |
| Optimized warm all hits (`jobs=1`, 21 tasks) | 9.545 ms | 8.106 ms | 11.911 ms |

Observed delta: ~26.25% faster median on this synthetic warm-hit fixture
(~0.16 ms/task saved). Correctness parity checks in the same disposable prototype
passed: cold run success, warm cache hit, failed task returns false, dependent
blocked, no cache record created on failure.

Interpretation: the saving is small in absolute terms for tiny fixtures but
scales with fingerprint cost (larger source/input trees). It is a safe candidate
for a follow-up implementation task because it keeps lock/refresh/store guards
intact and does not change selection, ordering, failure propagation, or cache
validity rules.

## AC #8 - Out of scope

Kept out of scope (no implementation proposed here):

- Output restoration / remote caching / distributed cache coordination / signing.
- Retries and failure-recovery policy changes.
- Resource-aware scheduling.
- Task execution based on inferred dependencies.
- Replacing declared task edges with inferred dependencies.
- Weakening cache correctness for speed.
- Unstable timing thresholds as ordinary CI pass/fail gates.

## Recommendation

Record this benchmark as the TASK-25 baseline. If optimization work is scheduled,
implement only the path-only-ticket/refresh-under-lock fingerprint dedupe first,
with unit/integration tests proving identical cache-hit/miss/failure behavior and
retained `--fresh`/`--no-cache` controls. Re-measure on a representative
real-project workload before considering larger scheduler changes.
