"""Change-source service using the local Git adapter."""

from pathlib import Path
from ..adapters.git import git_changes as _git_changes


def git_changes(root: Path, base: str) -> list[str]:
    return _git_changes(root, base)
