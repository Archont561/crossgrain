---
id: decision-6
title: Release from tags and manual rehearsals
date: '2026-12-09T19:10:00Z'
status: accepted
---

## Context

The repository needs repeatable release automation without implementing the generic Crossgrain release lifecycle.

## Decision

Use tag-push and manual workflow triggers; manual runs default to rehearsal. Crossgrain tasks build distributions and generate Convco release notes. PyPI and GitHub publishing are separate gated jobs.

## Consequences

Generated release notes depend on Git history and conventional commits. Hosted publication is not verified here; trusted publisher and tag protection need repository setup. Generic release commands remain unimplemented.
