---
id: TASK-40
title: Address audit lint and API consistency findings
status: Done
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
- [x] #1 Resolve the reported `ruff check crossgrain/src crossgrain/tests` errors (UP037 in `context.py`/`template_engine.py`; F401 re-export case in `services/watch.py`) without changing runtime behavior.
- [x] #2 Make the watch helper re-export explicit or move test imports to the adapter module so private adapter symbols are not implicitly surfaced through `services.watch`.
- [x] #3 Align the `RunOptions`/`WatchOptions` and `core.run()` compatibility surface for the TASK-39 config objects (naming/export/signature as appropriate) while preserving existing call behavior.
- [x] #4 Add or adjust tests only for touched compatibility surfaces.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Fixed `UP037` by removing quoted return annotations in `services/context.py` and `services/template_engine.py` (both already use postponed annotations).
- Removed implicit watch helper re-exports from `services/watch.py` and updated `tests/crossgrain/services/test_watch.py` to import `_is_ignored_path` / `_normalize_watch_path` from `crossgrain.adapters.watch_events`.
- Aligned TASK-39 config/compatibility surface: `RunOptions` now exposes a `cache` alias property, `WatchOptions` exposes a `cache_enabled` alias property, and `core.run()` now accepts defaulted args/`RunOptions` pass-through while preserving existing call behavior; `RunOptions` is exported from `core`.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Resolved the audit lint/API consistency findings: `ruff check crossgrain/src crossgrain/tests` is clean, watch helper imports come from the adapter module (no implicit service re-export), and the TASK-39 run/watch option compatibility surface is aligned (`core.run`/`RunOptions`/`WatchOptions`) without runtime behavior changes. Verification: `ruff check` (src+tests) clean, `ruff format --check` clean, targeted pytest 90 passed, full `PYTHONPATH=crossgrain/src python -m pytest -q crossgrain/tests` 278 passed, `lint-imports` 6 contracts kept.
<!-- SECTION:FINAL_SUMMARY:END -->
