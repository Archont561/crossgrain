---
id: doc-6
title: Crossgrain roadmap and integration boundaries
type: guide
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-09T19:10:00Z'
---

## Current boundaries

Crossgrain owns workspace metadata, task selection, prerequisite planning, orchestration, cache and impact mechanisms. Alint owns structural repository policy; tests, linters and Gherkin tools remain external. Pixi provides development environments. Backlog.md owns its filesystem task records and is not a runtime dependency of Crossgrain.

## Proposed investigations, not commitments

The backlog includes exploratory work for shared template macros, GitHub issue and pull request templates, generated script helpers, optional backlog integration, static cross-language boundaries, and real-time policy guarding. These items record questions for design; creating a task does not approve implementation or select a final API.

The project-aware policy and execution direction is recorded in [doc-10](doc-10 - Project-aware-policy-and-execution-roadmap.md). TASK-22 investigates checker-native finding baselines; TASK-23 designs explainable, conservative project/task impact selection; TASK-24 evaluates local task-output restoration; TASK-25 benchmarks cache-aware DAG scheduling. They are design and evaluation tasks, not implementation commitments. Keep policy-finding baselines distinct from task cache records and incremental execution state. See doc-8 and TASK-17 through TASK-20 for safe arguments, incremental execution, conditions, and task context proposals.

Cache correctness, cross-platform validation, deletion-induced broken links, a usable private reporting channel and distribution license metadata need follow-up. Generic release lifecycle design is a separate design-only task; it must not be confused with the existing repository release workflow.

## Limitations

The local cache is not hermetic; task inputs may omit toolchain and ambient state. Watch uses polling. Artifact reports summarize existing artifacts rather than establishing freshness. Mutations have best-effort rollback and no cross-process transaction. Linux x86-64 has been exercised; other platforms and hosted publishing are not verified here.
