---
id: TASK-40
title: Address audit lint and API consistency findings
status: To Do
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - backlog/tasks/task-39 - Introduce-task-key-and-run-config-value-objects.md
  - crossgrain/src/crossgrain/core.py
  - crossgrain/src/crossgrain/services/context.py
  - crossgrain/src/crossgrain/services/template_engine.py
  - crossgrain/src/crossgrain/services/watch.py
  - crossgrain/src/crossgrain/services/execution.py
  - crossgrain/tests/crossgrain/services/test_watch.py
type: task
ordinal: 40000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A post-TASK-39 audit found a small set of concrete lint/API consistency issues. `ruff check crossgrain/src crossgrain/tests` reports 4 pre-existing errors: two `UP037` quoted return annotations (`context.AppContext.for_workspace`, `template_engine.TemplateRenderer.for_workspace`) and two `F401` unused imports in `services/watch.py` (`_is_ignored_path`, `_normalize_watch_path`) that are currently only present as implicit re-exports for tests.

The TASK-39 value-object surface also has minor consistency gaps: the compatibility facade `core.run()` still exposes only the old positional signature (it forwards to `services.execution.run()`, which now accepts `RunOptions`), `RunOptions` uses `cache_enabled` while `WatchOptions` uses `cache`, and `execution.py` does not declare `__all__` for the new option type.

The audit also noted larger pre-existing complexity hotspots (`execution.run`, `documentation.plan`, `workspace._add_tasks`, `cache.fingerprint`) reported by `rude`; track those separately if they are prioritized.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Resolve the reported `ruff check crossgrain/src crossgrain/tests` errors (UP037 in `context.py`/`template_engine.py`; F401 re-export case in `services/watch.py`) without changing runtime behavior.
- [ ] #2 Make the watch helper re-export explicit or move test imports to the adapter module so private adapter symbols are not implicitly surfaced through `services.watch`.
- [ ] #3 Align the `RunOptions`/`WatchOptions` and `core.run()` compatibility surface for the TASK-39 config objects (naming/export/signature as appropriate) while preserving existing call behavior.
- [ ] #4 Add or adjust tests only for touched compatibility surfaces.
<!-- AC:END -->
