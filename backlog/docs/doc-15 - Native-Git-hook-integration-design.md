---
id: doc-15
title: Native Git hook integration design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This design was the basis for TASK-21 and the earlier TASK-55 review. For TASK-67,
the user explicitly approved replacing Lefthook ownership for the four modeled
client hooks: `pre-commit`, `prepare-commit-msg`, `commit-msg`, and `pre-push`.
That later approval supersedes the earlier no-installer/no-replacement recommendation
below. Lefthook's hosted `ci` group remains unchanged; this work does not authorize
other hosted CI changes.

Crossgrain remains a task orchestrator. Hook integration does not install tools,
activate Pixi, enforce security policy, provide a scripting language, or make Git
hooks a security boundary. CI remains an independent enforcement point.

The implementation exposes `crossgrain trigger <git-hook.event>` and explicit
`crossgrain hooks status|install|uninstall` commands. Installation handles the four
modeled events only. Task subscribers use a fixed event context; pre-commit dispatch
fails closed unless every selected task and prerequisite explicitly declares the
`git-index` context. Existing staged lint/secret tasks themselves use index-scoped
operations; the context is a task contract, not a claim that Crossgrain snapshots
arbitrary task inputs from the index.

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
- TASK-67 adds task-level Git-hook subscriptions and explicit native hook
  status/install/uninstall commands. The generic trigger selects event subscribers
  and uses the normal task planner/executor.

## Goals

- Define an explicit, opt-in lifecycle for registering Crossgrain-managed Git hooks.
- Preserve Git hook protocol semantics (arguments, stdin, env, exit codes,
  cancellation).
- Preserve staged-index correctness and safe path handling.
- Preserve Crossgrain task semantics (graph, env guards, skip/failure propagation,
  cache rules) when tasks are dispatched by hooks.
- Transfer the four modeled client hooks to Crossgrain with explicit install,
  replacement consent, backup, rollback, and uninstall behavior; keep Lefthook CI
  independent.

## Non-goals

- No automatic hook installation.
- No implicit installation or replacement of foreign hooks; `--replace` requires
  explicit user consent and preserves backups.
- No tool/bootstrap installation (no Pixi install, no package install) inside hook
  dispatch.
- No guarantee that hooks catch every issue; no weakening of CI.
- No generic shell templating or filename interpolation.
- No unrelated hosted CI migration or automatic tool/bootstrap installation.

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

### Historical recommendation and approved decision

The earlier staged recommendation favored leaving Lefthook in charge until parity
review. TASK-67's user-approved scope supersedes it for the four modeled client hooks:
Crossgrain now owns those hook files after explicit installation, while foreign hooks
require `--replace` and are backed up. The Lefthook `ci` group remains in place and
hosted CI is not migrated. Option B remains out of scope.

## Manifest shape (historical illustration)

The original workflow-level `[hooks]` sketch below is not implemented. TASK-67 uses
per-task `triggers = [{ type = "git-hook", event = ..., context = ... }]` and the
optional `hook-stdin = true` task field instead. This preserves task selectors and
lets multiple direct tasks and task-only workflows subscribe to one event.

```toml
# Historical illustrative shape; not the implemented schema.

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

### `crossgrain hooks status`

- Resolves the effective hooks path and reports all four hook file states and whether
  the path may be shared with other worktrees.
- Performs no writes or task execution.

### `crossgrain hooks install`

- Installs all four modeled dispatchers at Git's effective hooks path; there is no
  global install mode.
- Missing files are created atomically. Existing managed files are updated only when
  owned state and content/mode hashes match.
- Foreign regular files require `--replace`; the original bytes and mode are saved
  under the effective Git directory before replacing. Unknown, modified-managed,
  symlinked, non-regular, and unreadable hook files fail closed.
- A shared/common hook path requires `--shared`.
- Global `--dry-run` validates and reports the plan without writing. Atomic writes
  are fsynced and a failed multi-hook install rolls back earlier mutations.

### `crossgrain hooks uninstall`

- Removes only unchanged Crossgrain-managed dispatchers or restores saved foreign
  bytes/mode when backup metadata matches.
- Refuses modified dispatchers and mismatched/corrupt backups. A shared path requires
  `--shared`; global `--dry-run` is read-only.

There is no separate `hooks plan` or `hooks update` command in this implementation.

### Consent and ownership markers

Dispatcher files include a clear marker, for example:

```sh
# crossgrain-hook: v1
# managed-by: crossgrain
# hook: pre-commit
```

Rules:

- No marker => foreign file; never overwrite without explicit `--replace`.
- Marker present but malformed/unknown version => refuse with actionable error.
- Marker present and matching owner => managed only when stored content/mode hashes
  match the installed file.
- A backup is stored with path, original mode, and hash metadata under the effective
  Git directory's `crossgrain-hooks/` state location.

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

## CI independence and Crossgrain execution

### Existing checks to preserve

| Hook/group | Native task/event | Must preserve |
| --- | --- | --- |
| pre-commit staged lint | `lint-staged` on `git-hook.pre-commit` (`git-index`) | staged-index snapshot lint; no unstaged leakage; safe path handling |
| pre-commit secret scan | `secrets-staged` on `git-hook.pre-commit` (`git-index`) | staged secret scan with redaction and `--staged` |
| commit-msg | `lint-commit-message` on `git-hook.commit-msg` (`commit-message`, stdin opted in) | existing commit-message validation behavior |
| pre-push checks | `.crossgrain/workflows/pre-push.yaml` on `git-hook.pre-push` | non-slow fast tests and non-slow repo-policy tests |
| CI `lint-changed` task | `pixi run --locked crossgrain run lint-changed` directly | changed-file lint, conservative full fallback, docs-only classification output |

### TASK-67 implementation status

- Native lifecycle is explicit: `crossgrain hooks status`, `hooks install`, and
  `hooks uninstall`; `--dry-run` is honored for install/uninstall.
- Installation resolves Git's effective hooks path, refuses modified/unknown or
  non-regular hook files, requires `--replace` to back up foreign regular files, and
  rolls back partial writes. Shared paths require `--shared`.
- Generic event dispatch selects task-level and task-only workflow subscriptions,
  merges workflow edges, and plans through Crossgrain. Shell-step workflows and
  workflow/job bindings are rejected until they can use the normal workflow compiler
  safely in event fan-out.
- Disposable repositories cover actual Git commit and local push hook invocation,
  protocol forwarding, replacement/restore, worktree/custom-path consent, and
  injected install failure rollback. These tests do not constitute Windows validation
  or full behavioral parity for arbitrary external hook managers.
- Crossgrain owns the four client hooks; Lefthook's configuration and Pixi dependency
  have been removed. CI invokes `lint-changed` and the full `check` task directly,
  without installing or invoking Git hooks.
- This CI-path follow-up preserves the changed-file classifier, docs-only optimization,
  repository-policy checks, history secret scan, full-suite coverage, and platform
  verification; the task graph remains the source of dependencies.

### Non-regression rules

- Preserve every CI check and its existing docs-only/fallback behavior while invoking
  Crossgrain tasks directly.
- No implicit hook install or foreign-hook replacement.
- Preserve exact-index behavior for existing staged checks; do not infer staged safety
  from working-tree bytes or from an unverified task declaration.
- Keep unrelated lock/tooling changes separate from hook-dispatch behavior.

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
