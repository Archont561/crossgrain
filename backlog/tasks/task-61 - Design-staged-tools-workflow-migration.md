---
id: TASK-61
title: Design staged migration from root tools to workflows and capabilities
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-56
  - TASK-58
  - TASK-60
references:
  - backlog/milestones/milestone-4 - Staged-adoption-and-maintainer-review.md
  - backlog/tasks/task-55 - Reconcile-native-workflow-trigger-and-context-designs.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/tasks/task-46 - Build-Narthex-repository-tools-app.md
  - backlog/tasks/task-47 - Migrate-Python-repository-scripts-to-Narthex.md
type: spike
ordinal: 61000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Create a staged, parity-gated design for dogfooding native workflows and eventually replacing selected root `tools/` orchestration. Classify commands by ownership rather than copying implementations into YAML. This design does not migrate or delete the tools app and does not replace hosted CI/release workflows.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Inventory current root `tools/` commands and classify each as an existing Crossgrain task, delegated external tool, reusable approved capability, or narrow one-off shell operation.
- [ ] #2 Define a low-risk local dogfood pilot and later release boundary using only the workflow, action, and trigger capabilities approved by the prerequisite design tasks.
- [ ] #3 Specify parity gates for callers, tests, changed/staged-file selection, exact index content, outputs/artifacts, failure behavior, CI, Lefthook, and release paths before replacing any command or deleting `tools/`.
- [ ] #4 Keep `.github/workflows/*`, hosted matrices, artifact transfer, and publishing on their current owners unless separately approved; no local-runner translation is implied.
- [ ] #5 Update doc-31 with phases, ownership, rollback/deletion gates, and measurable evidence; do not implement a migration or create implementation tickets before maintainer approval.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-56 for workflow orchestration, TASK-58 for any reusable plugin action boundary, and TASK-60 for local dispatch callers. It does not depend on macro adoption; macros are optional until separately approved.
- Preserve the root Narthex app and all existing callers until replacements pass explicit parity review.
