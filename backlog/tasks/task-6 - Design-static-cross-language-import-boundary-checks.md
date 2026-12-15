---
id: TASK-6
title: Design static cross-language import boundary checks
status: Done
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-14T00:00:00Z'
labels: []
dependencies: []
references:
  - backlog/docs/doc-6 - Crossgrain-roadmap-and-integration-boundaries.md
  - backlog/docs/doc-10 - Project-aware-policy-and-execution-roadmap.md
  - backlog/docs/doc-24 - Static-cross-language-import-boundary-checks-design.md
type: spike
ordinal: 6000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Investigate the requested static grep-like cross-language import boundaries for repository projects, keeping policy in alint and external checkers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Specify supported languages and static imports, explicitly excluding dynamic imports.
- [x] #2 Describe how configured external tools and alint policy are orchestrated through Crossgrain.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added `backlog/docs/doc-24 - Static-cross-language-import-boundary-checks-design.md`
defining a conservative static-only boundary-check model. The design specifies
candidate supported static import forms by language (Python/TS-JS/Go), explicitly
excludes dynamic/computed imports, and describes orchestration: alint/external
checkers own rules and findings, Crossgrain runs them as tasks and aggregates
reports. It also covers unknown-resolution handling, grep-vs-parser limits, and
an implementation test plan. Investigation only; no runtime implementation.
<!-- SECTION:FINAL_SUMMARY:END -->
