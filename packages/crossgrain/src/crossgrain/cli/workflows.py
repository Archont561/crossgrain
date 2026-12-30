"""Explicit manual commands for local workflow discovery and execution."""

from __future__ import annotations

from typing import Annotated

from narthex import Argument, CommandGroup, Depends, Option

from ..errors import CrossgrainError
from ..services.execution import RunOptions
from ..services.workflow_execution import compile_workflow, execute_workflow
from ..services.workflows import WorkflowDefinition, discover_workflows
from ..services.workspace import Workspace
from ._app import CrossgrainContext, Text, app
from .common import checked, get_workspace

workflow_app = CommandGroup(
    "workflow", help="Manually inspect and run local workflows."
)


def _discover(workspace: Workspace) -> dict[str, WorkflowDefinition]:
    return discover_workflows(
        workspace.root,
        directories=workspace.manifest.workflows.directories,
    )


def _named(workflows: dict[str, WorkflowDefinition], name: str) -> WorkflowDefinition:
    workflow = workflows.get(name)
    if workflow is None:
        raise CrossgrainError(f"unknown workflow {name!r}")
    return workflow


@workflow_app.cmd("list")
@checked
def list_workflows(
    ctx: CrossgrainContext,
    ws: Workspace = Depends(get_workspace),  # noqa: B008
) -> None:
    """List statically validated local workflows without side effects."""
    workflows = _discover(ws)
    ctx.output(
        [
            {
                "workflow": name,
                "jobs": len(workflow.jobs),
                "inputs": len(workflow.inputs),
                "triggers": ",".join(trigger.type for trigger in workflow.triggers),
            }
            for name, workflow in sorted(workflows.items())
        ],
        shape=list[dict],
    )


@workflow_app.cmd("plan")
@checked
def plan_workflow(
    ctx: CrossgrainContext,
    ws: Workspace = Depends(get_workspace),  # noqa: B008
    name: str = Argument(),
    input: Annotated[
        list[str] | None,
        Option(help="Workflow input NAME=VALUE; repeat for paths inputs."),
    ] = None,
) -> None:
    """Compile and display a workflow plan without running any task or shell."""
    workflow = _named(_discover(ws), name)
    compiled = compile_workflow(workflow, ws, input or [])
    ctx.output(compiled.plan().as_dict())


@workflow_app.cmd("run")
@checked
def run_workflow(
    ctx: CrossgrainContext,
    ws: Workspace = Depends(get_workspace),  # noqa: B008
    name: str = Argument(),
    input: Annotated[
        list[str] | None,
        Option(help="Workflow input NAME=VALUE; repeat for paths inputs."),
    ] = None,
    jobs: int | None = Option(None, help="Override configured concurrency."),
    fresh: bool = Option(False, help="Bypass cache hits for eligible task steps."),
    cache: bool | None = Option(None, help="Override cache reads and writes."),
) -> None:
    """Explicitly run a named workflow through the task executor."""
    workflow = _named(_discover(ws), name)
    compiled = compile_workflow(workflow, ws, input or [])
    if ctx.dry:
        ctx.output(compiled.plan().as_dict())
        return
    options = RunOptions.from_settings(
        ws.effective_settings(jobs=jobs, cache=cache), fresh=fresh
    )
    ok = execute_workflow(
        compiled,
        options,
        emit=lambda line: ctx.output(Text(line)),
    )
    if not ok:
        raise SystemExit(1)


app.include(workflow_app)

__all__ = ["list_workflows", "plan_workflow", "run_workflow", "workflow_app"]
