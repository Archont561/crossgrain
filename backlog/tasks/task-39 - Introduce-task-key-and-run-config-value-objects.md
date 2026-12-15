---
id: TASK-39
title: Introduce task key and run config value objects
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/docs/doc-1 - Crossgrain-prototype-architecture.md
  - crossgrain/src/crossgrain/domain.py
  - crossgrain/src/crossgrain/services/selectors.py
  - crossgrain/src/crossgrain/cli/tasks.py
type: task
ordinal: 39000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Task identity and execution options are currently passed as raw strings/booleans across services and CLI (`project:name` / `:name` parsing, selector strings, jobs/cache/watch/fresh/backend flags). Introduce small value objects where they reduce duplication and parameter surface without changing external CLI contracts.

Pattern fit: Value Object (`TaskKey`/`RunConfig`), Factory/Parser for task key/selector normalization.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Add a focused task-key/value object (or equivalent parser/formatter) to centralize `project:name` / root-task resolution rules used across workspace/selector/graph paths.
- [ ] #2 Add a run/watch config value object for CLI-to-service execution options where it reduces long parameter lists and duplicated config plumbing.
- [ ] #3 Preserve existing selector syntax, CLI flags, and runtime behavior; add/adjust tests only for touched parsing/config surfaces.
<!-- AC:END -->
