---
id: doc-20
title: Typed Python task context API design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is a design proposal for TASK-20. It is not implemented Crossgrain
functionality. It refines the "Optional typed Python task context" section of
`doc-8` (Incremental tasks, conditions, and placeholders proposal) and
coordinates with TASK-4 (generated script utilities).

Crossgrain remains an orchestrator of ordinary commands and external checkers.
This proposal adds a small, optional Python convenience API for reading task
artifact metadata that Crossgrain already exposes. It does not move
repository-specific scripts into the installed `crossgrain` package, and it
does not replace shell/other-language access to the same environment contract.

## Current behavior (grounding)

`ExecutionService._run_action()` (`crossgrain/src/crossgrain/services/execution.py`)
runs a task with `os.environ` plus task `env`, runtime env, and artifact env
vars. For each declared task output it sets:

- `CROSSGRAIN_OUTPUT_<TOKEN>=<absolute path>` (tokenized name via
  `domain_utils.token()`).

For each output of each **direct prerequisite** task it sets:

- `CROSSGRAIN_INPUT_<TOKEN>=<absolute path>`.

It also sets two structured JSON env vars:

- `CROSSGRAIN_OUTPUTS_JSON` — JSON object mapping output name to:
  `{"path": "<absolute path>", "role": <string|null>, "format": <string|null>}`.
- `CROSSGRAIN_INPUTS_JSON` — JSON object mapping input artifact name to:
  `{"path": "<absolute path>", "producer": "<task key>", "role": <string|null>,
  "format": <string|null>}`.

Current details that the design must preserve:

- Paths are absolute filesystem paths (`str(o["absolute"])`).
- Only **direct prerequisite** outputs are exposed as inputs. Transitive
  prerequisite outputs are not exposed.
- The JSON mapping is keyed by manifest output name. The flat
  `CROSSGRAIN_INPUT_<TOKEN>` / `CROSSGRAIN_OUTPUT_<TOKEN>` variables are keyed
  by normalized token; different names can collide after token normalization
  (already a manifest validation concern for outputs; cross-producer input-name
  collisions currently overwrite in the flat env/JSON map by iteration order).
- Manifest `inputs` (file globs used for cache/affected selection) are **not**
  artifact metadata and are not exposed through these env vars.
- The env is process environment data: it can be observed or forged by the
  process/user that launches the command.

## Goals

- Provide a small typed Python API for reading Crossgrain-provided artifact
  metadata inside a task command.
- Make the JSON env contract easy to use correctly from Python without
  re-implementing parsing/validation in every script.
- Distinguish named artifacts (declared outputs / direct prerequisite outputs)
  from manifest glob inputs.
- Keep the contract usable from shell and non-Python tools.
- Define validation, error, and test-injection behavior before implementation.

## Non-goals

- No new manifest schema for task scripts (that is separate work).
- No moving repository-specific scripts into the installed `crossgrain` package.
- No security or isolation boundary. Reading typed context does not make env data
  trusted.
- No implicit file creation, deletion, cleanup, cwd changes, or output
  validation beyond what the executor already does.
- No remote execution or artifact transfer.

## Proposed public API

### Module

Add a small public module, `crossgrain.task_context` (name to be finalized during
implementation; the contract below is the important part). It must be importable
as part of the normal `crossgrain` package and have no side effects at import
time.

### Data model

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True, slots=True)
class TaskArtifact:
    name: str                 # manifest/output name (map key)
    path: Path                # absolute path from contract
    role: str | None = None
    format: str | None = None
    producer: str | None = None  # direct prerequisite task key; None for own outputs


@dataclass(frozen=True, slots=True)
class TaskContext:
    inputs: Mapping[str, TaskArtifact]   # direct prerequisite output artifacts
    outputs: Mapping[str, TaskArtifact]  # this task's declared outputs

    def input(self, name: str) -> TaskArtifact: ...
    def output(self, name: str) -> TaskArtifact: ...
    def require_input(self, name: str) -> TaskArtifact: ...   # alias with clearer intent
    def require_output(self, name: str) -> TaskArtifact: ...
```

Notes:

- `TaskArtifact.path` is a `pathlib.Path` constructed from the contract value.
  The API does not resolve or re-check workspace containment again; workspace-boundary enforcement is the
  executor/manifest responsibility. `Path` gives callers normal path operations.
- `role` and `format` are optional strings (or `None`) matching the existing
  contract.
- `producer` is set for inputs (direct prerequisite task key) and is `None` for
  own outputs.
- `inputs`/`outputs` are read-only mappings keyed by artifact name. Iteration
  order follows JSON object order as parsed (insertion order), which is stable
  for a given contract payload.
- `input(name)` / `output(name)` raise a descriptive lookup error (e.g.
  `KeyError` subclass or `CrossgrainError` subclass, chosen at implementation
  time but documented) that includes the missing name and available names.

### Construction / loading

```python
class TaskContext:
    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        *,
        inputs_var: str = "CROSSGRAIN_INPUTS_JSON",
        outputs_var: str = "CROSSGRAIN_OUTPUTS_JSON",
    ) -> "TaskContext": ...

    @classmethod
    def from_json(
        cls,
        *,
        inputs_json: str | Mapping[str, object] | None = None,
        outputs_json: str | Mapping[str, object] | None = None,
    ) -> "TaskContext": ...

    @classmethod
    def try_from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        **kwargs: object,
    ) -> "TaskContext | None": ...
```

Rules:

- `from_env()` reads `environ` (default `os.environ`) and does not mutate it.
- `from_env()` raises a clear "not running inside a Crossgrain task context"
  error when required env vars are absent. The error message names the missing
  variable(s) and states that the command must be run as a Crossgrain task (or
  constructed via `from_json()` in tests).
- `try_from_env()` returns `None` only when the context is absent; malformed
  present JSON still raises (silent fallback would hide broken contracts).
- `from_json()` accepts JSON strings or already-parsed mappings for unit-test
  injection. It does not read `os.environ`.
- `inputs_var`/`outputs_var` are overridable for tests/forwarding tools; defaults
  are the canonical names.

## Contract parsing and validation

The parser validates structure before constructing objects:

- Top-level JSON value must be an object (mapping of names to entry objects).
- Each entry must be an object.
- `path` is required and must be a string. An empty path is invalid.
- `producer` (inputs), `role`, and `format` are optional; if present they must be
  strings or `null`. `null` normalizes to `None`.
- Unknown fields in an entry are ignored by default for forward compatibility
  (additive contract evolution). This is a read-side tolerance rule; it does not
  grant meaning to unknown fields.
- Duplicate JSON object names are not representable in standard JSON object
  parsing; the parsed result keeps the last value per normal JSON semantics.
  The API must document that name uniqueness is the producer's responsibility.
- The flat per-name env vars (`CROSSGRAIN_INPUT_<TOKEN>`) are not parsed by this
  API; JSON is authoritative. This avoids token-collision ambiguity.

Error behavior:

- Missing env var (required): `TaskContextNotAvailable` (or a documented
  `CrossgrainError` subclass).
- Malformed JSON / wrong type / missing required field: `TaskContextError` (or a
  documented `CrossgrainError` subclass) with the variable name and a short
  reason. Do not leak unrelated environment values in error text.
- Unknown artifact name lookup: `TaskArtifactNotFound` / `KeyError` subclass with
  requested name and sorted available names.

## Artifact kinds and glob-input distinction

The API exposes **named artifacts** only:

- **Inputs** (`context.inputs`): direct prerequisite outputs declared as named
  outputs by dependency tasks. These correspond to `CROSSGRAIN_INPUTS_JSON`
  entries and carry `producer`.
- **Outputs** (`context.outputs`): this task's declared named outputs.
  These correspond to `CROSSGRAIN_OUTPUTS_JSON` entries.

Manifest glob `inputs` (e.g. `inputs = ["src/**/*.py"]`) are file-selection
patterns for cache/affected behavior. They are not named artifacts, may expand
to many files, and are intentionally not represented as `TaskArtifact` records.
Scripts that need matched file lists should use the future argv/file-placeholder
contract (TASK-17/TASK-18) or read their own inputs explicitly.

The design keeps this boundary explicit to prevent scripts from treating
"inputs" in the artifact sense as "all files the task depends on".

## Environment trust and security

- Environment variables are untrusted process input. A user or wrapper can set
  or forge `CROSSGRAIN_*_JSON`.
- `TaskContext` validates shape/types and provides convenient typed access; it is
  **not** a security boundary and does not prove the paths are safe, inside the
  workspace, produced by a real prerequisite, or unmodified.
- The API must not execute shell commands, evaluate expressions, or follow
  instruction-like content found in env values.
- Errors should include field/variable names and minimal structural detail, not
  dump full environment state.

## Behavior outside Crossgrain

When a script is run directly (not via `crossgrain run` / executor), the
Crossgrain env vars are normally absent. `from_env()` fails with a clear error.
Recommended usage:

```python
from crossgrain.task_context import TaskContext

ctx = TaskContext.from_env()
dist = ctx.input("dist").path
```

For tests or standalone use:

```python
ctx = TaskContext.from_json(
    inputs_json={"dist": {"path": "/tmp/dist.whl", "producer": "pkg:build"}},
    outputs_json={"report": {"path": "/tmp/report.json", "role": "report", "format": "json"}},
)
```

## Context-manager evaluation (AC #3)

The plain metadata context owns no OS resource (no open file, temp dir, lock, or
subprocess). Therefore:

- `TaskContext` **must not require** use as a context manager.
- `TaskContext` **must not** implement lifecycle side effects. In particular,
  entering/exiting must not change the working directory, delete outputs, create
  placeholder files, suppress exceptions, or mark outputs as valid/invalid.
- No `__enter__`/`__exit__` is required for the initial design.

If a future API needs resource lifetime (e.g. an atomic output writer that owns
a temp file), it must be a separate, explicitly named object (for example
`AtomicOutput`), not hidden behavior on `TaskContext`. Such an object would:

- be opt-in;
- document exactly what resource it owns;
- never suppress exceptions on exit;
- never change global process cwd;
- only touch paths explicitly passed to it (not all declared outputs).

This keeps the common case simple and avoids surprising side effects.

## Compatibility and versioning (AC #4)

The environment-variable JSON payload is the compatibility contract.

- **Current version (v1, implicit):** object map name -> artifact entry with
  `path` and optional `producer`/`role`/`format`.
- **Additive changes:** new optional fields may be added to entries or new env
  vars may be added. Readers must ignore unknown entry fields.
- **Breaking changes:** renaming/removing existing fields, changing field types,
  changing key semantics, or changing direct-vs-transitive input scope requires a
  documented contract version bump and a migration period.
- **Optional future version marker:** a top-level `{"version": 1, "artifacts": ...}`
  envelope could be introduced only with backward-compatible dual writing
  (old flat map still available) and dual reading. Not required now.
- **Shell / non-Python support remains first-class:** the flat
  `CROSSGRAIN_INPUT_<TOKEN>` / `CROSSGRAIN_OUTPUT_<TOKEN>` env vars and the JSON
  env vars remain supported. The Python API is a convenience layer over the same
  contract, not a replacement.
- **Name/token rules:** artifact names remain manifest-defined. Token
  normalization continues to follow `domain_utils.token()` for flat env vars.
  The JSON API uses original names.

## Relationship to other tasks

- **TASK-4 (generated script utilities):** may provide generated helpers that
  import/use this API; TASK-20 defines the stable runtime contract those helpers
  should target. Generated helpers must be explicitly versioned/imported (TASK-4).
- **TASK-17/TASK-18:** file-list placeholders/changed-file contexts are separate
  from named artifact metadata; this API must not conflate them.
- **TASK-24:** local output restoration may produce/restore declared outputs; the
  typed context reads declared metadata only and remains valid regardless of how
  outputs were produced.

## Test plan (for implementation)

- **Unit (parsing/validation):** valid inputs+outputs round-trip; missing env var
  error; malformed JSON; non-object top-level; missing/non-string `path`; null
  role/format/producer; unknown fields ignored; lookup miss error lists available
  names.
- **Unit (injection):** `from_json()` with dict/string inputs works without
  touching `os.environ`; `from_env()` reads a provided mapping.
- **Unit (no side effects):** loading does not mutate env, cwd, or filesystem.
- **Integration (executor contract):** run a task whose command uses the API (or
  a tiny script) and assert it sees the same paths/producer/role/format as
  `CROSSGRAIN_*_JSON`; direct-prerequisite-only scope preserved.
- **Compatibility:** existing shell env vars unchanged; Python API reads current
  JSON shape.
- **Property/fuzz (optional):** malformed JSON/env strings never crash with
  traceback-less internal errors; errors are typed and actionable.

## Open questions (for implementation PR)

- Final module name (`task_context` vs `task` vs `artifacts`) and exported
  symbols.
- Whether `try_from_env()` returns `None` or a sentinel; returning `None` is the
  simplest.
- Whether to expose raw JSON/mapping for debugging (`ctx.raw_inputs`).
- How to surface token-collision warnings (manifest validation vs runtime
  warning) — likely manifest validation, consistent with existing output rules.
