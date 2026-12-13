---
id: TASK-20
title: Design typed Python task context API
status: To Do
assignee: []
created_date: '2026-12-10T13:10:00Z'
labels: []
dependencies: []
references:
  - >-
    backlog/docs/doc-8 -
    Incremental-tasks-conditions-and-placeholders-proposal.md
  - backlog/tasks/task-4 - Investigate-generated-script-utilities.md
type: spike
ordinal: 20000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Explore a public Python API for scripts to read Crossgrain task artifact metadata, using the existing structured environment contract rather than moving repository-specific scripts into the installed package.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Define typed Path, role, format and producer access for direct prerequisite inputs and task outputs; distinguish glob inputs from artifacts.
- [ ] #2 Specify JSON validation, missing or malformed values, name collisions, environment trust, behavior outside Crossgrain and unit-test injection.
- [ ] #3 Evaluate a context-manager interface only for useful resource lifetime semantics; ensure no implicit working directory change, output deletion or suppressed exceptions.
- [ ] #4 Specify compatibility and versioning of the environment contract while keeping shell and other language integrations supported.
<!-- AC:END -->
