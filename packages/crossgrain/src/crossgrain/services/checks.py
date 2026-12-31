"""Delegate named checks to explicitly configured workspace tasks."""

from collections.abc import Callable, Mapping
from typing import ClassVar

from ..domain import WorkspaceView
from ..errors import CrossgrainError
from ..workflow_actions import RegisteredWorkflowAction
from .execution import ExecutionService, RunOptions
from .workflow_execution import WorkflowTaskCommandInvoker, compile_workflow
from .workflows import WorkflowDefinition, discover_workflows


class CheckService:
    TASKS: ClassVar[dict[str, str]] = {
        "all": "check",
        "boundaries": "check-boundaries",
        "commits": "check-commits",
    }

    def __init__(self, workspace: WorkspaceView):
        self.workspace = workspace

    def _validate_workflow(
        self,
        workflow: WorkflowDefinition,
        actions: Mapping[tuple[str, str], RegisteredWorkflowAction],
    ) -> None:
        compiled = compile_workflow(workflow, self.workspace, actions=actions)
        WorkflowTaskCommandInvoker(
            compiled.shell_steps,
            compiled.action_steps,
            compiled.lua_steps,
            workspace_root=self.workspace.root,
        ).preflight()

    def run(
        self,
        kind: str,
        *,
        base: str | None = None,
        emit: Callable[[str], None] | None = None,
        actions: Mapping[tuple[str, str], RegisteredWorkflowAction] | None = None,
    ) -> bool:
        if kind not in self.TASKS:
            raise CrossgrainError(f"unknown check: {kind}")
        task = self.TASKS[kind]
        if kind == "all":
            # Validate all local workflow documents and their Lua source before
            # running any configured check task that could have side effects.
            workflows = discover_workflows(self.workspace.root)
            for workflow in workflows.values():
                self._validate_workflow(workflow, actions or {})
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
        options = RunOptions(jobs=settings.jobs, cache_enabled=False)
        return ExecutionService(self.workspace).run(
            [task], options, emit=emit, runtime_env=env
        )
