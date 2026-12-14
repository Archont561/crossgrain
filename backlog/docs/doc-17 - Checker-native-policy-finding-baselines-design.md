---
id: doc-17
title: Checker-native policy finding baselines design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is a design investigation, not implemented Crossgrain functionality and not a
decision to add a generic Crossgrain-owned policy baseline engine. It satisfies
TASK-22 by specifying how Crossgrain workspaces can adopt policy checks incrementally
by orchestrating checker-owned finding baselines.

Crossgrain remains an orchestrator. Structural policy semantics and finding ownership
belong to the checker (Alint for repository policy in this workspace). Crossgrain
tasks may invoke baseline creation/enforcement commands, but must not silently create,
expand, or reinterpret a baseline.

## Current behavior (grounding)

- This repository uses Alint `0.22.1` (`pixi.toml`) with repository policy in
  `.alint.yml`.
- Crossgrain runs policy checks via `crossgrain run repo-check` (`alint check`,
  depends on `repo-policy-test` and `json-schema-check`; see `crossgrain.toml`).
- No Alint baseline file is configured in this repository.
- Decision-2: Alint owns repository structure/policy; Crossgrain orchestrates external
  checkers.

## Baseline concepts (AC #1)

These concepts must remain distinct:

| Concept | What it records | Purpose | Stored/updated by | Update rule |
| --- | --- | --- | --- | --- |
| **Policy-finding baseline** | Checker-native record of existing findings to suppress (for example Alint baseline entries keyed by rule/fingerprint/message/count). | Allow legacy repos to gate on *new* findings while existing debt is tracked. | The checker (Alint) writes the baseline file; humans review/commit it. | Updated only by an explicit baseline regeneration/accept command. Never updated by ordinary checks. |
| **Task cache record** | Fingerprint and output metadata for a successful task execution (Crossgrain local cache). | Skip rerunning a task when inputs/outputs/environment fingerprint match. | Crossgrain cache service (`.crossgrain/cache/` local state). | Written atomically on successful cacheable task completion; invalidated on mismatch/failure. |
| **Git base revision** | A Git commit/ref used as comparison input (for example `--base` for `affected`/impact or CI diff ranges). | Select/explain changed paths and affected work. | Git repository history / command arguments / CI event payload. | Not owned by Crossgrain; chosen per command/invocation. |
| **Local incremental-task baseline** | Task-owned last-successful change/file context for incremental execution (TASK-18 design). | Decide which files an incremental task should process next time. | Crossgrain task state (future design; separate from cache records). | Advanced only after successful task completion for the same context; never on failure; not a policy finding baseline. |

Non-conflation rules:

- A policy-finding baseline suppresses known findings; it does **not** mean the task is
  cache-hit clean, unaffected by Git changes, or safe to skip.
- A cache hit means prior task result is reusable for the same fingerprint; it does
  **not** suppress new policy findings.
- A Git base revision is an input to change comparison; it is not a finding baseline and
  not task state.
- An incremental-task baseline tracks processed file context; it must not store or hide
  policy findings.

## Alint native baseline workflow (AC #2)

Verified with Alint `0.22.1` in a disposable Git repository (`/tmp` smoke test,
2026-12-14).

### Commands and flags

- Create/snapshot baseline (whole-tree):
  - `alint baseline [PATH] [--output FILE]`
  - Default output: `.alint-baseline.json` at repo root.
  - Baseline is whole-tree; `--changed` is not accepted.
- Check with baseline suppression:
  - `alint check --baseline <FILE> [--strict-baseline] [--show-baselined] [PATH]`
- Regenerate/prune baseline:
  - `alint baseline [PATH] [--output FILE]` rewrites the baseline.
  - Stale-entry removal does not require `--accept-new`.
  - Adding new entries requires `--accept-new`; without it, Alint refuses and reports
    `+N / -M` summary (exit 2).

### Verified behavior

1. **Initial full-tree baseline creation**
   - Setup: two failing `file_exists` rules (`README.md`, `LICENSE` missing).
   - `alint check .` => exit 1, 2 violations.
   - `alint baseline .` => exit 0, writes `.alint-baseline.json` (2 entries).
   - Baseline format (observed): line-delimited JSON records: header line
     `{"schema_version":1,"alint_version":"0.22.1"}` followed by one JSON object per
     entry (`rule_id`, `path`, `fingerprint`, `count`, `message`).

2. **Normal CI/enforcement check with baseline**
   - `alint check --baseline .alint-baseline.json .` => exit 0.
   - Output reports suppressed baselined violations (`2 baselined violation(s) suppressed`).
   - New findings (not in baseline) still fail the check.

3. **Explicit acceptance of new debt**
   - Added a new failing rule (`CONTRIBUTING.md` missing) while baseline contained only
     prior entries.
   - `alint check --baseline .alint-baseline.json .` => exit 1; only the new violation
     reported (old entries suppressed).
   - `alint baseline .` (without `--accept-new`) => exit 2, refuses to grandfather new
     violation (`+1 / -0`).
   - `alint baseline --accept-new .` => exit 0, writes updated baseline including the new
     entry.

4. **Cleanup of fixed findings**
   - Fixed one finding (`README.md` created) but left baseline unchanged.
   - `alint check --baseline .alint-baseline.json .` => exit 0 by default; reports stale
     entry count and suggests running `alint baseline` to tighten the baseline.
   - `alint check --baseline .alint-baseline.json --strict-baseline .` => exit 1 because
     baseline has stale entries (build fails only with `--strict-baseline`).
   - `alint baseline .` (no `--accept-new`) => exit 0; rewrote baseline removing stale
     entry.

5. **Missing/unreadable baseline behavior**
   - Missing file: `alint check --baseline no-such-file.json .` => exit 2 with explicit
     error ("run `alint baseline` to create it"). Not a silent no-op.
   - Malformed file: `alint check --baseline /tmp/bad-baseline.json .` => exit 2 with
     explicit parse error.

6. **Optional stale-entry enforcement**
   - `--strict-baseline` makes stale entries fail. Default mode keeps builds green when
     debt is fixed but reports staleness.

7. **Whole-tree baseline snapshot**
   - `alint baseline --changed ...` is rejected (unknown argument). Baseline creation is
     whole-tree.

## Crossgrain task integration (AC #3)

Crossgrain should orchestrate Alint baseline workflows through explicit tasks/commands,
not by mutating baseline files during normal checks.

### Recommended task shape (illustrative)

```toml
# Illustrative only.

[tasks.repo-check]
command = "alint check --baseline .alint-baseline.json"
inputs = [".alint.yml", ".alint/**/*", ".alint-baseline.json", ...]
cache = false
tags = ["check", "repository", "policy"]

[tasks.repo-baseline]
command = "alint baseline --output .alint-baseline.json ."
inputs = [".alint.yml", ".alint/**/*"]
cache = false
tags = ["policy", "maintenance"]

[tasks.repo-baseline-accept]
command = "alint baseline --accept-new --output .alint-baseline.json ."
inputs = [".alint.yml", ".alint/**/*"]
cache = false
tags = ["policy", "maintenance", "manual"]
```

Rules:

- **Ordinary checks never create/expand baselines.** `check`/`ci` tasks use
  `alint check` (optionally with an existing baseline file) but never `alint baseline`.
- **Baseline creation/acceptance is explicit.** Separate maintenance task names make
  intent visible (`repo-baseline` vs `repo-baseline-accept`).
- **No silent expansion.** `--accept-new` is never part of default check/CI commands.
- **Missing baseline fails loudly.** If a check task references `--baseline FILE` and
  the file is missing/unreadable, Alint exits non-zero; Crossgrain must surface that
  failure normally.
- **Cache disabled.** Baseline/policy checks are safety gates; keep `cache = false`
  unless a future design proves safe context-aware caching.
- **Inputs include baseline/config/policy surfaces.** Baseline file, `.alint.yml`,
  schemas/scripts/rules, and relevant checked config surfaces should be declared so
  impact/cache reasoning can see them.

### CI recommendation

- CI runs `repo-check` (enforcement) only.
- CI does not run baseline regeneration.
- Optional strictness (`--strict-baseline`) is a maintainer choice: enable when the team
  wants stale-entry cleanup to be mandatory; otherwise keep default non-failing stale
  reporting.

## Ownership, scope, and review (AC #4)

### Ownership

- Baseline files are checker-owned artifacts, version-controlled in Git, reviewed like
  code.
- For Alint, default file name is `.alint-baseline.json` (repo root) unless a project
  needs a different explicit path.

### Scope

- **Workspace-root/shared policy:** one baseline for the root Alint config is the
  default (`.alint-baseline.json`).
- **Multiple projects/configs:** if projects run independent Alint configs, each config
  scope gets its own baseline file, named explicitly (for example
  `.alint-baseline.<scope>.json`) and referenced by the task for that scope.
- **No shared/global baseline merging by Crossgrain.** Crossgrain does not merge
  checker baselines across scopes.
- Baseline scope must match the check scope (same config/root/path assumptions).

### Review and migration expectations

- Baseline additions require human review in PRs; reviewers should treat new entries as
  accepted debt.
- PRs that fix findings should prefer regenerating/pruning baseline entries rather than
  leaving stale entries indefinitely.
- Renames/moves/config refactors may change finding identity; regenerate baseline in the same
  reviewed change and inspect diff.
- When Alint version changes, regenerate or validate baseline compatibility in CI/local
  checks; if format/semantics change, treat as an explicit migration.

## Checker-native vs generic Crossgrain baseline (AC #5)

### Option A: checker-native baselines (recommended)

Pros:

- Preserves checker semantics (fingerprints, suppression behavior, strictness).
- No lossy translation layer.
- Uses the tested Alint workflow (`--accept-new`, stale handling, parse errors).
- Keeps Crossgrain small and aligned with Decision-2.

Cons:

- Different checkers have different baseline formats/capabilities.
- Crossgrain cannot provide one uniform baseline UX across all tools.

### Option B: generic Crossgrain baseline format

Pros:

- Uniform orchestration UX across checkers.
- Potential central reporting.

Cons:

- Requires stable cross-checker finding identity (hard/unsafe).
- Risks hiding checker-specific semantics and false suppression.
- Duplicates checker responsibilities and creates drift.
- High maintenance and correctness risk.

### Recommendation

Use **checker-native baselines**. Crossgrain should orchestrate explicit baseline/check
commands per checker. Revisit a generic interchange format only if there is a concrete
cross-checker use case that cannot be met by native baselines and a stable identity
contract can be defined.

## Dogfood scenario (AC #6)

Disposable-repository scenario (verified with Alint 0.22.1, 2026-12-14):

1. **Pre-existing finding tolerated**
   - Repo has failing `require-readme` and `require-license` rules.
   - `alint baseline .` records both findings.
   - `alint check --baseline .alint-baseline.json .` passes (suppressed).

2. **Newly introduced finding fails**
   - Add new `require-contributing` rule/file expectation.
   - `alint check --baseline .alint-baseline.json .` fails with only the new finding;
     existing baselined findings remain suppressed.

3. **Fixed finding removed without accepting new debt**
   - Create `README.md` (fix existing finding), keep baseline unchanged.
   - `alint check --baseline .alint-baseline.json .` passes but reports stale entry.
   - `alint baseline .` (no `--accept-new`) rewrites baseline and prunes stale entry;
     it does not accept the new `require-contributing` debt.

This demonstrates the required safety property: baseline maintenance can tighten old
debt without silently accepting new debt.

## Limitations and conservative behavior (AC #7)

- **Finding identity can drift.** Line movement, file renames, rule/config changes,
  checker-version changes, or unstable message/fingerprint inputs can make an existing
  finding appear "new" or "stale".
- **Baselines are checker-version/config scoped.** Regenerate/validate when Alint or
  policy rules change.
- **Whole-tree snapshot only.** Alint baseline creation is not a changed-files
  operation; do not use it as an incremental selection mechanism.
- **Missing/unreadable/invalid baseline is an error.** Never treat it as "no baseline".
- **Do not auto-fix by rewriting baseline in CI.** CI should fail/report; humans accept
  debt explicitly.
- **No silent expansion.** `--accept-new` is a deliberate manual action.
- **Policy baselines are not cache records.** A passing baselined check does not create
  permission to skip future checks when inputs/config/version/context changed.

## Implementation notes (for later tasks)

- If adopted, add explicit Crossgrain tasks (`repo-check` with baseline, `repo-baseline`,
  `repo-baseline-accept`) and document them in repo docs.
- Consider adding baseline file to relevant policy/task inputs.
- Keep baseline workflow out of pre-commit auto-fix paths.
- Add integration tests for "missing baseline fails", "new finding fails", "stale entry
  pruned without accept-new", and "accept-new required for new debt".

No implementation is performed by TASK-22.
