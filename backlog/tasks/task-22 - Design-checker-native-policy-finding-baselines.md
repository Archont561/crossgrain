---
id: TASK-22
title: Design checker-native policy finding baselines
status: To Do
assignee: []
created_date: '2026-12-08T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/decisions/decision-2 - Delegate-structural-policy-and-checks-to-external-tools.md
type: spike
ordinal: 22000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Specify how Crossgrain workspaces can adopt policy checks incrementally by orchestrating checker-owned finding baselines. Start with Alint's native whole-tree baseline workflow. Do not conflate finding baselines with task cache records, Git comparison bases, or last-success incremental task state, and do not implement a second policy engine as part of this investigation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Document the distinction between a policy-finding baseline, task cache record, Git base revision, and local incremental-task baseline, including where each state is stored and updated.
- [ ] #2 Verify and document a complete Alint workflow for initial full-tree baseline creation, normal CI checks, explicit acceptance of new debt, cleanup of fixed findings, missing/unreadable baseline behavior, and optional stale-entry enforcement.
- [ ] #3 Define how Crossgrain manifests and tasks should invoke baseline creation and enforcement without silently creating or expanding a baseline during ordinary checks.
- [ ] #4 Decide how baseline files are owned and scoped for multiple projects, shared policy, and workspace-root checks; specify review, version-control, and migration expectations.
- [ ] #5 Compare checker-native baselines with a generic Crossgrain baseline; recommend native delegation unless concrete cross-checker use cases justify a stable finding interchange format.
- [ ] #6 Add a disposable-repository dogfood scenario demonstrating that a pre-existing finding is tolerated, a newly introduced finding fails, and a fixed finding can be removed without accepting new debt.
- [ ] #7 Document limitations for findings whose identity changes with line movement, checker version, rule configuration, or unstable output; require conservative behavior when a baseline cannot be read or interpreted.
<!-- AC:END -->
