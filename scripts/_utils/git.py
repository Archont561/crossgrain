"""Helpers for reading the Git index."""

import subprocess
from pathlib import Path


def checked_output(*args: str) -> bytes:
    return subprocess.run(args, check=True, stdout=subprocess.PIPE).stdout


def staged_paths() -> list[str]:
    raw = checked_output(
        "git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z", "--"
    )
    return [
        part.decode("utf-8", "surrogateescape") for part in raw.split(b"\0") if part
    ]


def staged_link_target_changes() -> list[str]:
    """Return staged deleted/renamed paths that may invalidate existing links."""
    raw = checked_output(
        "git", "diff", "--cached", "--name-status", "-z", "--diff-filter=DR", "--"
    )
    fields = raw.split(b"\0")
    if fields and not fields[-1]:
        fields.pop()
    changed: list[str] = []
    index = 0
    while index < len(fields):
        status = fields[index].decode("ascii")
        index += 1
        count = 2 if status.startswith("R") else 1
        if not (status.startswith("D") or status.startswith("R")):
            raise ValueError(f"Unexpected staged path status: {status!r}")
        if index + count > len(fields):
            raise ValueError("Incomplete staged deletion/rename record")
        changed.extend(
            value.decode("utf-8", "surrogateescape")
            for value in fields[index : index + count]
        )
        index += count
    return changed


def git(root: Path, *args: str) -> str:
    """Run Git against a given repository and return its stripped output."""
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()
