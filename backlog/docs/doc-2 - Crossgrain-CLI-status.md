---
id: doc-2
title: Crossgrain CLI status
type: guide
created_date: '2026-12-09T17:51:00Z'
updated_date: '2026-12-09T19:10:00Z'
---

## Crossgrain CLI command map

The Narthex CLI in `crossgrain/src/crossgrain/cli/` delegates to reusable services in `crossgrain/src/crossgrain/services/`; Narthex `Depends` injects workspace-scoped services and adapters at the CLI boundary. See [architecture](doc-1%20-%20Crossgrain-prototype-architecture.md). Run `crossgrain --help` or a group's `--help` for options. These APIs and formats remain experimental.

The Crossgrain repository dogfoods its runner via root `crossgrain.toml` tasks and `pixi run crossgrain check`. Its `crossgrain` project is discovered by the root manifest. Repository-specific `release-build` and `crossgrain:build` tasks support the GitHub release workflow; they do not implement the `crossgrain release` CLI scaffolds.

### Implemented commands

| Command | Behavior |
| --- | --- |
| `init [PATH]` | Create a minimal workspace manifest; refuses overwrite. |
| `validate` | Validate manifest schemas, graphs, paths, and settings. |
| `ontology`, `settings` | Print resolved workspace or settings JSON. |
| `list`, `plan SELECTOR`, `run SELECTOR` | List, plan, or execute task closures; `run` supports watch and parallelism. |
| `affected SELECTOR --base REF` | Explain affected tasks; `--run` executes the selected closure. |
| `impact --base REF [--json]` | Explain conservatively affected projects including reverse project dependents and affected cross-project task inputs/prerequisites. |
| `scaffold NAME --language ...` | Create a Bash/Python/TypeScript task script without editing manifests. |
| `project list`, `project show NAME` | Inspect projects, with optional JSON. |
| `workspace-docs` | Generate workspace README, AGENTS, or one configured additional community file; supports dry-run and overwrite protection. |
| `workspace-template readme\|agents` | Print a built-in workspace Jinja2 template. |
| `project docs NAME` | Generate project README.md and/or AGENTS.md with built-in or configured Jinja2 templates; supports `--document`, template overrides, `--dry-run`, and `--force`. |
| `project template readme\|agents` | Print a built-in Jinja2 template to copy and customize. |
| `project create NAME --template minimal` | Create and register a manifest-only project; supports `--path`, `--kind`, `--language`, `--dry-run`. |
| `project add PATH` | Register an existing valid project manifest; supports `--dry-run`. |
| `project remove NAME` | Unregister a project without deleting its files; supports `--dry-run`. |
| `project link PROJECT DEPENDENCY`, `project unlink PROJECT DEPENDENCY` | Modify declared project relationships; supports `--dry-run`. These do not create task edges or install packages. |
| `check` | Run configured root task `check` and its prerequisites. |
| `check boundaries` | Run configured root task `check-boundaries` and its prerequisites. |
| `check commits [--base REF]` | Run configured root task `check-commits`; pass `REF` in `CROSSGRAIN_CHECK_BASE` (empty when omitted). |
| `graph projects`, `graph tasks` | Show project or task graph, with optional JSON. |
| `artifact list`, `artifact show REF` | Inspect declared outputs, not freshness. |
| `report SELECTOR --role ROLE` | Summarize supported existing output files. |

#### Project mutation constraints

Paths for create/add are relative to the workspace root. `create` requires an explicit `--template minimal`; it creates only `crossgrain.toml`, not source, test, feature, or native manifest files. The default path is `packages/NAME`; use `--path` to choose another. Existing target directories are not overwritten.

Projects discovered by glob are unregistered by adding their exact workspace-relative root to `[workspace].project_excludes`; the glob is retained and project files are not deleted. Add clears that exclusion and creates an explicit registration. Removing a project referenced by remaining project dependencies or task prerequisites fails until the references are removed. `link` rejects cycles, unknown projects, and duplicates. `--dry-run` validates the proposed workspace and displays a unified diff without writing workspace files. TOML editing retains unrelated document content and surviving array comments where possible.

Plans are validated in a temporary manifest-only workspace and checked for concurrent edits before application. Individual file replacements are atomic where the filesystem supports them and multi-file failures use best-effort rollback; there is no multi-process lock or crash-atomic transaction. Absolute paths or symlink-based workspace layouts may not be representable faithfully in the temporary validation workspace; use ordinary workspace-relative paths. Creation uses same-filesystem hard links for no-clobber creation. Review diffs and keep version control backups.

#### Check delegation

These are task aliases, not policy engines. All checks run **only explicitly configured root tasks**, with the full prerequisite closure and caching disabled; missing tasks and failed commands return a nonzero status. `--base` does not itself compute or validate a Git range: the configured `check-commits` command must read and interpret `CROSSGRAIN_CHECK_BASE`. Values are passed as environment variables, not interpolated into a command by Crossgrain. External checkers must be installed/available in the invoking environment; Crossgrain does not install or isolate them. It does not validate checker coverage or whether a task claiming to check anything actually does so.

### Release scaffolds

These commands still print `not implemented` and exit 1 without side effects. `--dry-run` on a scaffold does not produce a plan.

- `release units`
- `release plan [UNIT] [--base REF]`
- `release prepare UNIT [--dry-run]`
- `release publish UNIT [--dry-run]`

There is no implemented release-unit manifest schema, planner, publisher, or backend. The signatures may change.

Artifact inspection shows existence, not freshness or provenance of the last run; it never runs the producer. JSON shapes are experimental. See the [limitations guide](../../docs/src/content/docs/explanation/limitations.mdx) for broader cache, watch and report limitations.

#### Pixi environment guard

Tasks may set `require-env` to a Pixi environment name. Crossgrain checks the inherited `PIXI_ENVIRONMENT_NAME` across the prerequisite closure before execution or cache use and reports conflicts. It does not manage environments; the marker can be spoofed.
