---
id: TASK-62
title: Implement workflow schema validation and discovery
status: Done
assignee: []
created_date: '2026-12-13T00:00:00Z'
updated_date: '2026-12-13T00:00:00Z'
labels: []
dependencies:
  - TASK-55
  - TASK-56
  - TASK-57
references:
  - backlog/milestones/milestone-5 - Native-workflow-core-implementation.md
  - backlog/docs/doc-31 - Workflow-proposal-disposition-and-staged-backlog.md
  - backlog/docs/doc-12 - Safe-task-argv-and-placeholders-design.md
  - backlog/docs/doc-13 - Incremental-file-scoped-task-execution-design.md
  - backlog/docs/doc-14 - Declarative-task-conditions-design.md
type: task
ordinal: 62000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Implement the static v1 workflow contract and deterministic discovery foundation for the approved local task/shell core. Parse through Crossgrain's strict safe YAML loader, validate against a versioned closed JSON Schema, perform model-level structural checks, and resolve default/configured workspace-contained workflow roots without executing or compiling workflows. This task deliberately does not add runner behavior, CLI dispatch, plugins, macros, watch, hooks, or hosted workflow support.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Define and bundle a versioned Draft 2020-12 JSON Schema for the v1 workflow core: typed workflow inputs, jobs/needs, task references, and explicit literal supported-shell steps; unknown and hosted-only fields are rejected with path-specific diagnostics.
- [x] #2 Declare the schema validator as a direct core runtime dependency and validate package/wheel resource inclusion; keep the strict YAML loader as the only YAML parsing path.
- [x] #3 Add strict typed models and a semantic preflight pass for duplicate IDs/names, input definitions/defaults, job references, invalid `needs`, unsupported step variants, and cycles before any execution or other side effect.
- [x] #4 Discover `.crossgrain/workflows/*.yml` and `*.yaml` plus additive `[workflows].directories` from root `crossgrain.toml`, in stable lexical order; reject escaping roots, duplicate workflow names, and unreadable/malformed files with both source paths where applicable.
- [x] #5 Prove with tests that discovery and validation do not invoke tasks, shells, plugins, or mutate workspace files; cover duplicate YAML keys, YAML 1.2 booleans, schema errors, unsupported hosted fields, symlink/path escapes, duplicate names, and deterministic order.
- [x] #6 Preserve doc-12/doc-13/doc-14 boundaries and document public loader/discovery APIs for the subsequent DAG compilation task.
<!-- AC:END -->

## Implementation Notes

- This is the first implementation slice authorized by the TASK-55 disposition. It is not blanket authorization for the later phases.
- V1 core step variants are only existing task references and explicit literal shell steps. Reject `uses`, plugin, macro, expression, and hosted execution fields as unsupported; later extensions have separate milestones/tickets.
- Use `crossgrain.services.yaml_loader.safe_load`; do not add a second YAML loader or YAML 1.1 coercion behavior.
- No side effects during validation/discovery. Execution integration is owned by TASK-63.
- Retain exact named contexts, safe argv, structured task-local conditions, and existing cache contracts from docs 12–14.

## Completion Evidence

- Added the closed Draft 2020-12 workflow v1 schema as a bundled package resource, strict typed workflow models, path-specific schema diagnostics, and semantic checks for typed input bindings, job references, unique IDs, duplicate task ownership, `needs`, and dependency cycles.
- Added deterministic default/configured-root discovery from `.crossgrain/workflows` and root `[workflows].directories`; discovery is read-only and rejects escaping roots/files/default paths, missing configured roots, malformed TOML/YAML, and workspace-wide duplicate names with both source paths.
- Declared `jsonschema>=4.23,<5` directly in package and Conda metadata, refreshed `pixi.lock`, added root-manifest workflow settings, and exported/documented the static discovery/validation API. No task or shell execution was added.
- Tests: `crossgrain run crossgrain:test-fast` passed (331 passed, 3 skipped); all six import-boundary contracts were kept. Ruff, dependency check (`deptry`), `pyproject` validation, lock check, backlog config, Markdown/Vale/offline links passed. Built the wheel and verified the schema resource and runtime dependency metadata; loaded and validated a workflow using the built wheel.
