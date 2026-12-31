---
id: doc-1
title: Crossgrain prototype architecture
type: guide
created_date: '2026-12-09T17:51:00Z'
updated_date: '2026-12-09T19:10:00Z'
---

## Crossgrain prototype architecture

Crossgrain separates command presentation, reusable operations, and external process adapters. The CLI and service APIs remain experimental; release commands still explicitly fail without side effects. Project mutation and check delegation are implemented as prototype services.

```text
Narthex CLI (`crossgrain.cli`)
    ↓
Application services (`crossgrain.services`)
    ↓                        ↓
Domain/models/settings    I/O adapters (`crossgrain.adapters`)
                               ↓
                         Git and shell processes
```

The domain consists of `domain.py`, `domain_utils.py`, `models.py`, `settings.py`, and `errors.py`. `services.workspace.Workspace` is the currently mutable in-memory representation loaded from the canonical manifest; services consume it through the `WorkspaceView` protocol. Treat a loaded workspace as a snapshot rather than mutating it during a run. Watch mode reloads a fresh workspace after changes. The Pydantic models remain the manifest/ontology contract.

### Services

| Module | Implemented responsibility |
| --- | --- |
| `workspace` | Find/load/validate workspace manifests and build the in-memory representation. |
| `graph` | Project and task graph views, project dependents, cycle checks, prerequisite-first task closure. |
| `selectors` | Resolve task selectors and tags; does not drop prerequisites. |
| `planning` | Combine selection and graph traversal into a `TaskPlan`. |
| `execution` | Preflight Pixi environment requirements, schedule a plan, call the process adapter, propagate failures, use cache, and emit status messages through a callback. |
| `cache` | Fingerprint content and manage local cache records. |
| `affected` | Explain conservative task impact using shared project/task graph operations. |
| `impact` | Derive project impact from project changes and affected task inputs/prerequisites. |
| `changes` | Expose changed paths supplied by the Git adapter. |
| `projects` | Read-only project list/details. |
| `project_mutation` | Create validated project mutation plans and explicitly apply them with best-effort rollback. |
| `checks` | Run named root check tasks with caching disabled. |
| `documentation` | Render built-in or user-provided Jinja2 project and workspace documentation into previewable write plans. |
| `artifacts` | Query declared outputs and filesystem existence, not freshness. |
| `reports` | Summarize supported artifact formats. |
| `scaffold` | Explicitly create an initial workspace or task script. |
| `settings` | Resolve runtime settings and report validation errors. |
| `watch` | Poll and reload workspace/settings, calling the supplied runner. |

Project and task graphs remain **distinct**; a project dependency never automatically creates a task edge. `GraphService` is reused by graph presentation, validation, planning, affected analysis, cache source traversal, and scheduling. `Workspace`'s older `select`, `order`, and `affected` methods delegate to services for compatibility. `crossgrain.core` is a compatibility facade for earlier prototype imports; new internal code must not import it.

Services do not import Narthex or print status directly. The execution service accepts an event callback (status messages are still plain strings in this prototype); the task subprocess itself inherits standard output/error. The Narthex CLI composes services and adapters through dependencies and owns presentation and exit codes. I/O adapters wrap Git and ordinary shell command execution. File-based workspace, cache, artifact, and report I/O currently resides in services; there is no claim of complete hexagonal isolation.

Example API:

```python
from pathlib import Path
from crossgrain.services.workspace import WorkspaceService
from crossgrain.services.graph import GraphService
from crossgrain.services.planning import PlanningService
from crossgrain.services.affected import AffectedService
from crossgrain.services.execution import ExecutionService

ws = WorkspaceService().load(Path.cwd())
graph = GraphService(ws)
plan = PlanningService(ws, graph).plan(":test")
print(graph.project_graph())
print(plan.order)
chosen, reasons = AffectedService(ws, graph).affected(
    list(plan.selected), ["packages/core/src/lib.rs"]
)
# Opt-in side effects: this really runs shell commands.
# ok = ExecutionService(ws).run(chosen, jobs=2, emit=print)
```

### Import contracts

The prototype uses **import-linter** as a Pixi development dependency; it is not a Crossgrain runtime dependency. Contracts are in `crossgrain/pyproject.toml`:

1. Services cannot depend on the CLI, `crossgrain.core`, or Narthex, including indirectly.
2. Adapters cannot depend on services, the CLI, `crossgrain.core`, or Narthex.
3. Domain/models/settings cannot depend on services, adapters, the CLI, `crossgrain.core`, or Narthex.
4. CLI modules cannot directly import adapters, `crossgrain.core`, or `subprocess`; indirect use through a service is permitted.
5. Services cannot directly import `subprocess`; indirect use through an adapter is permitted.
6. Domain and settings modules cannot directly or indirectly import `subprocess`.

```sh
pixi run crossgrain run crossgrain:check-boundaries
pixi run crossgrain check            # alint, import-linter, then pytest
```

`.alint/tests/test_import_contracts.py` checks each forbidden import independently, exercises a transitive violation and confirms allowed adapter usage. Full tests and the non-slow pre-push task both depend on the boundary check. Alint validates the task wiring against `.alint/schemas/crossgrain-import-boundaries.schema.json`. Import-linter performs static analysis of Python imports: it does **not** prove runtime isolation, catch every dynamic import, enforce boundaries in user monorepos, or inspect Rust/TypeScript imports. These development contracts are separate from `crossgrain check boundaries`, which only delegates to a user-configured external check task.

Existing caveats still apply: no hermetic cache, multi-process locking, persistent task runner, release backend, crash-atomic multi-file transactions, or general repository guard is provided.

### Documentation templates

`DocumentationService.plan()` returns a reusable plan; `diff()` is read-only and `apply()` is explicit. Template selection, strict rendering, complete destination preflight and overwrite protection happen before application. Built-ins are packaged resources in `crossgrain/templates/`; CLI and manifest overrides select workspace-contained templates. The service passes only plain context data and excludes task environment values. It uses the same `MutationPlan` file-write machinery as project management, with optimistic checks and best-effort rollback, not a crash-atomic transaction. Jinja sandboxing does not make untrusted templates safe. See README for context, precedence and limitations.

### Self-hosted workspace

The repository-root `crossgrain.toml` discovers `crossgrain`, which has its own manifest, Python package, tests and examples. The root `check` task depends on `repo-check` (alint and repository policy tests) and `test`; `test` depends on `crossgrain:test`, which runs `crossgrain:check-boundaries` first. Pixi provides the editable package and tools but defines no tasks; `pixi run crossgrain check` executes the installed entry point. `.alint.yml` and `.alint/schemas/` enforce repository structure and the Pixi no-tasks policy. GitHub Actions runs the full check; the Lefthook pre-push task runs non-slow tests and their import-boundary prerequisite. Dogfooding tests and executable Gherkin scenarios inspect and plan the real workspace without recursively launching pytest. The optional Fumadocs site is an independent JavaScript application in `docs/`. The removed Meridian fixture no longer provides polyglot end-to-end test coverage.

Python tests mirror `crossgrain/src/` under `crossgrain/tests/`, with cross-module tests and Gherkin step definitions under `tests/integration/` while repository-wide policy tests live separately under `.alint/tests/`. Alint checks the expected mirrored test filename for each non-dunder Python source, plus the project layout. This establishes file presence, not test quality or coverage; pytest uses importlib import mode for duplicate test basenames.

The repository-specific `release-build` task orchestrates checks, a project wheel/sdist build, workflow linting, and Convco release-note generation. GitHub Actions uploads the outputs and separately publishes to PyPI and GitHub when non-rehearsal tag gates pass. Crossgrain release lifecycle CLI scaffolds remain unimplemented; Crossgrain is not a credential manager or release backend.
