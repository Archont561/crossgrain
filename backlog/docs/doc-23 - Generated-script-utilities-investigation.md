---
id: doc-23
title: Generated script utilities investigation
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is an investigation for TASK-4. It is not implemented Crossgrain
functionality.

Crossgrain can scaffold scripts (`crossgrain new script`) and exposes task
artifact metadata through environment variables (`CROSSGRAIN_INPUTS_JSON`,
`CROSSGRAIN_OUTPUTS_JSON`, and per-name `CROSSGRAIN_INPUT_<TOKEN>` /
`CROSSGRAIN_OUTPUT_<TOKEN>`). TASK-20 (doc-20) defines the typed Python runtime
contract for reading that metadata. This document explores *generated* helper
utilities for scripts that want a small, explicit interface for common artifact
operations.

## Problem

Task scripts often need the same boilerplate: read input/output paths from
Crossgrain env vars, fail with clear errors, create parent directories, and
handle "run outside Crossgrain" cases. Repeating this in every script is noisy
and error-prone, but moving repository-specific helpers into the installed
Crossgrain package would couple repos to package internals.

## Current behavior (grounding)

- `services/scaffold.py` generates static starter scripts for bash/python/
  typescript (`register_script_template`, `scaffold_script`). Templates are
  static content; no artifact helper is generated.
- `services/execution.py` provides the artifact env contract (see doc-20).
- Python tasks can import `crossgrain` if the package is installed/available;
  repo scripts should not require editable-install-only layouts unless
  documented.

## Proposal

Generate small, versioned helper files into a workspace-owned location only when
explicitly requested. Helpers are ordinary source files in the repository (or a
selected scripts directory), reviewed like any other generated file.

Illustrative command shape:

```sh
# Illustrative only: not implemented.
crossgrain generate script-utils --lang python --dir scripts/crossgrain
crossgrain generate script-utils --lang bash --dir scripts/crossgrain
```

No helper is generated implicitly.

## Candidate languages and interface

### Python

Prefer a thin generated wrapper that delegates to the public
`crossgrain.task_context` API (doc-20) when available, or a small stdlib-only
fallback if the project chooses no runtime dependency. The interface should be
stable and minimal:

```python
ctx = task_context()          # reads CROSSGRAIN_* JSON env
inp = ctx.input_path("name")  # Path
out = ctx.output_path("name") # Path
ctx.ensure_output_parent("name")
```

The generated file must not contain repository-specific business logic.

### POSIX shell

Provide an explicitly sourced file (not auto-executed):

```sh
. scripts/crossgrain/task_context.sh
cg_input_path "name"
cg_output_path "name"
cg_require_env "NAME"
```

Implementation uses `python3`/`jq` only if explicitly declared; a pure-shell
fallback should handle the simple per-name env vars (`CROSSGRAIN_INPUT_<TOKEN>`)
without requiring JSON tooling. JSON parsing in shell is optional and must be
clearly labeled.

### TypeScript (Bun/Node)

Provide an explicit importable module:

```ts
import { taskContext } from "./crossgrain/task_context.ts";
const ctx = taskContext();
```

Runtime requirement (Bun/Node) must be declared by the generated template
metadata.

## Common operations

The minimal interface should cover:

- Read named input/output artifact path by manifest name.
- Read role/format/producer metadata where available.
- List available input/output names for diagnostics.
- Fail clearly when a name is missing (include available names).
- Fail clearly when required Crossgrain env vars are missing.
- Optional helper: ensure parent directory exists for an output path.
- Optional helper: require env var / non-empty value.

Out of scope: file copying, build logic, deployment, network calls, process
orchestration.

## Versioning and explicit sourcing/importing

- Generated files include a header comment with generator name and interface
  version (e.g. `crossgrain-script-utils v1`).
- Scripts import/source them explicitly; no implicit global shell profile or
  Python site-packages mutation.
- Backward-incompatible helper interface changes require a new versioned file or
  explicit migration; existing generated files are not silently rewritten unless
  the user requests regeneration with `--force`.
- Regeneration is explicit and uses the same dry-run/overwrite protection model
  as other generated files.

## Cache inputs and reproducibility

- If a task uses a generated helper file, the helper file path should be included
  in task `inputs` (or otherwise tracked) so cache invalidates when the helper
  changes.
- Generated helpers must be deterministic for a given version and options.
- Helpers must not read undeclared ambient state except the documented
  Crossgrain env vars / process env requested by the caller.

## Interpreter/runtime requirements

- Python helpers: Python 3.10+ (matching project baseline) or stdlib-only subset
  as documented.
- Shell helpers: POSIX `sh` where possible; if Bash is required, the shebang and
  docs must say so.
- TypeScript helpers: declare Bun/Node requirement explicitly; do not assume both.

## Safety and boundaries

- Generated helpers run inside user scripts; they are not privileged.
- No shell interpolation of artifact names into commands.
- No path writes outside caller-selected output paths.
- No secret handling beyond reading explicitly requested env vars.
- Errors must not dump unrelated environment variables.

## Alint / policy integration

- `alint` may enforce that scripts source/import approved helper paths or that
  generated helpers exist, if a repo chooses that policy.
- Crossgrain owns generation; alint owns structural policy.

## Test plan (for implementation)

- Unit: generated Python/shell/TS helpers parse sample env contracts.
- Unit: missing name/env produces clear errors.
- Unit: shell helper handles spaces/special chars in paths without eval.
- Integration: scaffold + generate helper + run task that consumes artifact via
  helper.
- Regeneration: dry-run shows diff; existing file requires `--force`.
- Compatibility: helpers read the same contract as doc-20; flat env vars remain
  usable.

## Recommendation

Start with Python only (delegating to doc-20's runtime API) and a minimal POSIX
shell helper for `CROSSGRAIN_INPUT_<TOKEN>` / `CROSSGRAIN_OUTPUT_<TOKEN>`.
Defer TypeScript until there is a concrete Bun/Node task-script use case.
Keep helpers generated and explicit, not auto-injected.
