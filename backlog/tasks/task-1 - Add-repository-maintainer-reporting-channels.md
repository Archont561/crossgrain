---
id: TASK-1
title: Add repository maintainer reporting channels
status: Done
assignee: []
created_date: '2026-12-09 19:09'
updated_date: '2026-12-14 19:35'
labels: []
dependencies: []
type: task
ordinal: 1000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Choose and document usable private reporting contacts for security and conduct; the current files only recommend contacting maintainers privately.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A private security reporting channel is explicitly documented and verified by the maintainers.
- [x] #2 A private code-of-conduct reporting channel is explicitly documented and verified by the maintainers.
<!-- AC:END -->

## Progress

<!-- SECTION:PROGRESS:BEGIN -->
- Documented an explicit private security reporting channel in `templates/security.md.j2` / `SECURITY.md`: GitHub Security Advisories (`https://github.com/Archont561/crossgrain/security/advisories/new`).
- Documented an explicit conduct reporting contact in `templates/code-of-conduct.md.j2` / `CODE_OF_CONDUCT.md`: repository maintainer via GitHub (`https://github.com/Archont561`), with security-sensitive concerns routed to the security channel.
- Verification check (2026-12-13): GitHub API reported `private_vulnerability_reporting` was **disabled** for `Archont561/crossgrain` (`GET /repos/Archont561/crossgrain/private-vulnerability-reporting` => `{"enabled":false}`). Maintainer action required: enable private vulnerability reporting (or provide an alternative private security contact) before AC #1 can be considered verified.
- Maintainer verification (2026-12-14): maintainer enabled private vulnerability reporting for `Archont561/crossgrain` via GitHub API (`PUT /repos/Archont561/crossgrain/private-vulnerability-reporting`); follow-up check confirmed `{"enabled":true}` (`gh api repos/Archont561/crossgrain/private-vulnerability-reporting --jq '.enabled'` => `true`). AC #1 satisfied.
- Maintainer confirmation (2026-12-14): maintainer confirmed the documented conduct reporting contact (`https://github.com/Archont561`) is the intended private reporting channel. AC #2 satisfied.
<!-- SECTION:PROGRESS:END -->
