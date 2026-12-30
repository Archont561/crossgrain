---
id: TASK-54
title: Add task event timing and basic output attribution
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/decisions/decision-12 - Stage-workflow-proposal-and-preserve-existing-design-boundaries.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: task
ordinal: 54000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Improve task-run explainability with event timestamps/durations and stable task-key attribution while preserving the current serial execution/output path. This is the first, narrow observability slice from the workflow proposal; it does not include parallel subprocess capture, log replay, grouping, or an NDJSON public format.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Extend task events with optional start timestamp and measured duration in a documented unit, including consistent behavior for success, failure, and cache-hit outcomes.
- [ ] #2 Attribute Crossgrain-emitted task status/event lines to a stable full task key without changing task selection, execution order, exit codes, or child stdio behavior for the default single-job path; child-process output capture is explicitly out of scope.
- [ ] #3 Keep event ordering deterministic and update unit/integration assertions for timestamps, duration, failures, and cached tasks without relying on wall-clock exact values.
- [ ] #4 Add or update a concise run summary only if it can be derived from existing execution events without changing the CLI compatibility contract.
- [ ] #5 Run execution, CLI, and dogfood tests; verify cache fingerprints and task results are unchanged.
<!-- AC:END -->

## Implementation Notes

- Parallel output capture/grouping, stored-log replay, configurable log policies, and NDJSON are deferred and require a separate measured design slice.
- Do not add timeout or skipped-task semantics in this task.
