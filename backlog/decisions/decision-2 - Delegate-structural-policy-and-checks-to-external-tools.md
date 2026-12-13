---
id: decision-2
title: Delegate structural policy and checks to external tools
date: '2026-12-09T19:10:00Z'
status: accepted
---

## Context

Crossgrain needs repository checks without becoming a repository-policy engine.

## Decision

Alint owns repository structure and policy; Crossgrain tasks orchestrate alint and other external checkers. Tests, Gherkin runners, import-linter, and linters remain external.

## Consequences

Checkers must be provisioned separately. Alint counterpart rules verify presence, not behavioral coverage.
