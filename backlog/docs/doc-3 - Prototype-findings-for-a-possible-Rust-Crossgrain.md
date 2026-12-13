---
id: doc-3
title: Prototype findings for a possible Rust Crossgrain
type: other
created_date: '2026-12-09T17:51:00Z'
updated_date: '2026-12-09T19:10:00Z'
---

## Prototype findings for a possible Rust Crossgrain

These are observations from this small implementation and synthetic two-project demo, **not** results of benchmarking or testing real repositories. Earlier sections are historical and may describe capabilities that were subsequently added; see the CLI status and workspace conventions documents for the current state.

1. **Project relations and task edges are different.** `app` depends on `core`, which affects source freshness and affected propagation; `app:build` still explicitly depends on `core:build`. This avoids accidentally running every upstream task. Keep those graph types distinct in the Rust model.
2. **An artifact contract can stay language-neutral.** Tasks are plain commands; paths and optional metadata cross process boundaries as environment variables/JSON. Direct prerequisite output names can collide after environment normalization, so validate before running. A scalable design may need namespaced artifact references rather than globally unique direct names.
3. **Cache correctness is the hardest semantic boundary.** Hashing declared content, outputs and upstream artifacts worked in the demo, including output deletion and upstream edits, but does not observe ambient environment, toolchain versions, external services or unlisted inputs. Project-wide source hashing is simple and conservative, but expensive and noisy. A Rust design needs an explicit completeness contract, stable cross-platform path semantics, concurrency locks, atomic state, and a clear no-cache fallback before claiming correctness.
4. **Affected selection should err on the side of extra work.** This prototype handles deleted/untracked files and propagates project changes; unknown root files select all projects. File-to-task matching and source glob semantics should be unified and tested against real native manifests, shared config, renames, nested projects, hidden files and symlinks before optimizing precision.
5. **Reports are adapters, not generic merges.** Named roles let users discover JUnit, SARIF, Cobertura and LCOV; their semantics differ. This prototype reads simple counts only and cannot reliably merge, de-duplicate or verify provenance. Delegate actual format-specific merging to suitable native tools.
6. **Scheduler behavior needs explicit contracts.** The prototype deduplicates a task and blocks its downstream dependents after failure while allowing unrelated work to finish. Test cancellation, log multiplexing, signal propagation, retry policy, persistent tasks, external resources, multi-process locking, and failed-run reporting in a production design.
7. **Explicit limits matter.** Watch is polling rather than real-time guarding; Pydantic validates field types and rejects unknown fields, but cross-system consistency and policy validation are still incomplete; no ecosystem dependency discovery, static boundary checks, alint integration, release planning, artifact restoration, or production portability is implemented. Separate Crossgrain's coordination from Pixi, alint and release tools rather than reimplementing them.

### Suggested next experiments

- Run a representative Rust-core/multi-language-bindings repository with caching disabled first; compare its graph and actual outputs against existing automation.
- Version the manifest schema and specify migration; improve diagnostics and compatibility guarantees. Specify nested project ownership and `**`/hidden-file/symlink semantics consistently for affected and hashing.
- Add black-box contract tests for environment propagation, concurrent tasks, failed/missing/stale output, changed/deleted/renamed inputs, cache integrity and process interruption. Use them for both implementations.
- Measure hashing and scheduling overhead and correctness against a known baseline before choosing caching defaults or implementing the Rust version.
- Prototype project-aware invocation of alint and a read-only release proposal separately; neither exists here.

### Meridian fixture observations

Historically, the now-removed five-project Rust/Python/TypeScript Meridian fixture exercised a real compiled executable and fan-out/fan-in JSON artifacts. An opt-in Linux integration test verified a successful CI run, repeated-build cache hits, propagation of a shared-data edit, report discovery, and downstream blocking after a Rust compile error. At the time, a Pixi named task ran from the Pixi workspace root; the current configuration has no named tasks, and `pixi run crossgrain` from a nested workspace has been verified. JUnit wrappers that report a whole test command as one case cannot be treated as native per-test counts. These are fixture observations, not real-repository benchmarks.

### Canonical metadata and typed models

Crossgrain now loads workspace and project metadata from `crossgrain.toml` and validates it using Pydantic. The graph snapshot is exportable as JSON. The lifecycle, policy, and release models are not wired to execution or persisted. Metadata version strings are not synchronized with native manifests; that needs an explicit ownership and integration design. Manifest and artifact-metadata changes are included in task fingerprints, though ambient dependencies remain untracked.

### Runtime settings

Pydantic Settings resolves CLI overrides, CROSSGRAIN_ environment variables, root manifest settings, and built-in defaults in that order. The manifest itself is validated even if a higher-priority source would replace a field. The prototype intentionally has no implicit dotenv or global config; task-level cache=false is never overridden by a global cache setting. Watch reloads settings and retains explicit CLI overrides.

### CLI scaffolding

The CLI is modularized into Typer command modules. Project, task-graph and artifact inspection can reuse the existing ontology, but project mutation, check integrations and release commands intentionally fail without side effects. Defining those interfaces first keeps release ownership and approval semantics open for further design.

### Service extraction and import contracts

The runner now separates services, domain types, and Git/process adapters; `crossgrain.core` remains a compatibility facade. Shared graph operations support planning, scheduling, inspection, cache source traversal and affected analysis. Five import-linter contracts run before the test suite, and tests inject forbidden imports in a temporary copy to verify enforcement. This statically checks Crossgrain's Python architecture only, not user repository boundaries or dynamic imports.

### Project management, impact, and checks update

Project mutation now uses TOML-preserving edits, explicit glob exclusions, a manifest-only shadow workspace for validation, dry-run diffs, optimistic checks, atomic individual file writes and best-effort rollback. These are not crash-atomic transactions or multi-process locking; shadow validation may reject otherwise valid absolute-path or symlink layouts. Project creation uses the explicit `minimal` manifest-only template. Project impact reuses the conservative affected-project calculation. `check` commands delegate to named root tasks with caching disabled, not built-in policy engines; commit base is passed via `CROSSGRAIN_CHECK_BASE`. Release commands are still safe scaffolds. Earlier notes referring to missing project mutation or check delegation are historical.

### Project documentation generation

`project docs` now renders project README and AGENTS files from bundled or explicitly configured workspace-owned Jinja2 templates. CLI overrides project settings, which override workspace defaults, which override bundled templates. Context is declared metadata and task definitions (task environment omitted). Generation is explicit, previews are available without force, and overwrite requires `--force`; the existing mutation plan provides per-file atomic writes and best-effort multi-file rollback, not full transactional guarantees. Built-ins were verified inside a built wheel. Templates are trusted inputs, not a secure execution boundary; no native-manifest inference or automatic synchronization is performed.

### Self-hosting update

At that historical stage, the repository root had a Crossgrain workspace with three non-cached tasks: check-boundaries → test → check. `pixi run test` invoked `python -m crossgrain check`. Tests exercised the real workspace plan, watch fingerprints and check orchestration without recursively launching pytest. It was then root-task dogfooding: `projects = []`, and no hosted CI workflow had been added.

### Project layout and docs update

The initial root-only dogfood arrangement described above has been superseded: at that stage the Python package and its examples, tests and fixtures moved in `project/crossgrain/` with a project-level `crossgrain.toml`; root `crossgrain.toml` discovers it. The optional Fumadocs Next.js/MDX site lives in `docs/`, with a separate Bun lockfile and opt-in Pixi Node environment. A CI workflow was added in the later update below.

### Current update: Gherkin and repository policy

Meridian and its fixture-dependent polyglot integration were removed. Executable pytest-bdd dogfooding scenarios now exercise the actual Crossgrain project, but are not equivalent to the removed native polyglot integration. Pixi defines no tasks; Crossgrain owns the task graph. `.alint.yml` and `.alint/schemas/` check repository policy, and GitHub Actions and Lefthook both run `pixi run --locked crossgrain check`. The hosted workflow has not been exercised in GitHub.
