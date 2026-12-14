---
id: TASK-9
title: Verify supported platforms beyond Linux x86-64
status: In Progress
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies: []
type: task
ordinal: 9000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The prototype has been exercised on Linux x86-64; Pixi lists other platforms but that alone does not validate behavior.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Exercise CLI, scripts, Pixi environment checks and hooks on macOS ARM64 and Windows where available.
- [x] #2 Document unsupported features, shell differences and reproducible results.
<!-- AC:END -->

## Progress

<!-- SECTION:PROGRESS:BEGIN -->
- Added `tox` to the Pixi release environment and a `tox -e platform` check for CLI help plus the Crossgrain Python test suite.
- CI runs platform verification on Ubuntu x86-64 and Windows x86-64 for PRs/pushes; macOS ARM64 runs on main pushes / `workflow_dispatch` (runner-capacity optimization, PR #26). Release smoke tests run on Linux/macOS/Windows.
- Verified green on main `b0e97c4` (CI run 49307733386, 2026-12-14): check + Ubuntu x86-64 + macOS ARM64 + Windows x86-64 all passed. v0.1.0 release smoke (49310467700) also passed on Linux/macOS/Windows.
- Added `docs/platform-support.md` documenting exercised scope, reproducible commands, and known limitations.
- Remaining for AC #1: full Git-hook/Pixi-environment checks on macOS/Windows; the Windows Git-hook integration fixture is still POSIX-shell-oriented and skipped on Windows.
<!-- SECTION:PROGRESS:END -->
