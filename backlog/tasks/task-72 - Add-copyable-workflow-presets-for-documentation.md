---
id: TASK-72
title: Add copyable workflow presets for documentation
type: task
status: To Do
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-51
  - TASK-64
  - TASK-68
references:
  - backlog/milestones/milestone-6 - Workflow-adoption-and-approved-extensions.md
  - backlog/docs/doc-30 - Crossgrain-capability-packages-and-plugin-architecture-design.md
  - backlog/docs/doc-32 - Repository tools workflow and plugin feasibility review.md
  - backlog/docs/doc-33 - Lua workflow steps and tools replacement feasibility.md
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Provide documentation-generation behavior as copyable workflow presets rather than adding a `crossgrain-docs` plugin or another runtime extension mechanism. Crossgrain stays self-contained: presets use the existing workflow schema, task references, and local shell steps; users can copy/share workflow YAML and adapt it in their own workspace. Preserve the `tools/` application and its callers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Keep documentation generation available as an explicit local-dev task/capability; do not create a separate docs plugin or require a plugin activation to generate README/AGENTS/other supported files.
- [ ] #2 Bundle copyable workflow presets using only the existing closed workflow syntax and supported task/shell steps; keep dependencies and side effects visible in plans.
- [ ] #3 Provide a safe, explicit way to list/copy a preset into `.crossgrain/workflows/` (or document a simple copy path); copied workflow YAML can be version-controlled as ordinary user-owned files and has no implicit activation.
- [ ] #4 Include project and workspace documentation generation presets, preserve non-overwrite defaults, and document preview versus explicit replacement behavior.
- [ ] #5 Test preset discovery/copy, schema validation, plan/dry-run parity, output paths, and safe overwrite handling without altering `tools/`, hosted CI, or release workflows.
- [ ] #6 Preserve Crossgrain's single task DAG/executor and do not introduce plugin-provided docs templates, remote workflow imports, runtime graph mutation, or a second scheduler as part of this task.
<!-- AC:END -->

## Implementation Notes

- The first manual project/workspace documentation workflows and non-cacheable task wrappers are already present under `.crossgrain/workflows/` and `packages/crossgrain/crossgrain.toml`.
- This direction supersedes the earlier assistant-authored proposal to create a `crossgrain-docs` plugin. Under the revised MILESTONE-6 target, all existing plugin mechanisms/packages are transitional and are removed only after TASK-74 parity gates.
- This task does not migrate every `tools/` command into YAML/Lua and does not approve deleting `tools/`.

## Completion Evidence

_Not started._
