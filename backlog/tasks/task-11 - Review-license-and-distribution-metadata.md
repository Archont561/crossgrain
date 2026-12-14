---
id: TASK-11
title: Review license and distribution metadata
status: In Progress
assignee: []
created_date: '2026-12-09T19:10:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies: []
type: task
ordinal: 11000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The repository has a root MIT license and vendored upstream licenses. Verify package metadata and artifacts rather than assuming they include the right notices.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Confirm maintainers have authority for the selected copyright attribution and license.
- [x] #2 Inspect wheel and source distribution metadata and included notices; correct omissions if needed.
- [x] #3 Preserve and document third-party licenses for vendored styles.
<!-- AC:END -->

## Progress

<!-- SECTION:PROGRESS:BEGIN -->
- Inspected v0.1.0 sdist/wheel: package metadata was present, but the LICENSE file was missing from both the sdist and wheel.
- Added `crossgrain/LICENSE` (copy of repo root MIT license) and `license-files = ["LICENSE"]` in `crossgrain/pyproject.toml`; rebuilt artifacts now include `LICENSE` in the sdist and `crossgrain-0.1.0.dist-info/licenses/LICENSE` in the wheel.
- Confirmed vendored Vale style licenses are preserved (`.vale/styles/Google/LICENSE`, `.vale/styles/Microsoft/LICENSE`, `.vale/styles/write-good/LICENSE`) and added `THIRD_PARTY_NOTICES.md`; root README/template and `crossgrain/README.md` (package README) now reference it.
- AC #1 remains a maintainer/legal confirmation (copyright attribution authority) and was not asserted by the agent.
<!-- SECTION:PROGRESS:END -->
