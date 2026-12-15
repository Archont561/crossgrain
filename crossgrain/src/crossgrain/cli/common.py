"""Shared CLI error handling and workspace access."""

from functools import wraps
from pathlib import Path

import typer

from ..errors import CrossgrainError
from ..services.context import AppContext
from ..services.workspace import Workspace, WorkspaceService


def workspace() -> Workspace:
    """Load the workspace from the current directory."""
    return WorkspaceService().load(Path.cwd())


def app_context(ws: Workspace | None = None) -> AppContext:
    """Build shared services for a workspace (loaded from cwd by default)."""
    return AppContext.for_workspace(ws or workspace())


def checked(f):
    """Convert CrossgrainError into a CLI exit."""

    @wraps(f)
    def wrapper(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except CrossgrainError as e:
            typer.echo(f"error: {e}", err=True)
            raise typer.Exit(1)

    return wrapper


def not_implemented(command: str) -> None:
    """Never report success for an unimplemented operation, especially in CI."""
    typer.echo(
        f"error: {command} is scaffolded but not implemented; no changes were made",
        err=True,
    )
    raise typer.Exit(1)
