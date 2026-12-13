---
id: TASK-5
title: Detect local link breakage caused by deleted targets
status: Done
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-10T18:05:00Z'
labels: []
dependencies: []
type: enhancement
ordinal: 5000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The offline pre-commit link check processes staged Markdown and MDX, so deleting a target alone may leave links in unchanged documents unchecked.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Detect a staged deletion or rename that breaks a link from an unchanged maintained document.
- [x] #2 Check the Git index snapshot without relying on unstaged content or network access.
- [x] #3 Cover staged deletion, rename, symlink handling and filenames with spaces.
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The staged hook now parses deletion and rename records safely and, when staged paths remove or move targets, checks every maintained Markdown/MDX source from a temporary Git-index snapshot. The scan remains offline, includes staged paths with spaces, and rejects indexed Markdown symlinks and snapshot escapes. Integration tests cover deleted and renamed targets, index-only content, offline links, spaces, and symlinks.
<!-- SECTION:FINAL_SUMMARY:END -->
