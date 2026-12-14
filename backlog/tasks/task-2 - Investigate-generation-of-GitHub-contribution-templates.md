---
id: TASK-2
title: Investigate generation of GitHub contribution templates
status: Done
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-14T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-5 - Documentation-and-template-generation-reference.md
  - backlog/docs/doc-21 - GitHub-contribution-template-generation-investigation.md
  - backlog/tasks/task-3 - Investigate-reusable-template-specific-macros.md
type: spike
ordinal: 2000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Explore explicit generation of issue forms and pull request templates under .github. This was discussed as a possible feature, not approved as an implementation commitment.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Document supported destinations, template context, YAML validation and overwrite protection.
- [x] #2 Propose safe workspace-contained paths, dry-run behavior, tests and alint integration.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-21 - GitHub-contribution-template-generation-investigation.md`
evaluating explicit Crossgrain generation of `.github/` contribution templates.
The proposal documents an allowlisted destination set (issue forms, issue chooser
config, PR templates), workspace-relative template sources, workspace template
context (no env/command output/network), YAML parse/structural validation for
issue forms and `config.yml`, and the existing non-destructive generation model
(dry-run plan/diff, `--force` overwrite, per-file atomic replacement with
best-effort rollback, no stale-file deletion). It also specifies
workspace-contained path/symlink safety rules, an implementation test plan, and
alint integration boundaries (policy checks may require templates; no alint
runtime dependency on Crossgrain). Investigation only; no runtime implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
