---
id: TASK-27
title: Implement GitHub contribution template generation
status: To Do
assignee: []
created_date: '2026-12-15T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-5 - Documentation-and-template-generation-reference.md
  - backlog/docs/doc-21 - GitHub-contribution-template-generation-investigation.md
  - backlog/tasks/task-2 - Investigate-generation-of-GitHub-contribution-templates.md
  - backlog/tasks/task-3 - Investigate-reusable-template-specific-macros.md
type: task
ordinal: 27000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement explicit generation of GitHub contribution templates under `.github/` as investigated in doc-21. The feature must be opt-in (plan/apply or dry-run), use allowlisted destinations, and follow the existing safe documentation-generation model.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Add an explicit CLI command/flow to plan and apply selected GitHub templates (issue forms, chooser config, PR templates) with dry-run output and no implicit generation during run/check/config load.
- [ ] #2 Enforce allowlisted workspace-contained destinations under `.github/`; reject absolute/escaping/symlink-unsafe paths and non-allowlisted targets.
- [ ] #3 Render templates from trusted workspace context (no env/command output/network) and validate YAML issue forms/config structure before apply; fail dry-run on invalid rendered output.
- [ ] #4 Preserve non-destructive behavior: existing files require `--force`, unchanged files are not rewritten, multi-file writes use atomic replacement with best-effort rollback.
- [ ] #5 Add tests for path safety, rendering/validation, overwrite/dry-run behavior, and unchanged-output handling; document usage and alint boundary.
<!-- AC:END -->
