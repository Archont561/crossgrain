---
id: TASK-44
title: Evaluate cross-language script logging
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies:
  - TASK-41
references:
  - backlog/docs/doc-28 - Crossgrain-script-context-API-evolution-design.md
  - backlog/docs/doc-29 - Narthex-integration-for-CLI-and-repository-tools.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
type: spike
ordinal: 44000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evaluate whether Crossgrain needs a script logging convention after considering Narthex's context-aware stderr output for the repository-tools app. The goal is useful task-prefixed diagnostics without compromising stdout, parallel-run readability, or secret handling—not a general logging framework.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Document candidate Python and shell interfaces that write diagnostics only to stderr and can include task identity when available.
- [ ] #2 Assess behavior under parallel execution and existing quiet/verbose options without changing task exit status or stdout semantics.
- [ ] #3 Define rules preventing automatic environment-value logging and describe limitations for directly invoked scripts.
- [ ] #4 Record a go/no-go recommendation and, if warranted, concrete follow-up implementation scope in doc-28; otherwise document why scripts should keep using their native logging.
<!-- AC:END -->

## Implementation Notes

- This is an investigation, not a commitment to add a logger.
- Keep subprocess wrappers and logging configuration frameworks out of scope.
