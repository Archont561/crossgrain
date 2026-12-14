---
id: TASK-22
title: Design checker-native policy finding baselines
status: Done
assignee: []
created_date: '2026-12-08 00:00'
updated_date: '2026-12-14 20:35'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/decisions/decision-2 - Delegate-structural-policy-and-checks-to-external-tools.md
  - >-
    backlog/docs/doc-17 -
    Checker-native-policy-finding-baselines-design.md
documentation:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - >-
    backlog/docs/doc-17 -
    Checker-native-policy-finding-baselines-design.md
priority: medium
ordinal: 22000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Specify how Crossgrain workspaces can adopt policy checks incrementally by orchestrating checker-owned finding baselines. Start with Alint's native whole-tree baseline workflow. Do not conflate finding baselines with task cache records, Git comparison bases, or last-success incremental task state, and do not implement a second policy engine as part of this investigation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Document the distinction between a policy-finding baseline, task cache record, Git base revision, and local incremental-task baseline, including where each state is stored and updated.
- [x] #2 Verify and document a complete Alint workflow for initial full-tree baseline creation, normal CI checks, explicit acceptance of new debt, cleanup of fixed findings, missing/unreadable baseline behavior, and optional stale-entry enforcement.
- [x] #3 Define how Crossgrain manifests and tasks should invoke baseline creation and enforcement without silently creating or expanding a baseline during ordinary checks.
- [x] #4 Decide how baseline files are owned and scoped for multiple projects, shared policy, and workspace-root checks; specify review, version-control, and migration expectations.
- [x] #5 Compare checker-native baselines with a generic Crossgrain baseline; recommend native delegation unless concrete cross-checker use cases justify a stable finding interchange format.
- [x] #6 Add a disposable-repository dogfood scenario demonstrating that a pre-existing finding is tolerated, a newly introduced finding fails, and a fixed finding can be removed without accepting new debt.
- [x] #7 Document limitations for findings whose identity changes with line movement, checker version, rule configuration, or unstable output; require conservative behavior when a baseline cannot be read or interpreted.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
- Ground the design in current repo policy setup (`.alint.yml`, `crossgrain.toml` `repo-check`, Decision-2, doc-10) and Alint 0.22.1 CLI behavior.
- Verify the Alint baseline workflow hands-on in a disposable repo (create baseline, check with baseline, new finding fails, stale/fixed cleanup, missing/unreadable baseline, `--accept-new`, `--strict-baseline`).
- Define Crossgrain task/manifest conventions for explicit baseline enforcement vs explicit baseline maintenance (no silent create/expand during normal checks).
- Define baseline ownership/scope/review/migration rules for workspace and per-project policy surfaces.
- Compare checker-native vs generic Crossgrain baseline and document limitations/fail-closed rules.
- Record the result as doc-17 and mark TASK-22 done.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Grounding: repo uses Alint `0.22.1` and runs `alint check` via `crossgrain run repo-check` (no baseline configured). Decision-2 keeps policy semantics in external checkers.

Verified Alint 0.22.1 workflow in a disposable Git repo (`/tmp`): `alint baseline` writes a whole-tree baseline (`.alint-baseline.json`, header + per-entry JSON records). `alint check --baseline ...` suppresses recorded findings and still fails on new findings. Missing/unreadable baseline is an error (exit 2). Regenerating without `--accept-new` refuses to add new debt (`+N / -M`, exit 2) but prunes stale fixed entries. Default stale entries are reported but do not fail; `--strict-baseline` makes stale entries fail. `--changed` is not accepted for baseline creation.

Design decisions (doc-17): keep policy-finding baselines distinct from task cache records, Git base revisions, and TASK-18 incremental-task baselines. Crossgrain should orchestrate checker-native baseline commands explicitly (`repo-check` enforcement vs separate maintenance tasks); ordinary checks must never create/expand baselines. Baseline files are checker-owned, version-controlled, scope-matched artifacts reviewed as debt decisions. Recommend checker-native baselines over a generic Crossgrain baseline unless a concrete cross-checker identity contract is proven.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Delivered TASK-22 as a design-only spec: `backlog/docs/doc-17 - Checker-native-policy-finding-baselines-design.md` (doc-17). The doc distinguishes policy-finding baselines, task cache records, Git base revisions, and local incremental-task baselines (storage/update/meaning). It verifies the Alint 0.22.1 native workflow (whole-tree baseline creation, normal baseline check, new-debt failure, `--accept-new` gating, stale-entry pruning, missing/unreadable baseline errors, `--strict-baseline`) with a disposable-repo dogfood scenario. It defines explicit Crossgrain task conventions for baseline enforcement vs maintenance (no silent creation/expansion), baseline ownership/scope/review/migration rules, and a checker-native-vs-generic comparison recommending native delegation. Limitations require conservative handling when baseline identity/context cannot be trusted or read. No runtime behavior was implemented.
<!-- SECTION:FINAL_SUMMARY:END -->
