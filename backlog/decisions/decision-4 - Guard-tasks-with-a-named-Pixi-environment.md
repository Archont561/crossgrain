---
id: decision-4
title: Guard tasks with a named Pixi environment
date: '2026-12-09T19:10:00Z'
status: accepted
---

## Context

Some tasks depend on tools available only in a named Pixi environment.

## Decision

An optional task require-env value checks inherited PIXI_ENVIRONMENT_NAME across the task graph before execution and cache hits. Crossgrain reports mismatches and conflicting requirements, but does not activate or install environments.

## Consequences

Environment markers can be spoofed and do not guarantee tool availability. Cross-environment graphs cannot run in one invocation.
