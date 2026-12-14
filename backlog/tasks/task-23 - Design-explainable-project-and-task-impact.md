---
id: TASK-23
title: Design explainable project and task impact selection
status: Done
assignee: []
created_date: '2026-12-08 00:00'
updated_date: '2026-12-14 20:20'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/tasks/task-18 - Design-incremental-file-scoped-task-execution.md
  - >-
    backlog/docs/doc-16 -
    Explainable-project-and-task-impact-design.md
documentation:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - >-
    backlog/docs/doc-16 -
    Explainable-project-and-task-impact-design.md
priority: medium
ordinal: 23000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design a conservative and explainable model for selecting policy and other tasks from workspace changes. Separate task fingerprint inputs from impact scope where their semantics differ, define explicit workspace-wide invalidation, and ensure a narrow affected run cannot silently omit required checks. This is a design and validation task, not approval to add an unrestricted policy DSL or enable aggressive skipping.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Specify project-level impact, task-level impact scope, task inputs used for cache correctness, project sources, workspace-level paths, and propagation through project and task dependency graphs.
- [x] #2 Define invalidation for workspace/project manifests, policy configuration, lockfiles, shared tooling, unclassified paths, added/deleted/renamed files, and unavailable or shallow Git comparisons.
- [x] #3 Specify conservative behavior for undeclared scopes, invalid configuration, unknown change kinds, and incomplete comparisons: broader selection or explicit error, never an unexplained empty success.
- [x] #4 Define stable human and JSON explanations for directly affected tasks, policy reasons, shared-input invalidation, prerequisite closure, and excluded work; expose enough information to diagnose unexpectedly broad or narrow plans.
- [x] #5 Build fixture-based parity tests comparing optimized selections with the full required-check set across representative workspace and project changes; document what equivalence can and cannot be proven.
- [x] #6 Evaluate current `inputs`, project `sources`, selectors, tags, `affected`, `impact`, and `plan` behavior before proposing new fields or commands; minimize syntax and preserve existing full-run semantics.
- [x] #7 Document the adoption and compatibility path, with task-level or file-level selection opt-in until parity tests establish safe defaults.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
- Ground the design in current behavior (`services/affected.py`, `services/impact.py`, `services/changes.py`, `services/graph.py`, `services/selectors.py`, `cli/tasks.py`, `cli/impact.py`, workspace/manifest models).
- Define the concept model: project ownership, project sources, cache-correctness task inputs, task impact scope, workspace-level/global invalidation, and propagation through project/task dependency graphs.
- Specify an invalidation matrix covering manifests/policy/lockfiles/shared tooling/unclassified paths, added/deleted/renamed/unknown changes, and unavailable/shallow Git comparisons.
- Specify conservative fail-closed rules (broad selection or explicit error; never unexplained empty success) and stable human/JSON explanation schema.
- Define fixture-based parity validation and document what equivalence can/cannot be proven.
- Propose additive, opt-in adoption path that preserves existing full-run semantics and current command behavior.
- Record the result as doc-16 and mark TASK-23 done.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Grounding (current behavior): `affected`/`impact` compare Git `merge-base(base, HEAD)` to HEAD plus staged/unstaged/untracked changes. Project impact is directory-containment based; unknown paths conservatively affect every project; project dependency edges propagate. Task impact includes project reasons, declared-input glob matches, and prerequisite propagation. `project.sources` exists in manifests but is not used by current affected selection. `inputs` are used for cache/watch and also as affected input-match signals. There is no stable JSON affected/impact explanation schema.

Design decisions (doc-16): separate project ownership, project sources, cache-correctness inputs, task impact scope, and selection/prerequisite closure. Default remains conservative (project ownership + declared task inputs + dependency propagation + global invalidation). Optional narrower `impact` scope is additive and opt-in; it must not replace cache-correctness inputs or suppress global invalidation.

Invalidation/fallback: explicit matrix covers workspace/project manifests, policy config, lockfiles/shared tooling, unclassified paths, add/delete/rename/unknown changes, and unavailable/shallow Git comparisons. Unknown/incomplete comparisons fail closed (broad selection or explicit error), never unexplained empty success.

Explainability/validation: versioned reason codes for human and JSON output (direct impact, shared/global invalidation, dependency/prerequisite inclusion, excluded reasons). Fixture parity tests compare optimized selection against conservative full required sets; extra selected work is acceptable, missed required work is not. Documented limits: undeclared side effects and external tool semantics cannot be universally proven.

Compatibility: keep `run` full-selection default; keep `affected`/`impact` conservative; additive JSON/schema/fields only after parity evidence.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Delivered TASK-23 as a design-only spec: `backlog/docs/doc-16 - Explainable-project-and-task-impact-design.md` (doc-16). The doc grounds current `affected`/`impact` behavior and defines a conservative model separating project ownership, project sources, cache-correctness inputs, task impact scope, workspace/global invalidation, and dependency propagation. It specifies an invalidation matrix (manifests/policy/lockfiles/shared tooling/unclassified paths, add/delete/rename/unknown changes, unavailable/shallow Git comparisons), fail-closed rules (broad selection or explicit error, never unexplained empty success), and stable human/JSON explanation contracts with reason codes. It defines fixture-based parity validation against full required-check sets and documents what equivalence can/cannot be proven. Adoption is opt-in/phased (global invalidation first, then task/file-level narrowing only with parity evidence) while preserving existing full-run semantics and command compatibility. No runtime behavior was implemented.
<!-- SECTION:FINAL_SUMMARY:END -->
