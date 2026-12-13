---
id: TASK-3
title: Investigate reusable template-specific macros
status: To Do
assignee: []
created_date: '2026-12-09T19:10:00Z'
labels: []
dependencies: []
type: spike
ordinal: 3000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate shared Jinja macros for README, agent guidance and GitHub forms. Templates currently support in-file macros but not imports or includes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Compare built-in libraries and workspace overrides without allowing unsafe template traversal.
- [ ] #2 Specify context, YAML escaping, trusted-template limitations and backward compatibility.
<!-- AC:END -->
