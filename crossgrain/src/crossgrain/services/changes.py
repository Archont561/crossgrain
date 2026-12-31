"""Change-source service using the local Git adapter."""

from pathlib import Path
from typing import Protocol

from ..adapters.git import git_changes as _git_changes
from ..errors import CrossgrainError


class ChangeSource(Protocol):
    name: str

    def changes(self, root: Path, base: str) -> list[str]: ...


class GitChangeSource:
    name = "git"

    def changes(self, root: Path, base: str) -> list[str]:
        return _git_changes(root, base)


_REGISTRY: dict[str, ChangeSource] = {}


def register_change_source(source: ChangeSource) -> ChangeSource:
    _REGISTRY[source.name] = source
    return source


def change_source_for(name: str) -> ChangeSource:
    try:
        return _REGISTRY[name]
    except KeyError as exc:
        raise CrossgrainError(f"unknown change source: {name}") from exc


register_change_source(GitChangeSource())


def git_changes(root: Path, base: str) -> list[str]:
    return change_source_for("git").changes(root, base)
