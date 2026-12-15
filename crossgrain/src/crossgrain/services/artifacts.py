"""Declared artifact inspection; existence does not imply freshness."""

from pydantic import BaseModel

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .planning import PlanningService


class ArtifactInfo(BaseModel):
    reference: str
    producer: str
    name: str
    path: str
    role: str | None
    format: str | None
    exists: bool


class ArtifactService:
    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def _describe(self, task_key: str, name: str, spec: dict) -> ArtifactInfo:
        return ArtifactInfo(
            reference=f"{task_key}:{name}",
            producer=task_key,
            name=name,
            path=spec["absolute"].relative_to(self.workspace.root).as_posix(),
            role=spec.get("role"),
            format=spec.get("format"),
            exists=spec["absolute"].exists(),
        )

    def list(self, selector: str | None = None) -> list[ArtifactInfo]:
        ws = self.workspace
        keys = (
            PlanningService(ws).plan(selector).order
            if selector is not None
            else sorted(ws.tasks)
        )
        return [
            self._describe(key, name, spec)
            for key in keys
            for name, spec in ws.tasks[key].outputs.items()
        ]

    def show(self, reference: str) -> ArtifactInfo:
        ws = self.workspace
        if ":" not in reference:
            raise CrossgrainError(
                "artifact reference must be TASK:OUTPUT or PROJECT:TASK:OUTPUT"
            )
        key, name = reference.rsplit(":", 1)
        if key not in ws.tasks or name not in ws.tasks[key].outputs:
            raise CrossgrainError(f"unknown artifact: {reference}")
        return self._describe(key, name, ws.tasks[key].outputs[name])
