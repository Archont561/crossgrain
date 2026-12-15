"""Typer CLI entry point and command registration."""

# Import command modules for side effects: their decorators register commands
# and groups on the shared Typer app.
from . import (
    artifact,
    check,
    generate,
    graph,
    impact,
    project,
    release,
    report,
    tasks,
    workspace,
)
from ._app import app

__all__ = [
    "app",
    "artifact",
    "check",
    "generate",
    "graph",
    "impact",
    "project",
    "release",
    "report",
    "tasks",
    "workspace",
]
