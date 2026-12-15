---
id: doc-27
title: Watch mode behavior smoke record
type: reference
created_date: '2026-12-13'
updated_date: '2026-12-13'
---

## Context

Manual smoke check of Crossgrain watch mode on 2026-12-13 while working on
`arena/c9903a3b-crossgrain` (workspace `crossgrain/examples/demo`).

## Command

```sh
cd crossgrain/examples/demo
PYTHONPATH=../src python -m crossgrain run app:build --watch --interval 1
```

## Observed behavior

1. **Initial run:** watch mode executed the selected task closure in plan order
   (`core:build`, then `app:build`) and reported both tasks as `done`.
2. **Change detection:** after `packages/core/src.txt` was modified, watch mode
   emitted `Change detected; rerunning.` and reran the affected closure
   (`core:build`, then `app:build`) successfully.
3. **Output:** the generated app output reflected the updated core input after
   the rerun.
4. **Shutdown:** the process stopped cleanly on interrupt/stop; the demo input
   file was restored to its original content after the smoke check.

## Result

No malfunction was observed during this smoke check. No follow-up defect task was
filed.
