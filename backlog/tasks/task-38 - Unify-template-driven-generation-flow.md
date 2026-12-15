---
id: TASK-38
title: Unify template-driven generation flow
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/tasks/task-27 - Implement-GitHub-contribution-template-generation.md
  - backlog/tasks/task-28 - Implement-reusable-template-macro-namespaces.md
  - backlog/tasks/task-29 - Implement-generated-script-utilities.md
  - crossgrain/src/crossgrain/services/documentation.py
  - crossgrain/src/crossgrain/services/script_utils.py
  - crossgrain/src/crossgrain/services/github_templates.py
  - crossgrain/src/crossgrain/services/template_engine.py
  - crossgrain/src/crossgrain/services/generation.py
type: task
ordinal: 38000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Documentation, script-utils, and GitHub template generation follow similar flows (resolve template/input, render/build content, produce file edits, preview diff, apply with overwrite/force rules) but implement them separately. Unify the shared generation flow to reduce duplication and keep safety/preview behavior consistent.

Pattern fit: Factory for configured template renderer/environment, Template Method/shared planner for render-plan-apply flow, small value objects for generated file plans.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Introduce a shared template renderer/factory over the existing sandboxed Jinja environment and namespace loader for template-driven generators.
- [x] #2 Reuse a common generation/mutation planning path for docs, script-utils, and GitHub template outputs (file edits, diff/preview, force/overwrite policy) where behavior is equivalent.
- [x] #3 Preserve existing CLI commands, template contexts, output paths, and safety checks; existing generator tests remain green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Added `TemplateRenderer` in `crossgrain/src/crossgrain/services/template_engine.py` as a small factory/renderer over the existing sandboxed Jinja environment and namespace loader (`for_workspace(...)` + `render(...)`); kept `build_environment`/`render_template_source` compatible.
- Added `crossgrain/src/crossgrain/services/generation.py` with shared generation primitives: `read_text_file`, `GenerationPlan` (common mutation/requires-force plan with `diff()`/`apply()`), and `plan_file_write(...)` for shared file safety and overwrite/edit planning.
- Refactored `documentation.py`, `script_utils.py`, and `github_templates.py` to use the shared renderer/plan helpers while preserving service-specific selection, template context, destination validation, and CLI-facing plan shapes (`DocumentationPlan.sources`, `ScriptUtilsPlan.files`, `GitHubTemplatesPlan.sources`).
- Added mirrored focused tests for the new shared module: `crossgrain/tests/crossgrain/services/test_generation.py`.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented TASK-38 by unifying template-driven generation around shared primitives: `TemplateRenderer` (sandboxed Jinja renderer/factory) and `GenerationPlan`/`plan_file_write`/`read_text_file` (shared file planning + force/diff/apply behavior). Docs, script-utils, and GitHub template services now reuse those common paths while keeping their existing command surfaces, contexts, output rules, and plan shapes intact. Verification: `ruff format` and `ruff check --select F821,F822,F823,E9,I001` clean for touched files, `alint check` passed (78 rules), and `pytest -q crossgrain/tests` passed (268 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
