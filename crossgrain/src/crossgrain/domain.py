"""In-memory workspace entities and the read-only workspace interface."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .models import ProjectMetadata, TaskDefinition, WorkspaceManifest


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


class WorkspaceView(Protocol):
    root: Path
    manifest: WorkspaceManifest
    projects: dict[str, Project]
    tasks: dict[str, Task]
