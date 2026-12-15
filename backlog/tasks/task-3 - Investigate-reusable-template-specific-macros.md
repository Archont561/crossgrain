---
id: TASK-3
title: Investigate reusable template-specific macros
status: Done
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-14T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-5 - Documentation-and-template-generation-reference.md
  - backlog/docs/doc-21 - GitHub-contribution-template-generation-investigation.md
  - backlog/docs/doc-22 - Reusable-template-macros-investigation.md
type: spike
ordinal: 3000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate shared Jinja macros for README, agent guidance and GitHub forms. Templates currently support in-file macros but not imports or includes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Compare built-in libraries and workspace overrides without allowing unsafe template traversal.
- [x] #2 Specify context, YAML escaping, trusted-template limitations and backward compatibility.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-22 - Reusable-template-macros-investigation.md`
comparing in-file-only macros, built-in package macro libraries, workspace macro
overrides, and a combined namespace model. The recommended direction is a narrow
Option D: explicit `builtin/` and workspace macro namespaces resolved by logical
name (no arbitrary paths, no symlink escape, no reads outside allowlisted roots).
The doc specifies plain-data context rules, YAML escaping helper needs for GitHub
templates, trusted-template limitations (sandbox is not a security boundary), and
backward-compatible/additive rollout. Investigation only; no runtime implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
