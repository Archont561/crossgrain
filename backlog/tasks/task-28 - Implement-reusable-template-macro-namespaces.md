---
id: TASK-28
title: Implement reusable template macro namespaces
status: To Do
assignee: []
created_date: '2026-12-15T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-5 - Documentation-and-template-generation-reference.md
  - backlog/docs/doc-21 - GitHub-contribution-template-generation-investigation.md
  - backlog/docs/doc-22 - Reusable-template-macros-investigation.md
  - backlog/tasks/task-3 - Investigate-reusable-template-specific-macros.md
type: task
ordinal: 28000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement reusable Jinja template macros as investigated in doc-22. Provide explicit macro namespaces for built-in and workspace-owned macros without allowing arbitrary template traversal or unsafe filesystem access.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Add a constrained Jinja loader/namespace model for built-in macros and optional workspace macro roots; resolve only allowlisted logical names.
- [ ] #2 Reject absolute paths, `..` traversal, symlink escapes, and reads outside allowlisted macro roots with clear errors.
- [ ] #3 Expose documented template context/helpers for Markdown and YAML-safe escaping needed by docs and GitHub templates.
- [ ] #4 Keep existing in-file macros and existing template rendering behavior backward compatible.
- [ ] #5 Add tests for built-in/workspace imports, containment failures, YAML escaping, and regression rendering of existing templates.
<!-- AC:END -->
