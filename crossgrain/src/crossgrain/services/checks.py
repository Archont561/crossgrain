"""Delegate named checks to explicitly configured workspace tasks."""

from collections.abc import Callable
from typing import ClassVar

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from .execution import ExecutionService


class CheckService:
    TASKS: ClassVar[dict[str, str]] = {
        "all": "check",
        "boundaries": "check-boundaries",
        "commits": "check-commits",
    }

    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def run(
        self,
        kind: str,
        *,
        base: str | None = None,
        emit: Callable[[str], None] | None = None,
    ) -> bool:
        if kind not in self.TASKS:
            raise CrossgrainError(f"unknown check: {kind}")
        task = self.TASKS[kind]
        if (
            task not in self.workspace.tasks
            or self.workspace.tasks[task].project is not None
        ):
            raise CrossgrainError(
                f"check {kind!r} is not configured; define root task [tasks.{task}] in crossgrain.toml"
            )
        # Check outcomes must be current, including prerequisites. No cache reads or writes.
        env = {"CROSSGRAIN_CHECK_BASE": base or ""} if kind == "commits" else None
        settings = self.workspace.effective_settings()
        return ExecutionService(self.workspace).run(
            [task], settings.jobs, emit=emit, cache_enabled=False, runtime_env=env
        )
