---
id: TASK-28
title: Implement reusable template macro namespaces
status: Done
assignee: []
created_date: '2026-12-15T00:00:00Z'
updated_date: '2026-12-15T00:00:00Z'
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
- [x] #1 Add a constrained Jinja loader/namespace model for built-in macros and optional workspace macro roots; resolve only allowlisted logical names.
- [x] #2 Reject absolute paths, `..` traversal, symlink escapes, and reads outside allowlisted macro roots with clear errors.
- [x] #3 Expose documented template context/helpers for Markdown and YAML-safe escaping needed by docs and GitHub templates.
- [x] #4 Keep existing in-file macros and existing template rendering behavior backward compatible.
- [x] #5 Add tests for built-in/workspace imports, containment failures, YAML escaping, and regression rendering of existing templates.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added a shared template engine (`crossgrain.services.template_engine`) with a
constrained Jinja namespace loader and standard sandboxed environment builder.
Templates can import macros by logical name from `builtin/<name>.j2` (packaged
under `crossgrain/templates/macros/`) or `workspace/<name>.j2` (resolved only
inside configured workspace `documentation.macro_dirs`). The loader rejects
absolute paths, `..` traversal, unknown namespaces, non-`.j2` names, symlinks,
and reads outside allowlisted macro roots with clear errors.

Both documentation and GitHub template rendering now use the shared environment,
so existing `code`/`markdown` filters remain available and `yaml_quote` is
available to docs/GitHub templates. Existing in-file macros and existing template
rendering behavior remain backward compatible.

Added `crossgrain/src/crossgrain/templates/macros/markdown.j2` as a small
built-in macro library (`task_list`, `name_list`). Added tests for built-in and
workspace imports, containment/symlink/escape failures, YAML escaping, and
service-level rendering regressions. Updated manifest reference docs and doc-5.
<!-- SECTION:FINAL_SUMMARY:END -->
