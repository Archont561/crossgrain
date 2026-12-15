---
id: TASK-34
title: Split workspace loading into builder and validators
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - crossgrain/src/crossgrain/services/workspace.py
type: task
ordinal: 34000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`Workspace.__init__` currently combines manifest loading, project discovery, task normalization/validation, output-overlap checks, dependency resolution, and graph validation. Split loading/build responsibilities from the runtime workspace data model so each step is focused and testable.

Pattern fit: Builder/Factory for workspace construction, Repository/adapter seam for manifest reads, small validator collaborators.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Extract workspace loading/build steps from `Workspace.__init__` into focused collaborators (discovery, task normalization/validation, overlap validation, dependency resolution) while keeping a stable `WorkspaceService.load()` entry point.
- [ ] #2 Keep `Workspace`/`WorkspaceView` behavior and manifest validation semantics compatible (same errors for invalid workspaces where practical).
- [ ] #3 Add/adjust focused tests for extracted validation/build units only where behavior surface changes; existing workspace tests remain green.
<!-- AC:END -->
