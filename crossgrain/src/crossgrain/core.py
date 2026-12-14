"""Compatibility facade for the prototype's original imports.

New code should use domain, services, and adapters directly. Internal layers do
not import this module; import-linter enforces that boundary.
"""

from .domain import Project, Task
from .domain_utils import safe_path, string_list, token
from .errors import CrossgrainError
from .services.workspace import (
    Workspace,
    WorkspaceService,
    find_root as find_root,  # noqa: F401
    read_toml as read_toml,  # noqa: F401
    validate_manifest,
)
from .services.affected import AffectedService
from .services.graph import GraphService
from .services.planning import PlanningService
from .services.selectors import SelectorService
from .services.changes import git_changes
from .services.cache import fingerprint as fingerprint, hash_path  # noqa: F401
from .services.execution import run as _run


def run(ws, selected, jobs, fresh, emit=print, *, cache_enabled=None):
    """Compatibility behavior; prefer ExecutionService in new code."""
    return _run(ws, selected, jobs, fresh, emit, cache_enabled=cache_enabled)


__all__ = [
    "Project",
    "Task",
    "Workspace",
    "WorkspaceService",
    "CrossgrainError",
    "AffectedService",
    "GraphService",
    "PlanningService",
    "SelectorService",
    "find_root",
    "read_toml",
    "validate_manifest",
    "safe_path",
    "string_list",
    "token",
    "git_changes",
    "fingerprint",
    "hash_path",
    "run",
]
