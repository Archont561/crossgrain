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


def run_shell(command: str, cwd: Path, env: dict[str, str]) -> int:
    return subprocess.run(command, cwd=cwd, env=env, shell=True, check=False).returncode


def run_argv(argv: list[str], cwd: Path, env: dict[str, str]) -> int:
    """Run an explicit argument vector without invoking a shell."""
    return subprocess.run(argv, cwd=cwd, env=env, check=False).returncode
