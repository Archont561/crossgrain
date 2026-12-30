"""In-memory workspace entities and the read-only workspace interface."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .models import ProjectMetadata, TaskDefinition, WorkspaceManifest


@dataclass(frozen=True)
class TaskKey:
    """Canonical task identity (root task or project-scoped task)."""

    project: str | None
    name: str

    @property
    def value(self) -> str:
        return f"{self.project}:{self.name}" if self.project is not None else self.name

    def __str__(self) -> str:
        return self.value

    @classmethod
    def for_task(cls, *, project: str | None, name: str) -> "TaskKey":
        """Build the canonical key for a task definition."""
        return cls(project=project, name=name)

    @staticmethod
    def split(value: str) -> tuple[str | None, str]:
        """Split a task reference into ``(scope, name)``.

        Returns ``(None, value)`` when no separator is present. When a
        separator is present the raw scope is returned as-is (possibly empty)
        so callers can preserve selector semantics while key/dependency parsing
        interprets an empty scope as a workspace-root task.
        """
        if ":" not in value:
            return None, value
        scope, name = value.rsplit(":", 1)
        return scope, name

    @classmethod
    def parse(cls, value: str) -> "TaskKey":
        """Parse a canonical task key (``name``, ``project:name``, or ``:name``)."""
        scope, name = cls.split(value)
        if scope is None or scope == "":
            return cls(project=None, name=name)
        return cls(project=scope, name=name)

    @staticmethod
    def resolve_dependency(ref: str, *, project: str | None) -> str:
        """Resolve a dependency ref to a canonical task key string."""
        scope, name = TaskKey.split(ref)
        if scope == "":
            return name
        if scope is None:
            return TaskKey.for_task(project=project, name=name).value
        return ref


@dataclass
class Project:
    name: str
    path: Path
    dependencies: list[str]
    tags: list[str]
    sources: list[str]
    metadata: ProjectMetadata


@dataclass
class Task:
    key: str
    name: str
    project: str | None
    cwd: Path
    command: str
    depends: list[str]
    inputs: list[str] | None
    outputs: dict[str, dict]
    tags: list[str]
    env: dict[str, str]
    cache: bool
    definition: TaskDefinition
    deps: list[str] = field(default_factory=list)
    # Invocation-only ordering edges added by compiled local workflows. These
    # do not alter task prerequisites, output bindings, or cache identity.
    workflow_deps: list[str] = field(default_factory=list)


class WorkspaceView(Protocol):
    root: Path
    manifest: WorkspaceManifest
    projects: dict[str, Project]
    tasks: dict[str, Task]
