---
id: TASK-32
title: Address source-code audit findings (ruff/rude/clean-code)
status: Done
assignee: []
created_date: '2026-12-13'
updated_date: '2026-12-13'
labels: []
dependencies: []
references:
  - .agents/skills/clean-code-principles/SKILL.md
  - backlog/tasks/task-31 - Prototype-hybrid-watch-policy-guarding.md
type: task
ordinal: 32000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source-code audit on `origin/main` (`e7aa97d`) using `.agents/skills/clean-code-principles/SKILL.md` and lint tools (`ruff`, `rude`) found no blocking CI-gate failures (`ruff format` clean; no `F821/F822,F823,E9`), but identified mechanical lint debt and maintainability hotspots. Track and fix the actionable findings without changing runtime behavior.

Evidence (2026-12-13, `e7aa97d`):

- `ruff check crossgrain/src crossgrain/tests scripts`: 137 errors (94 fixable) — I001 81, PLW1510 21, F401 10, PLR0402 6, B008 5, RUF100 4, PLC0414 3, RUF022 2, BLE001/UP035/S102/PIE810/RUF012 1.
- `ruff format --check crossgrain/src crossgrain/tests scripts`: 132 files already formatted.
- `rude check crossgrain/src/crossgrain`: 310 errors / 393 warnings (non-gating). Top: E501 278, CC901 164, CC403 54, CC101 27, CC105 20, CC102 16, CC304 14, CC106 14, CC104 11, C901 11, CC303 9. Hotspots: `services/watch.py`, `services/workspace.py`, `services/execution.py`, `services/documentation.py`, `cli/tasks.py`, `settings.py`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Fix high-signal ruff findings without behavior change: make `subprocess.run(...)` intent explicit with `check=` where return codes are handled manually (`crossgrain/src/crossgrain/adapters/git.py`, `crossgrain/src/crossgrain/adapters/processes.py`, `scripts/_utils/changes.py`, `scripts/_utils/lint.py`; reviewed test scripts and `.alint/tests`), make `services/checks.py:TASKS` an immutable/`ClassVar` mapping, and keep scheduler failure isolation in `services/execution.py` but annotate the intentional broad catch (`# noqa: BLE001`) and include exception type in the message.
- [x] #2 Apply safe mechanical ruff cleanup (`I001`/`RUF022`/`UP035`/`PLC0414`/`RUF100`) with review, and decide/codify policy for framework-style findings (`B008` Typer defaults in `crossgrain/src/crossgrain/cli/tasks.py`; side-effect registration imports in `crossgrain/src/crossgrain/cli/__init__.py`) via focused code/config change rather than ad-hoc suppression scatter.
- [x] #3 Reduce the highest-value structural complexity hotspots called out by the audit (`services/watch.py` event loop/constructor surface, then touched areas in `services/workspace.py` / `services/execution.py` / `services/documentation.py`) by extracting small helpers/config objects while preserving runtime behavior and CLI contracts.
- [x] #4 Define how `rude` findings are treated (actionable rules vs accepted noise such as E501/CC901/CC403 mass warnings) so future audits are actionable; do not add unstable timing/quality CI gates.
- [x] #5 Preserve behavior: existing tests/lint/format gates remain green; add or adjust tests only where refactors change executable paths.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
- Fixed PLW1510 across real and test code by adding explicit `check=False` to `subprocess.run(...)` call sites that intentionally handle return codes/output manually (adapters, script utilities, crossgrain/script tests, `.alint/tests`).
- `services/checks.py`: made `TASKS` a `ClassVar[dict[str, str]]` (immutable contract).
- `services/execution.py`: preserved broad scheduler isolation but annotated `# noqa: BLE001` and included `type(e).__name__` in the failure message.
- Mechanical cleanup applied with review: I001 import sorting, RUF022 `__all__` sort, UP035 `Iterator` import, PLC0414 redundant aliases, RUF100 unused suppression directives, PLR0402 import alias style, PIE810 `startswith` tuple.
- Policy codified: CLI side-effect registration imports in `crossgrain/src/crossgrain/cli/__init__.py` are explicit and linter-clean via exported `__all__` (no per-line suppression scatter); reported Typer `B008` defaults in `cli/tasks.py`/`cli/project.py`/`cli/workspace.py` converted to `Annotated` where safe (workspace init default moved to a module constant).
- Refactors (behavior-preserving): `services/watch.py` deduped overflow/rerun handling and extracted `_reconcile_interval_for`/`_rerun`/`_overflow_warning`; `services/workspace.py` extracted `_validate_output_overlaps` and `_resolve_and_validate_dependencies` from `__init__`; `services/execution.py` extracted `_task_env`. `documentation.py` remains a follow-up hotspot (not modified).
- `rude.toml`: documented actionable-vs-noise policy (E501/CC901/CC403/W191 treated as accepted noise by triage; structural/correctness rules actionable when touching code). Ignore list remains schema-locked to `F823` per `.alint/schemas/rude-config.schema.json`; no CI gate added (rude remains signal-only).
- Note: task AC#1 originally named `scripts/check_links.py`/`scripts/_utils/sync.py`; actual PLW1510 sites were `scripts/_utils/changes.py` and `scripts/_utils/lint.py` (corrected above).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Addressed TASK-32 audit findings without changing runtime behavior. Broad `ruff check` (src/tests/scripts/.alint/tests) is clean (0 findings), and the repo gate remains green (`ruff check --select F821,F822,F823,E9`, `ruff format --check`). Fixed high-signal issues (explicit `subprocess.run` `check=` intent, `checks.TASKS` ClassVar, annotated scheduler BLE001 with exception type) and applied safe mechanical cleanup (imports/sorting/aliases/unused noqs/typing import). Codified policies for Typer B008 and CLI registration imports (Annotated/module-constant/explicit `__all__`, no suppression scatter) and documented rude actionable-vs-noise policy in `rude.toml` (E501/CC901/CC403/W191 classified as accepted noise; schema-locked ignore stays `F823`). Rude remains signal-only/non-gating (315 errors / 396 warnings under locked config; ~145 structural warnings when noise categories are triaged out). Reduced watch/workspace/execution hotspots via small extracted helpers while preserving behavior. Tests: `pytest -q crossgrain/tests` (247 passed), `pytest -q scripts/tests` (76 passed), `pytest -q .alint/tests` (120 passed).
<!-- SECTION:FINAL_SUMMARY:END -->
