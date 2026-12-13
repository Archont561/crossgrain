---
id: decision-3
title: Generate documentation explicitly with protected writes
date: '2026-12-09T19:10:00Z'
status: accepted
---

## Context

Workspace and project documentation and agent guidance need customizable starting points.

## Decision

Render trusted Jinja2 templates explicitly using Crossgrain. Preview with dry-run and require force to replace existing files. Use separate root and project template settings; additional workspace documents require explicit templates.

## Consequences

Generation does not synchronize automatically; force replaces entire files. Template sandboxing is not a security boundary; review agent instructions.
