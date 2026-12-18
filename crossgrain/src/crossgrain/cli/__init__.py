"""Crossgrain's Narthex command-line application."""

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


def main() -> None:
    """Run the installed Crossgrain CLI."""
    app.run()


__all__ = [
    "app",
    "main",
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
