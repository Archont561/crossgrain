"""Execution adapter for ordinary shell commands."""

from pathlib import Path
import os
import shlex
import subprocess


def shell_quote(value: str) -> str:
    """Quote one shell argument for the platform used by run_shell."""
    if os.name == "nt":
        return subprocess.list2cmdline([value])
    return shlex.quote(value)


def run_shell(command: str, cwd: Path, env: dict[str, str]) -> int:
    return subprocess.run(command, cwd=cwd, env=env, shell=True).returncode
