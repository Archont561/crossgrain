---
id: TASK-58
title: Design the workflow plugin-action contract
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-49
  - TASK-51
  - TASK-56
references:
  - backlog/milestones/milestone-3 - Workflow-extensions-and-local-dispatch.md
  - backlog/tasks/task-55 - Reconcile-native-workflow-trigger-and-context-designs.md
  - backlog/tasks/task-51 - Implement-plugin-context-and-github-capability-pilot.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
type: spike
ordinal: 58000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design, but do not implement, how explicitly enabled Crossgrain capability plugins could contribute typed workflow actions while reusing the TASK-51 plugin lifecycle and the existing workflow DAG. This is a proposed extension beyond the GitHub-template pilot and must not silently expand TASK-51 or imply that plugins are sandboxed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Reconcile workflow action registration with TASK-49/doc-30 and the completed TASK-51 plugin contract: stable plugin/action identity, API-major compatibility, deterministic loading, collisions, missing/broken plugins, immutable context/settings, and enabled-only imports.
- [x] #2 Define action descriptors with typed inputs/outputs, compatibility/platform requirements, declared effects, and cache/fingerprint policy; distinguish a workflow action from a CLI command, task declaration, GitHub `uses` action, and local script.
- [x] #3 Define how only workflow-declared action invocations become static DAG nodes with validated edges and provenance; prohibit runtime graph mutation, arbitrary scheduling, hidden dependencies, or a second executor.
- [x] #4 Record local trust and capability boundaries, diagnostics, disabled-plugin behavior, and test scenarios for schemas, collisions, compatibility, cache opt-out, and graph validation.
- [x] #5 Update doc-30/doc-31 with unresolved design choices. Keep this proposed extension unapproved until explicit maintainer review; create no implementation ticket from this task alone.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-51 because workflow actions must build on the base plugin activation, immutable context, and compatibility/lifecycle contract; do not fork a second plugin loader.
- Depends on TASK-56 for the workflow schema and DAG integration seam.
- Plugin code runs with the caller's OS permissions. The plugin API is not a security sandbox and does not imply network, secrets, GitHub API, or hosted-runner access.

## Completion Evidence

- Added the proposed typed action descriptor, registration/activation, API compatibility, deterministic identity and collision rules, platform/effect/cache policy, static DAG/provenance integration, diagnostics, and trusted-local-code boundary to doc-30 and reconciled composition with workflow v1 in doc-31.
- Recorded validation and adversarial cases for disabled/missing/broken providers, schema/type/compatibility/platform failures, collisions, cache opt-out, hidden graph edges, and plan provenance.
- Design-only: no action runtime or implementation ticket was created; TASK-55 maintainer disposition remains outstanding.
