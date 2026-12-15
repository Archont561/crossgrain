"""Project queries on a validated workspace snapshot."""

from pydantic import BaseModel

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from ..models import ProjectMetadata, ProjectNode


class ProjectDetails(BaseModel):
    root: str
    metadata: ProjectMetadata
    tasks: list[str]


class ProjectService:
    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def list(self) -> list[ProjectNode]:
        ws = self.workspace
        return [
            ProjectNode(
                root=p.path.relative_to(ws.root).as_posix(), metadata=p.metadata
            )
            for p in sorted(ws.projects.values(), key=lambda p: p.name)
        ]

    def show(self, name: str) -> ProjectDetails:
        ws = self.workspace
        if name not in ws.projects:
            raise CrossgrainError(f"unknown project: {name}")
        p = ws.projects[name]
        return ProjectDetails(
            root=p.path.relative_to(ws.root).as_posix(),
            metadata=p.metadata,
            tasks=sorted(t.name for t in ws.tasks.values() if t.project == name),
        )
