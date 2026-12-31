"""Compatibility facade for the prototype's original imports.

New code should use domain, services, and adapters directly. Internal layers do
not import this module; import-linter enforces that boundary.
"""

from .domain import Project, Task, TaskKey
from .domain_utils import safe_path, string_list, token
from .errors import CrossgrainError
from .services.affected import AffectedService
from .services.cache import fingerprint, hash_path
from .services.changes import git_changes
from .services.execution import RunOptions
from .services.execution import run as _run
from .services.graph import GraphService
from .services.planning import PlanningService
from .services.selectors import SelectorService
from .services.workspace import (
    Workspace,
    WorkspaceService,
    find_root,
    read_toml,
    validate_manifest,
)


def run(ws, selected, jobs=1, fresh=False, emit=print, *, cache_enabled=None):
    """Compatibility behavior; prefer ExecutionService in new code."""
    return _run(ws, selected, jobs, fresh, emit, cache_enabled=cache_enabled)


__all__ = [
    "AffectedService",
    "CrossgrainError",
    "GraphService",
    "PlanningService",
    "Project",
    "RunOptions",
    "SelectorService",
    "Task",
    "TaskKey",
    "Workspace",
    "WorkspaceService",
    "find_root",
    "fingerprint",
    "git_changes",
    "hash_path",
    "read_toml",
    "run",
    "safe_path",
    "string_list",
    "token",
    "validate_manifest",
]
