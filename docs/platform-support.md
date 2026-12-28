# Platform support

Crossgrain is a Python CLI and is intended to run where Python 3.11+ is available.
This document records what has been exercised so far.

## Verified by CI / release automation

| Platform | Runner | What was exercised | Evidence |
| --- | --- | --- | --- |
| Linux x86-64 | `ubuntu-24.04` | `pixi run --locked -e release tox -e platform` (`python -m crossgrain --help` + `python -m pytest -q -c packages/crossgrain/pyproject.toml packages/crossgrain/tests`); full `crossgrain check` on Linux in CI; release build + wheel smoke test | CI run 49307733386 (`main@b0e97c4`, 2026-12-14) green; v0.1.0 release smoke in 49310467700 green |
| macOS ARM64 | `macos-15` / `macos-latest` (release smoke) | `tox -e platform` (CLI help + Crossgrain Python tests); release wheel smoke test | CI run 49307733386 green; v0.1.0 release smoke in 49310467700 green |
| Windows x86-64 | `windows-2022` / `windows-latest` (release smoke) | `tox -e platform` (CLI help + Crossgrain Python tests); release wheel smoke test | CI run 49307733386 green; v0.1.0 release smoke in 49310467700 green |

The full repository gate (`crossgrain check`, lint/tooling, docs build) is exercised on
Linux CI. The platform matrix focuses on Python/CLI behavior.

## Known limitations / differences

- **Git hooks on Windows:** the hook integration fixture is POSIX-shell-oriented and is
  skipped on Windows. Native Windows hook behavior is not fully verified.
- **Shell commands in tasks:** task commands run via the system shell (`bash`/POSIX
  assumptions in many repo tasks). Windows users should run Crossgrain under a compatible
  shell environment for shell-heavy task definitions.
- **Symlinks/permissions:** some filesystem behaviors (symlinks, executable bits) differ on
  Windows; tests that depend on POSIX semantics may be skipped or behave differently.
- **Pixi/tooling availability:** full dev tooling (the `shellcheck` and `hadolint` commands, Gitleaks, etc.) is
  provisioned through Pixi environments and is primarily validated on Linux CI.
- **Unsupported/untested:** native Windows PowerShell-only task scripts, ARM64 Linux, and
  other OS/Python combinations beyond the matrix above.

## Reproducing locally

Linux / macOS (with Pixi):

```sh
pixi run --locked -e release tox -e platform
```

Windows (PowerShell, with Pixi):

```powershell
pixi run --locked -e release tox -e platform
```

For the full repository checks (Linux-oriented toolchain):

```sh
pixi run --locked crossgrain check
```
