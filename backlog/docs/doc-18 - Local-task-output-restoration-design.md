---
id: doc-18
title: Local task output restoration design
type: specification
created_date: '2026-12-14T00:00:00Z'
---

## Status and scope

This is a design and evaluation proposal, not implemented Crossgrain functionality and
not approval for a cache format change. It satisfies TASK-24 by evaluating whether
restoring declared task outputs from the local Crossgrain cache provides useful speedups
and by specifying the safety contract required before implementation.

Current Crossgrain cache behavior validates output fingerprints but does not restore
missing outputs. This document designs local restoration only. Remote cache storage,
distributed coordination, and signing remain out of scope unless a separate decision
approves them.

## Current behavior (grounding)

Relevant implementation (`crossgrain/src/crossgrain/services/cache.py`,
`services/execution.py`):

- Cache is local and non-hermetic (`.crossgrain/cache/`, JSON records per task key).
- A task is cache-eligible only when caching is enabled, task cache is enabled, inputs
  are declared (`inputs is not None`), outputs are declared, and all prerequisite tasks
  declare outputs.
- Fingerprint (version 3) includes task key/command/cwd, input patterns and file hashes,
  manifest hashes, project source hashes, env, `require_env`, Pixi options, output
  metadata (path/role/format), and dependency output digests.
- Cache hit requires: stored fingerprint matches current fingerprint, stored output
  hashes match current output hashes, and no output hash is `missing`.
- On hit, execution skips the task (`cached`). On miss/failure path, execution
  invalidates the record, runs the task, verifies declared outputs exist, then stores a
  new record only if the fingerprint is unchanged after execution.
- Records are written atomically (`tempfile` + `fsync` + `os.replace`). Per-task
  cross-process locks (`flock`/`msvcrt`) serialize cacheable task execution.
- No output content is stored. Missing outputs therefore produce a miss and force
  rerun.

## Goals

- Decide whether local output restoration is worth implementing.
- Define a safe, explicit restore contract before any format change.
- Preserve current correctness guarantees: no silent stale restore, no workspace escape,
  no unsafe overwrite.

## Non-goals

- No remote/shared cache.
- No distributed coordination.
- No cache signing/attestation.
- No undeclared output capture.
- No implementation or cache-format migration in this task.

## Prototype and measurement (AC #1, AC #6)

### Micro-benchmark (disposable `/tmp` prototype, Linux sandbox, 2026-12-14)

Synthetic representative payloads (5 samples each, median reported):

| Payload | Size | Hash current output | Copy store | Copy restore | Tar gzip store | Tar gzip restore | Archive size | Round-trip hash match |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Small file (`coverage.xml`-like) | 6,000 B | 0.02 ms | 0.13 ms | 0.10 ms | 0.41 ms | 0.40 ms | 238 B | yes |
| Dist directory (3 files, wheel/sdist-like random bytes) | 786,445 B | 1.23 ms | 0.75 ms | 0.78 ms | 24.83 ms | 4.02 ms | 787,358 B | yes |
| Many small files (200 files) | 84,500 B | 4.86 ms | 14.91 ms | 14.65 ms | 30.20 ms | 24.04 ms | 4,377 B | yes |

### Safety prototype (disposable `/tmp`)

Verified behaviors in a throwaway workspace:

- Path traversal entry (`../escape.txt`) detected before extraction.
- Absolute path entry (`/tmp/abs.txt`) detected before extraction.
- Symlink entry detected (`issym=True`, link target visible) and can be rejected.
- Regular file mode bits preserved by tar round-trip (`0o755`).
- Atomic replace pattern works (`os.replace` temp -> target).
- Corrupted content changes digest (hash mismatch).

### Measurement interpretation

- Restore/copy cost is milliseconds for representative small outputs.
- Real recomputation cost for the declared-output tasks in this repository is much higher:
  `crossgrain:test` runs `pytest` (seconds to minutes depending on environment) and
  `crossgrain:build` runs the Python build after tests. A millisecond-scale restore is
  negligible compared with recomputation.
- Tar with gzip compression is slower than plain copy for these cases and gives poor benefit for
  already-compressed/random payloads. A directory copy snapshot is the simplest local
  format; a plain tar (optional compression only for compressible payloads) is viable if
  a single-file archive is preferred.
- Limits: synthetic payloads, no real `build`/`test` recompute benchmark in this
  sandbox, Linux only, no Windows/macOS timing.

## Proposed restore model

### Archive/snapshot format (AC #2)

Recommended local format: **directory snapshot per output** (content-addressed by
fingerprint + output name), plus a JSON manifest record.

Alternatives considered:

- **Directory copy snapshot (recommended for local prototype):** simple, preserves
  files/directories, easy to verify by walking files, no extraction parser surface.
- **Plain tar archive:** single file, easy atomic move; needs strict extraction safety.
- **Compressed tar:** useful only for compressible artifacts; extra CPU and poorer fit
  for wheels/sdists.

Suggested record layout (illustrative):

```text
.crossgrain/cache/
  <task-key-hash>.json          # existing metadata record
  <task-key-hash>/              # optional payload root (new)
    <output-name>/
      manifest.json
      payload/...
```

Record metadata (future version) should include:

- `version` (cache record format version, bumped when restore payload semantics change)
- `fingerprint`
- `outputs` (name -> declared path metadata + content digest + payload kind)
- `created_at` (informational)
- `producer` (task key)

The payload manifest per output should include:

- output name, declared relative path, role/format
- kind (`file` or `directory`)
- content digest (current hash scheme, or a stronger manifest digest)
- file list with per-file digest/size/mode type (regular file only in v1)
- snapshot format version

### Integrity and versioning (AC #2)

- Cache key remains the existing task fingerprint input contract (plus any explicit
  version bump when required).
- Record format version is separate from fingerprint version.
- A restore candidate is valid only when:
  - record format version is supported;
  - fingerprint matches current fingerprint;
  - output metadata matches declared outputs;
  - payload manifest exists and parses;
  - every payload file digest matches;
  - no payload entry is missing, corrupt, partial, or unsupported.
- On any mismatch/corruption/unsupported entry: treat as miss, invalidate record/payload,
  and fall back to normal execution.

## Safety contract (AC #3)

### Workspace boundary

- Only declared outputs may be restored.
- Every restore target must resolve under workspace root (`safe_path`-equivalent check
  on the declared output path and every materialized payload path).
- Reject absolute paths, `..` traversal, empty path segments that escape normalization,
  and any resolved path outside workspace root.
- Never restore into arbitrary locations.

### File types and symlinks

- v1 restore supports regular files and directories only.
- Reject symlinks, hard links, device nodes, FIFOs, sockets, and unknown tar member
  types.
- Reject payloads containing symlinks even if the link target appears safe; symlink
  targets can be changed by a race between check and use, or can escape via later replacement.
- If an existing destination contains unsafe/surprising types where replacement is not
  safe, fail closed (or invalidate and rerun after cleanup policy is explicitly chosen).

### Permissions and platform behavior

- Preserve regular file executable bit where portable; do not restore `setuid`/`setgid`.
- Normalize ownership to current user (no `chown` restore).
- On Windows, ignore POSIX-only mode bits that are not meaningful; document executable
  bit limitations.
- Use path normalization and case sensitivity checks where applicable; reject
  collisions that would map two payload paths to one filesystem target on
  case-insensitive systems.
- Do not restore extended attributes/ACLs in v1.

## Atomicity, concurrency, and interruption (AC #4)

### Atomic restore

- Restore into a staging location under `.crossgrain/cache/tmp` or a sibling temporary directory in
  the same filesystem.
- Verify payload digests in staging before publishing.
- Publish by atomic rename where possible.
- For existing destination replacement: move current destination aside (same filesystem),
  move staged payload into place, then remove the backup. On failure, attempt rollback.
- For multi-output tasks, restore as an all-or-nothing transaction at task level:
  either all declared outputs are restored/verified, or none are considered restored.

### Interruption recovery

- Temp/staging paths use unique names.
- A crash before publish leaves old state or no state, never a partially published
  payload.
- A crash after publish but before metadata cleanup may leave backup/temp directories; startup
  or next cache operation can clean orphan temporary directories with age/lock checks.
- Record write and payload publish order must ensure "metadata points to valid payload"
  invariant (write payload, fsync, write/replace manifest/record last).

### Concurrency and locks

- Reuse existing per-task cache lock for restore/store decisions.
- Hold lock across: refresh fingerprint, check hit/restore eligibility, restore,
  verify, and record invalidation/update.
- Never allow two processes to restore/write the same task payload concurrently.
- Overlapping output ownership is already rejected by workspace validation; restore must
  keep this invariant and refuse payloads that target undeclared/overlapping paths.

## Behavior matrix (AC #5)

| Case | Behavior |
| --- | --- |
| Fingerprint matches, outputs present and hashes match | Cache hit (existing behavior). No restore needed. |
| Fingerprint matches, output missing/corrupt, valid payload exists | Restore payload atomically, verify hashes, report restored/cache hit. |
| Fingerprint matches, payload missing/corrupt/unsupported | Invalidate cache entry, rerun task normally. |
| Fingerprint differs | Miss. Do not restore. |
| User modified outputs (fingerprint same but output hashes differ) | Treat as miss/invalid local state; do not overwrite user changes silently unless performing an explicit restore action under lock after invalidation decision. Default: invalidate and rerun. |
| User modified inputs | Fingerprint differs => miss. |
| Deleted outputs | If valid restorable payload exists for same fingerprint, restore may be possible; otherwise miss. |
| Undeclared side effects | Not restored. Documented non-goal/risk; tasks with required side effects must not enable restore. |
| Task failure | Never store/advance cache record or payload. |
| `--fresh` | Ignore cache hit/restore and rerun; may store new result on success. |
| `--no-cache` | Disable cache reads and writes/restores. |
| Output verification after restore | Mandatory: recompute hashes after restore and require match before reporting success. |

## Correctness and test plan (AC #6)

Prototype/implementation tests should run in disposable workspaces and cover:

- round-trip restore for file and directory outputs;
- hash mismatch/corrupt payload => miss + rerun;
- missing payload manifest/partial payload => miss + cleanup;
- path traversal (`..`) and absolute paths rejected;
- symlink/special-file payload rejected;
- output path outside workspace rejected;
- concurrent restore/store/rerun under per-task lock (no corruption);
- interruption during staging/publish leaves no partial published output;
- user-modified output with same fingerprint => safe behavior (no silent clobber);
- deleted output + valid payload => restore works;
- `--fresh` bypasses restore;
- `--no-cache` disables restore/store;
- restored result equivalent to fresh execution for representative tasks.

A real integration benchmark should compare at least:

- `crossgrain:build` (directory output) cold recompute vs warm restore;
- a file-output task (coverage/report-like) cold recompute vs warm restore.

## Recommendation (AC #7)

**Recommend: implement later, behind an explicit opt-in/guarded rollout, after design
approval.**

Why:

- Expected benefit is high for expensive tasks with declared outputs (tests/build/package
  generation) because restore cost is millisecond-scale while recompute is usually much
  larger.
- Current cache already has the key safety primitives (fingerprint, output hash
  verification, atomic record write, per-task lock), but it lacks payload storage and
  restore transaction logic.

Do not enable by default on first implementation. Roll out with:

- explicit config/flag;
- file+directory regular-output support only;
- strict path/symlink validation;
- mandatory post-restore verification;
- parity tests against fresh runs.

### Explicit non-goals

- Remote cache storage.
- Distributed cache coordination.
- Signing/attestation.
- Restoring undeclared outputs/side effects.
- Restoring symlinks/special files.

## Open questions

- Should v1 use directory-copy snapshots or plain tar archives?
- Should output digests remain `SHA-256` of content only, or include a file manifest
  (mode/type/relative path list) for stronger metadata checks?
- How should case-insensitive filesystem collisions be detected portably?
- Should restore be allowed when outputs are missing but also when outputs are present
  and hash-mismatched (with explicit policy), or always rerun by default?
