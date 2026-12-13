---
id: decision-5
title: Use staged offline link checks and a separate online task
date: '2026-12-09T19:10:00Z'
status: accepted
---

## Context

Link checking in Git hooks should avoid network-dependent commits.

## Decision

Run Lychee offline on staged Markdown and MDX through the existing pre-commit lint task. Full repository lint also checks maintained local links. Run the separate links task to check external URLs.

## Consequences

Hook checks staged documents against an index snapshot, not every unchanged document after a target deletion. Online checks depend on network and remote behavior.
