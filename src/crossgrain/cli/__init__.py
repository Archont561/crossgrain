"""Crossgrain's Narthex command-line application."""

from . import (
    artifact,
    check,
    generate,
    github,
    git_hooks,
    graph,
    impact,
    project,
    release,
    repository,
    report,
    tasks,
    triggers,
    workflows,
    workspace,
)
from ._app import app


def main() -> None:
    """Run the built-in Crossgrain task, workflow, and repository commands."""
    app.run()


__all__ = [
    "app",
    "artifact",
    "check",
    "generate",
    "github",
    "git_hooks",
    "graph",
    "impact",
    "main",
    "project",
    "release",
    "repository",
    "report",
    "tasks",
    "triggers",
    "workflows",
    "workspace",
]
