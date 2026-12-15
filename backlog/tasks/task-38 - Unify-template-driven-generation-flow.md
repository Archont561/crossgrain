---
id: TASK-38
title: Unify template-driven generation flow
status: To Do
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
- [ ] #1 Introduce a shared template renderer/factory over the existing sandboxed Jinja environment and namespace loader for template-driven generators.
- [ ] #2 Reuse a common generation/mutation planning path for docs, script-utils, and GitHub template outputs (file edits, diff/preview, force/overwrite policy) where behavior is equivalent.
- [ ] #3 Preserve existing CLI commands, template contexts, output paths, and safety checks; existing generator tests remain green.
<!-- AC:END -->
