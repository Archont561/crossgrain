---
id: doc-15
title: Native Git hook integration design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is a design investigation, not implemented Crossgrain functionality and not a
decision to replace Lefthook. It satisfies TASK-21 by specifying how an explicitly
enabled Crossgrain integration could register and dispatch existing Crossgrain tasks
as Git hooks, while preserving current Lefthook behavior until a migration is
explicitly approved and verified.

Crossgrain remains a task orchestrator. Hook integration does not install tools,
activate Pixi, enforce security policy, provide a scripting language, or make Git
hooks a security boundary. CI remains an independent enforcement point.

**TASK-55 review:** doc-31 proposes dispatching local workflow runs from Git hooks
through the existing opt-in hook manager. This does not authorize a native hook
installer or replacement. This document remains authoritative for staged-index
isolation, explicit install/rollback, and Lefthook parity/removal gates; a pre-commit
workflow must never consume unstaged working-tree bytes in place of the exact index.

## Current behavior (grounding)

- `lefthook.yml` installs local hooks via `pixi run --locked lefthook install`.
- `pre-commit` runs `lint-staged` and `secrets-staged` in parallel (Lefthook jobs
  dispatch `crossgrain run ...` / gitleaks through Pixi).
- `commit-msg` runs `scripts/commit-msg/convco.sh` through `sh`.
- `pre-push` runs `:test-fast` (`--tag non-slow`) and `repo-policy-test-fast` in
  parallel through Pixi.
- CI uses the Lefthook `ci` group (`lint-changed`) via `crossgrain run lint-changed`;
  the script falls back to full repository lint/checks when the change range is
  unavailable and classifies docs-only MDX changes.
- `scripts/lint_staged.py` reads the Git index via `git checkout-index` into a
  temporary snapshot and lints that snapshot (not the unstaged working tree). It
  refuses symlink/escaping paths and handles deleted/renamed link targets
  conservatively.
- `scripts/secrets_staged.py` is not a separate script; the `secrets-staged` task runs
  `gitleaks git --pre-commit --staged --redact --verbose --no-banner`.
- Crossgrain currently has no hook install/status/uninstall commands and no hook
  manifest schema.

## Goals

- Define an explicit, opt-in lifecycle for registering Crossgrain-managed Git hooks.
- Preserve Git hook protocol semantics (arguments, stdin, env, exit codes,
  cancellation).
- Preserve staged-index correctness and safe path handling.
- Preserve Crossgrain task semantics (graph, env guards, skip/failure propagation,
  cache rules) when tasks are dispatched by hooks.
- Provide a migration path that keeps Lefthook working until parity is verified.

## Non-goals

- No automatic hook installation.
- No implicit replacement/removal of Lefthook.
- No tool/bootstrap installation (no Pixi install, no package install) inside hook
  dispatch.
- No guarantee that hooks catch every issue; no weakening of CI.
- No generic shell templating or filename interpolation.
- No implementation in this task.

## Alternatives considered

### A. Keep Lefthook as the hook manager (status quo)

- **Pros:** mature hook manager, existing config works, handles hook wiring/staging
  concerns, low risk.
- **Cons:** two configuration surfaces (`lefthook.yml` and Crossgrain tasks), hook
  behavior not expressed in Crossgrain manifest, Crossgrain cannot natively explain
  hook dispatch.

### B. Generate Lefthook configuration from Crossgrain metadata

- **Pros:** single source of intent (Crossgrain manifest), reuses Lefthook runtime.
- **Cons:** still depends on Lefthook binary/semantics; generator must be deterministic
  and avoid overwriting hand-edited Lefthook config; adds a translation layer.

### C. Native Crossgrain hook installer + dispatcher

- **Pros:** one tool/runtime surface, direct reuse of Crossgrain task graph and
  diagnostics, no Lefthook runtime dependency for hook dispatch.
- **Cons:** highest implementation/risk cost; Crossgrain must correctly handle Git hook
  path/worktree/manager/Windows portability details that Lefthook already handles.

### Recommendation

Do not replace Lefthook in one step. If pursued, use a staged path:

1. Keep Lefthook (A) as the default.
2. Design native lifecycle/dispatch (C) as an opt-in prototype that can run existing
   staged scripts/tasks without replacing Lefthook.
3. Only consider migration (removing Lefthook config/policy) after parity evidence,
   CI migration, and explicit maintainer approval.

Option B may be useful as a transitional artifact, but it should not become a second
long-term source of truth.

## Manifest shape (illustrative)

```toml
# Illustrative only: hook config is not implemented.

[hooks]
enabled = false # explicit opt-in; default false

[hooks.pre-commit]
tasks = ["lint-staged", "secrets-staged"]
parallel = true
fail_fast = true

[hooks.commit-msg]
tasks = ["commit-message-check"]
pass_args = true
pass_stdin = false

[hooks.pre-push]
tasks = ["crossgrain:test-fast:non-slow", "repo-policy-test-fast"]
parallel = true
```

Rules:

- Hook registration is data only. Presence in manifest does not install hooks.
- Task references use existing Crossgrain selector/task-reference forms; hook config
  must not invent a second task language.
- `pass_args`/`pass_stdin` defaults are defined per hook type (see protocol section).
- No shell command strings in hook config; hooks dispatch named Crossgrain tasks.

## Lifecycle (AC #1)

All commands are explicit. No Crossgrain command installs hooks implicitly.

### `crossgrain hooks plan` (preview)

- Reads manifest hook config and resolves target Git hook paths.
- Prints: hook name, configured tasks/selectors, resolved hook path, current file
  state (missing / Crossgrain-managed / foreign / unreadable), and intended action.
- Performs no writes, no task execution, no tool installation.
- Exit code is non-zero on invalid config or unresolved Git context.

### `crossgrain hooks install`

- Requires an explicit hook scope (default: current worktree hook path only; never
  global).
- For each selected hook:
  - resolve target path;
  - if file does not exist: write a Crossgrain-managed dispatcher atomically;
  - if file exists and is Crossgrain-managed: update only when content differs;
  - if file exists and is not Crossgrain-managed: refuse unless explicit
    `--adopt`/`--replace` consent is provided.
- `--adopt` requires an explicit backup path/strategy and records provenance.
- Supports `--dry-run` (same output as plan, no writes).
- Writes are atomic (temp file + fsync + rename in same directory). On partial
  failure, already-written files are rolled back to previous state when possible;
  failures are reported per hook.

### `crossgrain hooks status`

- Shows configured hooks, resolved paths, installed/not-installed state, ownership
  (Crossgrain-managed / foreign / missing / modified), and dispatcher version/hash.
- Read-only.

### `crossgrain hooks update`

- Re-renders managed dispatchers when Crossgrain version/template changes.
- Refuses to touch foreign hooks.
- Equivalent to install for missing managed hooks only when explicitly requested;
  default behavior updates existing managed hooks.

### `crossgrain hooks uninstall`

- Removes only Crossgrain-managed hook files whose ownership marker matches.
- Refuses to remove foreign or modified-unknown files.
- Restores a preserved backup only when that backup was created by Crossgrain for the
  same hook/path and metadata matches.
- Supports `--dry-run`.

### Consent and ownership markers

Dispatcher files include a clear marker, for example:

```sh
# crossgrain-hook: v1
# managed-by: crossgrain
# hook: pre-commit
# config-hash: <sha256>
```

Rules:

- No marker => foreign file; never overwrite.
- Marker present but malformed/unknown version => refuse with actionable error.
- Marker present and matching owner => managed.
- A backup is stored alongside metadata (path, timestamp, original mode, hash) in a
  Crossgrain-managed state location under `.crossgrain/` (not in the Git hooks directory) when
  replacement is explicitly consented.

## Git paths, worktrees, and platform dispatch (AC #2)

### Hook path resolution

Resolve hook directory with Git, not by assuming `.git/hooks`:

- `git rev-parse --git-path hooks` gives the effective hooks directory for the current
  worktree.
- `git rev-parse --git-common-dir` / `--git-dir` are recorded for diagnostics.
- Respect `core.hooksPath` (absolute or relative). Relative paths are resolved from
  the repository/worktree context as Git defines.

The plan/status output must show the resolved path and whether it came from default or
`core.hooksPath`.

### Worktrees and shared repositories

- Default install scope is the effective hooks path for the current worktree.
- The tool must detect when `core.hooksPath` or common-directory hook layout means a change
  affects other worktrees/shared checkouts; in that case it prints an impact warning
  and requires explicit confirmation (`--shared` or equivalent).
- Status reports the worktree path, Git directory, common directory, and effective hooks path.
- No command silently modifies behavior of another worktree.

### Existing hook managers

Detect and refuse to overwrite:

- Lefthook-managed hooks (Lefthook marker/content patterns).
- Husky (`.husky/`, hook scripts calling husky).
- pre-commit framework hooks (`# pre-commit` markers / config patterns).
- Custom non-Crossgrain executables.

When a foreign manager is present, `install` exits non-zero with a message that names
the detected manager/file and suggests `plan` or explicit adoption. Crossgrain does not
chain hooks automatically.

### Dispatcher executable permissions

Dispatcher files must be created with executable mode on Unix. On Windows, the design
must account for the Git hook execution model (Git for Windows executes `sh` scripts;
native `.exe`/`.cmd` shims require separate handling). The implementation plan must
test both:

- Git Bash / MSYS2-style hook execution on Windows.
- Native Windows process invocation where applicable.

The dispatcher should be a small POSIX shell shim when targeting the standard Git hook
execution path, with a clearly documented Windows limitation if a POSIX shell is not
available. The shim must not rely on Bash-only features unless explicitly documented.

### Interrupted writes and rollback

- Hook file writes are atomic per file.
- Install/update records an operation journal before mutation (target path, old
  content hash/mode, new content hash/mode, backup location).
- On interruption/failure after partial writes, `status` reports incomplete state and
  `install --recover`/`uninstall --recover` (or equivalent explicit recovery) can
  roll back using the journal.
- Journal updates are fsynced; no silent partial-success state.

## Git hook protocol (AC #3)

### Arguments

- Crossgrain dispatch preserves original Git hook arguments as an ordered list.
- The dispatcher passes them through without shell interpolation, quoting changes, or
  concatenation.
- `commit-msg`: exactly one argument (message file path) is forwarded as a path value.
- `pre-push`: remote name and remote URL arguments are forwarded; all ref update lines
  from stdin are forwarded.

### Standard input

- `pre-push` stdin is a stream of ref records (`<local ref> <local sha> <remote ref> <remote sha>`). The dispatcher must forward it intact.
- If multiple tasks consume stdin, Crossgrain reads stdin once into an internal buffer
  and replays the same bytes to each task that opts into stdin consumption, in
  deterministic order. Tasks that do not opt in receive no stdin.
- `commit-msg` does not consume hook stdin unless explicitly configured.
- Large stdin is buffered with a size limit; exceeding the limit fails with a clear
  error (no partial replay).

### Environment

- Preserve Git-provided environment variables and working directory.
- Do not clear the environment wholesale.
- Crossgrain-specific variables are additive and use a `CROSSGRAIN_` prefix
  (`CROSSGRAIN_HOOK_NAME`, `CROSSGRAIN_HOOK_SEQUENCE`, etc.) and must not overwrite
  Git-provided variables.
- Do not implicitly activate Pixi or install tools. If a configured task needs Pixi,
  the task/command itself must express that explicitly (as current tasks do).

### Failure and cancellation

- Non-zero exit from any required hook task fails the hook with the non-zero
  status of that task (first failure in sequential mode; deterministic failure policy in parallel
  mode).
- Signals/interrupts (`SIGINT`/`SIGTERM`) are propagated to running task processes;
  Crossgrain returns a non-zero exit and does not report success.
- No "success" message is printed after a failed/cancelled task.
- Hook dispatch exits non-zero on configuration/dispatch errors (missing crossgrain
  executable, invalid config, unreadable stdin buffer, missing required Git context).

## Staged-index content isolation and paths (AC #4)

### Index vs working tree

- Pre-commit/staged checks must operate on staged content, not unstaged working-tree
  content, unless a task explicitly declares working-tree mode.
- The default staged-file provider reuses the existing safe pattern: materialize index
  contents into a temporary snapshot (`git checkout-index --all --prefix ...`) and run
  lint/check tools against that snapshot.
- Crossgrain must not stage, stage again, or modify the user index.

### Path/change handling

The staged change model must provide normalized records (aligned with TASK-18):

- added, modified, deleted, renamed (old+new path), type changes as applicable.
- For pre-commit, include staged paths from `git diff --cached --name-status` (or
  equivalent plumbing with NUL delimiters).
- Deleted paths are excluded from content checks that require an existing file but are
  included in deletion-aware checks (link target cleanup, rename handling), matching
  existing `lint_staged.py` behavior.
- Renames preserve both paths. If rename detection is unavailable/ambiguous, fall back
  conservatively to add/delete records.

### Unusual filenames and argument safety

- Use NUL-delimited Git plumbing where possible.
- Preserve spaces, newlines, Unicode, leading dashes, and shell special characters.
- Never interpolate filenames into shell command strings.
- Pass file lists to child processes as argv vectors (depends on TASK-17 for generic
  placeholder/argv execution; prototype can pass through existing script tasks that
  already handle paths safely).
- Reject or safely handle paths outside the workspace/snapshot boundary.

### Partial staging

- Partial staging is common: index blob differs from working-tree blob for the same
  path.
- Checks that claim "staged" must use index content only.
- Formatting/auto-fix hooks are out of scope for the initial design; if ever added,
  they must be opt-in and must define behavior for partially staged files (never
  silently stage unstaged hunks).

### Secrets and sensitive output

- Staged secret scanning remains a dedicated task (`gitleaks` with redaction flags as
  currently configured).
- Hook output must not print secret values. Redaction is the responsibility of the scanning tool;
  Crossgrain must not add extra logging that echoes matched content.
- No scanner detects every secret class; CI/history scans remain separate.

## Task semantics, ordering, and runtime (AC #5)

### Task graph and semantics

- Hook dispatch resolves configured task selectors through normal Crossgrain planning:
  dependencies, task graph order, env guards, and failure/skip propagation apply.
- A hook is a trigger/context, not a new execution engine.
- `require-env` / Pixi environment constraints remain enforced as today. A hook must
  not bypass them and must not silently activate Pixi.

### Skip/cache semantics

- Hook execution defaults to **no cache reuse for staged-index contexts** unless a task
  explicitly declares it is safe for that context. Index content is not the same as
  working-tree files or CI base comparisons.
- Cache keys/contexts must distinguish `hook:pre-commit` staged-index runs from normal
  working-tree runs (aligned with TASK-18 change-context separation).
- A successful cached normal run must not satisfy a staged-index hook check.
- Skipped tasks propagate as defined by TASK-19 design (fail-closed for required
  dependents); hook dispatch reports skip/fail reasons.

### Ordering and parallelism

- Hook-level `parallel`/`fail_fast` are explicit. Default: sequential, fail-fast.
- Parallel hook tasks run only when configured; output is buffered/prefixed per task to
  avoid interleaving.
- Deterministic ordering is preserved when sequential.

### Recursion prevention

- Set `CROSSGRAIN_HOOK_RUNNING=<hook>` (and optionally a depth counter) in dispatched
  task environment.
- If a Crossgrain hook dispatcher sees the guard for the same hook/context, it exits
  with a clear error (or skips only when explicitly configured; default error to avoid
  hiding loops).
- Prevent `git` commands inside hooks from re-entering the same hook through
  `core.hooksPath` dispatch.

### Tool availability

- If a required executable is missing (`crossgrain`, `git`, `gitleaks`, `pixi`, etc.),
  fail with an actionable message naming the missing tool and the hook.
- Do not auto-install tools. Do not auto-run `pixi install`.
- The dispatcher may print a hint to run the documented install command, but exits
  non-zero.

## CI migration and Lefthook coexistence (AC #6)

### Existing checks to preserve

| Current hook/group | Current command/task | Must preserve |
| --- | --- | --- |
| pre-commit `lint-staged` | `pixi run --locked crossgrain run lint-staged` | staged-index snapshot lint; no unstaged leakage; safe path handling |
| pre-commit `secrets-staged` | `pixi run --locked crossgrain run secrets-staged` (`gitleaks` staged, redacted) | staged secret scan with redaction |
| commit-msg `convco` | `scripts/commit-msg/convco.sh` via `sh` | commit-message trailer/check behavior as currently configured |
| pre-push `non-slow-tests` | `pixi run --locked crossgrain run ':test-fast' --tag non-slow` | non-slow fast tests gate |
| pre-push `non-slow-repo-policy-tests` | `pixi run --locked crossgrain run repo-policy-test-fast` | non-slow repo-policy tests gate |
| CI `lint-changed` group | `pixi run --locked crossgrain run lint-changed` (Lefthook `ci` group) | changed-file lint, conservative full fallback, docs-only classification output |

### Migration plan

1. **Design only (this task):** no behavior change.
2. **Prototype:** add `crossgrain hooks plan/status` read-only commands and manifest
   schema; no installer.
3. **Opt-in installer:** implement install/update/uninstall with ownership markers,
   backup/rollback, and worktree-safe path resolution. Lefthook remains installed and
   authoritative.
4. **Parity run:** in disposable repos and CI, run native dispatcher and Lefthook path
   side by side for the same hook scenarios; compare exit codes and key diagnostics.
5. **CI migration:** move CI `lefthook run ci --no-auto-install` to an equivalent
   Crossgrain command only after parity is proven. Preserve:
   - changed-file lint behavior,
   - conservative full-check fallback when change range is unavailable,
   - docs-only classification/output contract.
6. **Hook migration:** only after explicit maintainer approval, replace Lefthook hook
   installation instructions with Crossgrain hook commands. Keep Lefthook config in
   repo until removal is separately approved.
7. **Removal (separate decision):** remove Lefthook config/dependency only after
   rollback instructions and platform verification are documented.

### Non-regression rules

- No CI weakening during migration.
- No removal of Lefthook until native path passes positive/negative/Windows/Unix tests.
- Keep `pixi.lock`/tooling changes separate from hook-dispatch behavior changes.

## Test plan (AC #7)

All hook tests run in disposable Git repositories/temporary directories; never mutate the real
developer repository hooks except through explicit test fixtures.

### Positive

- install creates managed dispatcher at resolved hook path.
- pre-commit dispatch runs configured tasks and passes on success.
- commit-msg receives message-file argument unchanged.
- pre-push receives remote arguments and full stdin ref records; multiple ref lines
  preserved.
- staged-index check sees staged content, not unstaged working-tree edits.
- partially staged file: staged content checked; unstaged hunk ignored.

### Negative

- failing task returns non-zero and blocks Git operation.
- interrupted task/signal returns non-zero; no success reported.
- missing `crossgrain`/tool executable gives actionable error.
- invalid hook config fails before install/dispatch side effects.
- unknown/malformed ownership marker is refused.
- foreign existing hook is not overwritten without explicit consent.

### Compatibility / safety

- `core.hooksPath` absolute and relative.
- linked worktree (`git worktree add`) resolves correct hook path.
- shared/common hook path warns/requires explicit confirmation.
- existing Lefthook/husky/pre-commit hooks detected and preserved.
- uninstall removes only managed hooks; backup restore only for matching metadata.
- Windows: hook dispatch under Git for Windows shell; path separators; CRLF-safe
  message files; no Bash-only shim assumptions.
- Unix: executable bit set; symlink hook path refused or handled safely.
- recursion guard prevents hook re-entry.
- unusual filenames: spaces, quotes, leading dash, Unicode, newline where platform
  allows.
- deleted/renamed staged paths handled without crashing.

### Bypass/security limitations

Document clearly:

- `git commit --no-verify` / `--no-gpg-sign`-style bypasses and `core.hooksPath`
  changes can skip local hooks.
- hooks are local convenience checks, not enforcement.
- CI and protected-branch policies remain required.
- secret scanners are best-effort; redaction reduces accidental exposure but is not a
  guarantee.

## Open questions / follow-ups

- Whether to support `core.hooksPath` pointing outside the repository (needs extra
  consent and path-safety rules).
- Whether commit-msg checks should be modeled as a Crossgrain task that receives the
  message path as a declared argument/input (depends on TASK-17 argv model).
- How to represent staged-file sets for generic tasks (depends on TASK-18 change
  contexts / TASK-17 placeholders).
- Whether hook dispatch should expose a structured JSON report for editor/CI reuse.

No implementation is performed by TASK-21.
