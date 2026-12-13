---
id: TASK-9
title: Verify supported platforms beyond Linux x86-64
status: To Do
assignee: []
created_date: '2026-12-09T19:10:00Z'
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
- [ ] #2 Document unsupported features, shell differences and reproducible results.

## Progress

Added tox to the Pixi release environment and a `tox -e platform` check for CLI help plus the Crossgrain Python test suite. CI now schedules that check on Ubuntu x86-64, macOS ARM64, and Windows x86-64. The local Ubuntu run passed (237 tests); macOS and Windows results remain pending CI. The Windows Git-hook integration fixture currently skips because it requires a POSIX shell wrapper, so hook support on Windows is not yet verified. See `docs/platform-support.md` for the scope and known limitations.
<!-- AC:END -->
