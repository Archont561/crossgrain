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
Implement task identity and workspace/project root context only if TASK-41 documents a concrete need that the current `TaskContext` plus Narthex `Depends` cannot meet. If the design recommends no new identity contract, close this follow-up as not needed rather than expanding the Crossgrain environment API speculatively.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 If TASK-41 recommends a new identity contract, add only the justified fields using an additive/versioned transport; retain existing artifact variables and JSON shapes.
- [ ] #2 Expose typed, read-only Python and practical POSIX shell access only for the approved fields; define standalone and malformed-context behavior.
- [ ] #3 If implemented, cover workspace-root/project tasks, spaces in paths, helper compatibility, and task invocation integration in tests.
- [ ] #4 Treat context as untrusted input, avoid leaking environment values, and do not imply path provenance or security guarantees.
- [ ] #5 Update script-helper and artifact reference documentation; advance generated helper version if required by the design and retain dry-run/overwrite protections.
<!-- AC:END -->

## Implementation Notes

- Depends on TASK-41's contract decision. Do not add subprocess execution or in-memory task outputs.
