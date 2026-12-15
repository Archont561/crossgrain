---
id: TASK-27
title: Implement GitHub contribution template generation
status: Done
assignee: []
created_date: '2026-12-15T00:00:00Z'
updated_date: '2026-12-15T00:00:00Z'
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
- [x] #1 Add an explicit CLI command/flow to plan and apply selected GitHub templates (issue forms, chooser config, PR templates) with dry-run output and no implicit generation during run/check/config load.
- [x] #2 Enforce allowlisted workspace-contained destinations under `.github/`; reject absolute/escaping/symlink-unsafe paths and non-allowlisted targets.
- [x] #3 Render templates from trusted workspace context (no env/command output/network) and validate YAML issue forms/config structure before apply; fail dry-run on invalid rendered output.
- [x] #4 Preserve non-destructive behavior: existing files require `--force`, unchanged files are not rewritten, multi-file writes use atomic replacement with best-effort rollback.
- [x] #5 Add tests for path safety, rendering/validation, overwrite/dry-run behavior, and unchanged-output handling; document usage and alint boundary.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `crossgrain generate github-templates` (`--template <name>|--all`,
`--dry-run`, `--force`) and `crossgrain generate github-template <name>` for
explicit, opt-in generation of allowlisted GitHub contribution templates.
The new `GitHubTemplatesService` renders built-in Jinja2 templates from trusted
workspace metadata only (sandboxed environment, `StrictUndefined`), validates
issue-form/issue-config YAML structure before apply (so dry-run fails on invalid
output), and enforces allowlisted `.github/` destinations with symlink/escape/
non-regular-file rejection. Apply uses the existing `MutationPlan` atomic write
path, skips unchanged files, and requires `--force` for existing outputs.

Built-in templates: `bug-report.yml.j2`, `feature-request.yml.j2`,
`config.yml.j2`, and `pull-request.md.j2` under
`crossgrain/src/crossgrain/templates/github/`. Added service/CLI tests covering
selection/explicitness, dry-run no-write, apply, force overwrite, unchanged
output, invalid YAML/structure (including CLI dry-run), symlink escape, and
non-allowlisted destinations. README documents usage and the alint boundary
(Crossgrain generates files; policy/checking stays separate). The allowlisted
templates were materialized under `.github/` and the PR template was exempted
from rumdl MD041 as an intentional body fragment. (PRs #59, #60)
<!-- SECTION:FINAL_SUMMARY:END -->
