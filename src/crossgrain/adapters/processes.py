"""Execution adapter for ordinary shell commands."""

import os
import shlex
import subprocess
from pathlib import Path


def shell_quote(value: str) -> str:
    """Quote one shell argument for the platform used by run_shell."""
    if os.name == "nt":
        return subprocess.list2cmdline([value])
    return shlex.quote(value)


def run_shell(
    command: str,
    cwd: Path,
    env: dict[str, str],
    *,
    stdin: bytes | None = None,
) -> int:
    return subprocess.run(
        command, cwd=cwd, env=env, shell=True, input=stdin, check=False
    ).returncode


def run_argv(
    argv: list[str], cwd: Path, env: dict[str, str], *, stdin: bytes | None = None
) -> int:
    """Run an explicit argument vector without invoking a shell."""
    kwargs = {"cwd": cwd, "env": env}
    if stdin is not None:
        kwargs["input"] = stdin
    return subprocess.run(argv, check=False, **kwargs).returncode
