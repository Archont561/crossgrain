---
id: TASK-42
title: Implement script task identity context
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-41
references:
  - backlog/docs/doc-20 - Typed-Python-task-context-API-design.md
  - backlog/docs/doc-28 - Crossgrain-script-context-API-evolution-design.md
  - backlog/tasks/task-26 - Implement-typed-Python-task-context-API.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
type: task
ordinal: 42000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement the task-identity context contract selected in doc-28 so task scripts can discover their stable task identity and relevant workspace/project roots without inferring them from the current directory. Keep the existing artifact contract unchanged and preserve first-class shell access.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Add the documented identity fields to Crossgrain task execution using the additive, versioned contract selected in doc-28; retain existing artifact environment variables and JSON shapes.
- [ ] #2 Expose typed, read-only Python access and practical POSIX shell access through the generated utilities; define clear behavior when scripts run outside Crossgrain or context is malformed.
- [ ] #3 Cover workspace-root and project-scoped tasks, spaces in paths, compatibility with prior helper files, and task invocation integration in tests.
- [ ] #4 Treat context as untrusted input, avoid leaking environment values, and do not imply path provenance or security guarantees.
- [ ] #5 Update script-helper and artifact reference documentation; advance generated helper version if required by the design and retain dry-run/overwrite protections.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-41's contract decision. Do not add subprocess execution or in-memory task outputs.
