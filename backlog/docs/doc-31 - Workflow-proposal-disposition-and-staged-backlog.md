---
id: doc-31
title: Workflow proposal disposition and staged backlog
type: specification
created_date: '2026-12-13T00:00:00Z'
---

## Status and source

This document records the repository backlog assessment of the consolidated
proposal *Crossgrain workflows, triggers, macros, plugins — and the repo changes
they imply*. It is a disposition, not a specification that authorizes the whole
proposal. Decision-12 accepts a few bounded slices and keeps the rest behind
explicit design and migration gates.

The attachment labels itself proposal-only and states a 2026-12-30 evidence
snapshot / source HEAD `6137b93`; both are later than the repository assessment
date 2026-12-13. Its fleet measurements and current-state claims are not treated
as independently verified facts or used alone to set priorities. Reproduce
those measurements from the named fleet inputs before using them to prioritize
fleet-wide work.

## Disposition by proposal area

| Proposal area | Backlog disposition | Existing or new record |
|---|---|---|
| Dependency honesty: direct PyYAML, optional watchdog, dependency checking | **Actionable implementation.** Fix the real YAML dependency boundary, retain a lean default install for watchdog, and make dependency drift detectable. Validate supported constraints against repository policy and current lock inputs rather than copying unverified pins. | TASK-52 |
| Cache file locking and duplicated atomic writes | **Actionable implementation, separately gated by parity tests.** Replace the in-house lock adapter only if cross-platform contention/timeout behavior is preserved; consolidate atomic-write code without broadening mutation semantics. | TASK-53; task-8 |
| Task event timing and basic output attribution | **Actionable first observability slice.** Add timestamps/duration and stable per-task attribution without requiring parallel capture, log replay, or an NDJSON compatibility promise. | TASK-54 |
| Native YAML workflows in `.crossgrain/workflows/` | **Design-only.** The “never run `.github/workflows`” boundary is accepted. Typed job inputs/outputs, `needs`, local action resolution, hosted stubs, and execution semantics still need a contract that composes the existing task DAG. | TASK-55; decision-12 |
| Triggers, macros, staged files, and hook integration | **Design-only beyond existing records.** Keep TASK-21/doc-15's hook safety and migration gates. Clarify trigger ownership, change contexts, stage-fixed behavior, cache identity, and how proposed macros build on doc-12/doc-13 before implementation. No Lefthook removal is authorized. | TASK-55; doc-8/doc-9/doc-12–doc-15 |
| Conditions / expression evaluation | **Defer the proposal's `simpleeval` direction.** It conflicts with doc-14's structured predicates and “no expression language” scope. Reconcile semantics, type checking, evaluation timing, and hostile-expression behavior before choosing any evaluator. | TASK-55; doc-14 |
| Plugin macros, actions, and trigger sources | **Keep within existing plugin pilot scope.** No new independent plugin roadmap or graph mutation. Finish the immutable context, compatibility, lifecycle, disabled-plugin no-import, and GitHub pilot requirements in TASK-51/doc-30 first. | TASK-51; doc-30 |
| Parallel capture, grouped logs, cache-log replay, NDJSON | **Later stages, not included in TASK-54.** They add process-management and output compatibility surface; require measured need and a separate design/acceptance slice after basic attribution. | Deferred |
| Reusable fleet utilities, workflow importer/add/check, templates-first migration | **Deferred.** Candidate utility forms and pinning strategy need reproducible evidence and a working native workflow/action contract. Keep repository policy and product-specific release logic in leaf tools. | Revisit after TASK-55 and a pilot |
| Cron scheduling, remote cache, inference, tool provisioning, workflow secrets, TUI | **Not accepted.** Retain the proposal's stated non-goals; no tasks created. | Not planned |

## Reconciliation with existing designs

- **TASK-17/doc-12** specifies safe whole-argument argv placeholders. Proposal macros must not smuggle list values into shell strings, and change-context placeholders remain unavailable until their contracts are settled.
- **TASK-18/doc-13** distinguishes Git base, index, and working-tree state and protects incremental correctness. A generic `{changed_files}` or `{staged_files}` name must identify its exact source/context; index-context runs cannot silently reuse worktree cache results.
- **TASK-19/doc-14** specifies structured, constrained conditions and explicitly rejects arbitrary evaluators. The proposal's `simpleeval` expression syntax is a conflict, not an accepted refinement.
- **TASK-21/doc-15** is design-only and recommends opt-in native hook prototyping while retaining Lefthook until parity is explicitly approved. The proposal's later removal plan does not supersede that gate.
- **TASK-49/doc-30 and TASK-51** own plugin architecture and pilot boundaries. Plugin APIs must remain explicit, immutable, optional, and separate from Narthex and root `tools/`.

## Implementation sequence and gates

1. TASK-52: dependency declarations, strict YAML loading, optional watch extra, and dependency audit task.
2. TASK-53: cache locking / atomic-write consolidation with cross-platform regression evidence.
3. TASK-54: task timestamps/duration and basic attributed output, retaining current serial output behavior and postponing capture.
4. TASK-55: produce an integrated, reviewed native workflow/trigger design; update existing docs instead of duplicating their settled safety contracts. Resolve expression-language conflict and define an MVP, acceptance tests, and migration/non-migration boundary.
5. Only after TASK-55: create implementation tickets for a narrow native workflow pilot. Plugin integration remains sequenced by TASK-51; hooks retain doc-15's separate parity gate; fleet utility migrations are opportunistic and evidence-backed.

No Lefthook configuration, current GitHub workflow, task selector, cache key, or public CLI behavior is to be removed as part of steps 1–4.
