---
id: TASK-1
title: Add repository maintainer reporting channels
status: In Progress
assignee: []
created_date: '2026-12-09T19:09:00Z'
updated_date: '2026-12-14T19:25:00Z'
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
- [ ] #2 A private code-of-conduct reporting channel is explicitly documented and verified by the maintainers.
<!-- AC:END -->

## Progress

<!-- SECTION:PROGRESS:BEGIN -->
- Documented an explicit private security reporting channel in `templates/security.md.j2` / `SECURITY.md`: GitHub Security Advisories (`https://github.com/Archont561/crossgrain/security/advisories/new`).
- Documented an explicit conduct reporting contact in `templates/code-of-conduct.md.j2` / `CODE_OF_CONDUCT.md`: repository maintainer via GitHub (`https://github.com/Archont561`), with security-sensitive concerns routed to the security channel.
- Verification check (2026-12-13): GitHub API reported `private_vulnerability_reporting` was **disabled** for `Archont561/crossgrain` (`GET /repos/Archont561/crossgrain/private-vulnerability-reporting` => `{"enabled":false}`). Maintainer action required: enable private vulnerability reporting (or provide an alternative private security contact) before AC #1 can be considered verified.
- Maintainer verification (2026-12-14): maintainer enabled private vulnerability reporting for `Archont561/crossgrain` via GitHub API (`PUT /repos/Archont561/crossgrain/private-vulnerability-reporting`); follow-up check confirmed `{"enabled":true}` (`gh api repos/Archont561/crossgrain/private-vulnerability-reporting --jq '.enabled'` => `true`). AC #1 satisfied.
- AC #2 also requires maintainer confirmation that the listed conduct contact is the intended private reporting channel.
<!-- SECTION:PROGRESS:END -->
