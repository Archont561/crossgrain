---
id: TASK-17
title: Design safe task argument vectors and placeholders
status: Done
assignee: []
created_date: '2026-12-10T13:10:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies: []
references:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - >-
    backlog/docs/doc-12 -
    Safe-task-argv-and-placeholders-design.md
type: spike
ordinal: 17000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design a structured argument-list form and a small typed placeholder vocabulary for task execution, without replacing ordinary commands or introducing a scripting language. See the linked proposal; all examples are tentative.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Specify argument vectors and existing command compatibility; expand list placeholders only as whole arguments without shell interpolation.
- [x] #2 Define workspace, project, task, matched-file and named input/output placeholders, including root tasks, collisions and validation errors.
- [x] #3 Specify empty lists, -- option termination, unusual names, Windows and POSIX behavior, safe path boundaries and command-line length handling.
- [x] #4 Design tests for adversarial filenames, prerequisite artifacts, dry-run and cross-platform execution without exposing environment secrets.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md` defining the `argv` command form (coexisting with `command`), whole-element placeholder rules, scalar/artifact/file-list placeholder vocabulary, root-task behavior, empty-list policies, `--` handling, path-boundary/command-length constraints, cross-platform execution rules, and a test plan covering adversarial filenames, artifacts, dry-run, and cross-platform cases. Design-only; no runtime implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
