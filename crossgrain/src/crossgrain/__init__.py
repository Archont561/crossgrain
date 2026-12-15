"""Crossgrain: an experimental workspace task runner."""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _package_version

from .task_context import TaskArtifact, TaskContext

try:
    __version__ = _package_version("crossgrain")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

__all__ = ["TaskArtifact", "TaskContext", "__version__"]
