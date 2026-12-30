"""Crossgrain's Narthex command-line application."""

from pathlib import Path

from ..plugins import register_enabled_plugins
from ..services.workspace import WorkspaceService, read_toml
from . import (
    artifact,
    check,
    generate,
    git_hooks,
    graph,
    impact,
    project,
    release,
    report,
    tasks,
    triggers,
    workflows,
    workspace,
)
from ._app import app


def _workspace_root(path: Path) -> Path | None:
    """Find a root workspace manifest without treating project manifests as roots."""
    for candidate in (path.resolve(), *path.resolve().parents):
        manifest = candidate / "crossgrain.toml"
        if not manifest.is_file():
            continue
        data = read_toml(manifest)
        if isinstance(data.get("workspace"), dict):
            return candidate
    return None


def main() -> None:
    """Load enabled CLI capabilities for this workspace, then run Narthex."""
    root = _workspace_root(Path.cwd())
    if root is not None:
        workspace = WorkspaceService().load(root)
        register_enabled_plugins(app, workspace)
    app.run()


__all__ = [
    "app",
    "artifact",
    "check",
    "generate",
    "git_hooks",
    "graph",
    "impact",
    "main",
    "project",
    "release",
    "report",
    "tasks",
    "triggers",
    "workflows",
    "workspace",
]
