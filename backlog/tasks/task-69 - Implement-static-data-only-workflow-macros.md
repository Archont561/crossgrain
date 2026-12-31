---
id: TASK-69
title: Implement static data-only workflow macros
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-59
  - TASK-64
  - TASK-68
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/tasks/task-59 - Design-data-only-workflow-macros.md
  - backlog/tasks/task-64 - Add-manual-workflow-CLI-and-docs-dogfood-pilot.md
  - backlog/tasks/task-68 - Implement-typed-workflow-plugin-actions.md
  - backlog/tasks/task-73 - Add-Lua-data-steps-and-unified-workflow-checks.md
type: task
ordinal: 69000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Record the revised disposition of static data-only workflow macros. The user wants flexible data manipulation inside Crossgrain workflows via Lua rather than a separate macro/template expansion layer. Do not implement macro expansion; TASK-73 owns static Lua step semantics and the related validation boundary.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Record that TASK-59's static macro design is superseded for implementation by typed, statically compiled Lua workflow steps.
- [x] #2 Preserve the invariant that workflow graph structure and step dependencies are declared before execution; Lua may transform declared data but may not create nodes or schedule tasks.
- [x] #3 Keep data-only macro expansion out of the runtime and avoid a second templating/expression language.
- [x] #4 Link the replacement implementation scope to TASK-73 and update the milestone acceptance criteria.
<!-- AC:END -->

## Implementation Notes

- This is a scope disposition, not a claim that a Lua runtime has already been implemented.
- Lua remains trusted in-process code unless a later sandbox design establishes a real OS boundary.

## Completion Evidence

Superseded by the user's revised MILESTONE-6 target. The implementation has not been replaced with macros; typed Lua workflow steps are scoped separately in TASK-73.
