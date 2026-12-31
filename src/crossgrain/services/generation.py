"""Shared helpers for explicit template/file generation flows."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..errors import CrossgrainError
from .project_mutation import FileEdit, MutationPlan


def read_text_file(path: Path) -> str:
    """Read a UTF-8 text file or raise a CrossgrainError."""
    try:
        with path.open("r", encoding="utf-8", newline="") as stream:
            return stream.read()
    except (OSError, UnicodeError) as exc:
        raise CrossgrainError(f"{path}: {exc}") from exc


@dataclass(frozen=True)
class GenerationPlan:
    """Base plan for generated-file changes."""

    mutation: MutationPlan
    requires_force: tuple[str, ...]

    @property
    def message(self) -> str:
        return self.mutation.message

    def diff(self) -> str:
        return self.mutation.diff()

    def apply(self) -> None:
        if self.requires_force:
            raise CrossgrainError(
                "existing files require --force: " + ", ".join(self.requires_force)
            )
        self.mutation.apply()


def plan_file_write(
    output: Path,
    content: str,
    *,
    root: Path,
    force: bool,
    display: str | None = None,
) -> tuple[FileEdit | None, str | None, str]:
    """Plan one text file write with shared safety and overwrite checks.

    Returns ``(edit_or_none, requires_force_relpath_or_none, relpath)``.
    """
    root = root.resolve()
    display = display or str(output)
    if output.is_symlink() or not output.resolve().is_relative_to(root):
        raise CrossgrainError(f"unsafe output path: {display}")
    if output.exists() and output.is_dir():
        raise CrossgrainError(f"output is a directory: {display}")
    if output.exists() and not output.is_file():
        raise CrossgrainError(f"output is not a regular file: {display}")
    before = read_text_file(output) if output.exists() else None
    rel = output.resolve().relative_to(root).as_posix()
    requires_force = rel if before is not None and not force else None
    edit = None if before == content else FileEdit(output, before, content)
    return edit, requires_force, rel
