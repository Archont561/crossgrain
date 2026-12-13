---
id: doc-10
title: Project-aware policy and efficient execution roadmap
type: guide
created_date: '2026-12-08T00:00:00Z'
---

## Product direction

Crossgrain should be a project-aware policy orchestrator for multi-project workspaces. It should resolve which declared checks need to run, explain why they were selected, and schedule them efficiently. Existing checkers own policy semantics and findings: Alint owns structural repository policy, while language linters, tests, schema validators, and other tools remain external.

The trust contract comes before speed: an incomplete change comparison, unclassified path, or changed shared policy input must not silently produce a green result by skipping required checks. When Crossgrain cannot prove a narrow selection is sufficient, it should select broader work or fail clearly.

## What to learn from Turborepo

Turborepo demonstrates useful patterns for task orchestration:

- Expose the planned task graph and selection reasons before execution.
- Make project-level selection and task-level file selection distinct choices.
- Model shared configuration and other workspace-wide dependencies as explicit invalidation inputs.
- Cache declared outputs as well as task logs, but only when task inputs and outputs are sufficiently described.
- Reuse common task configuration only when real workspace duplication justifies inheritance complexity.

Crossgrain is not limited to JavaScript package managers. Do not copy package-manager assumptions, replace native project metadata with a JavaScript package graph, or recreate a policy DSL. Project and task dependencies remain explicit workspace facts; package installation and policy checking stay with their owning tools.

References:

- [Turborepo task execution and filters](https://turborepo.dev/docs/crafting-your-repository/running-tasks)
- [Turborepo task configuration](https://turborepo.dev/docs/crafting-your-repository/configuring-tasks)
- [Turborepo caching](https://turborepo.dev/docs/crafting-your-repository/caching)
- [Turborepo configuration reference](https://turborepo.dev/docs/reference/configuration)

## Keep three baselines distinct

The word “baseline” can mean different things. Keep these concepts and their state separate:

1. **Policy-finding baseline:** existing violations are tolerated while new violations fail. Prefer each checker’s native baseline format and lifecycle. Alint already supports a full-tree snapshot, comparison against recorded findings, explicit acceptance of new debt when regenerating, and optional stale-entry failure.
2. **Task incremental baseline:** records a task’s last successful file/change context to select files for an explicitly incremental task. It must not advance after failure and is separate from a Git base revision. See the [incremental task proposal](../docs/doc-8 - Incremental-tasks-conditions-and-placeholders-proposal.md) and TASK-18.
3. **Task cache record:** records the fingerprint and outputs of a successful execution. It is a performance optimization, not a policy finding baseline or proof that a policy check was unnecessary.

Crossgrain should first orchestrate checker-owned policy baselines. A generic cross-checker finding format and baseline are a separate future option, justified only by concrete interoperability needs.

## Separate selection from fingerprinting

Task inputs describe state that can affect a task result and must be fingerprinted for cache correctness. Impact scope describes which changes should select a task. These may overlap but are not identical: a task may depend on a lockfile for correctness even when a source-only incremental invocation receives only changed source files.

A future design should make the relationship explicit without weakening current behavior. Shared policy configuration, workspace manifests, lockfiles, and other global inputs need well-defined invalidation rules. Unclassified paths, missing Git history, unsupported change types, and invalid incremental state should lead to a conservative full check or a clear error, never an empty success.

Plans should explain initial selection, impact reasons, prerequisite closure, global invalidation, and cache disposition. A useful explanation distinguishes “selected because this task's scope matched” from “included as a prerequisite” and “selected because a shared input changed.” JSON output should be stable enough for tests and tooling.

## Local output caching before remote caching

The current documented Crossgrain cache validates declared outputs but does not restore them from a cache record. Investigate whether reliable local output restoration would meaningfully improve task time before proposing remote cache support.

Any design must define output path boundaries, symlink handling, archive integrity, atomic restoration, collisions between concurrent tasks, partial/interrupted writes, cache invalidation, and platform behavior. It must never restore outside the workspace or imply that an undeclared side effect is reproducible. Keep remote storage, distributed cache coordination, and cache signing out of scope until local correctness and demand are demonstrated.

## Suggested order

1. Design and test explainable, conservative project/task impact selection and explicit shared-input invalidation (TASK-23).
2. Benchmark cache-aware DAG scheduling across cold, warm, and mixed-cache runs; optimize only measured bottlenecks while preserving dependency and failure semantics (TASK-25).
3. Document and dogfood checker-native policy finding baselines; do not duplicate Alint's baseline engine (TASK-22).
4. Continue the safe-argv and incremental-execution design in TASK-17 and TASK-18 only for tools whose semantics support it.
5. Evaluate local output restoration and its correctness contract before remote cache work (TASK-24).
6. Revisit configuration inheritance or real-time policy watching only when user workflows demonstrate a need. TASK-7 remains a separate investigation; a watcher is not a substitute for a reliable CI gate.

## Success criteria

- Optimized selection is tested against full policy runs on representative workspace, project, configuration, and file changes, with no missed required checks.
- Users can inspect why every selected check runs and why relevant alternatives were omitted.
- Existing policy findings can be grandfathered using the owning checker's baseline with explicit, reviewable updates.
- Narrow execution remains opt-in where partial runs are not known to be equivalent to full runs.
- Performance gains are measured against a correctness baseline before enabling more caching or more aggressive skipping.
