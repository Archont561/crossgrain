---
id: TASK-7
title: Explore real-time repository policy guarding
status: Done
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-14T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-6 - Crossgrain-roadmap-and-integration-boundaries.md
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/doc-25 - Real-time-repository-policy-guarding-investigation.md
type: spike
ordinal: 7000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Watch currently polls task inputs; it is not a real-time repository guard. Investigate a design without conflating orchestration with alint policy.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define the policy ownership, event model, failure behavior, portability and performance constraints.
- [x] #2 Compare a prototype with current polling and document limitations.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-25 - Real-time-repository-policy-guarding-investigation.md`
evaluating a real-time guard mode as an orchestration layer over existing
policy/check tasks. It defines policy ownership (alint/checkers own policy,
Crossgrain owns watch/orchestration), a normalized file-event model with
overflow-to-conservative-rerun semantics, failure/portability/performance
constraints, and a hybrid native+polling prototype recommendation compared
against the current polling `WatchService`. The doc keeps "fast feedback" distinct
from enforcement/correctness guarantees. Investigation only; no runtime
implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
