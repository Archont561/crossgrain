"""Event-driven dispatch for every declared Git-hook task and workflow."""

from __future__ import annotations

import sys
from typing import Annotated

from narthex import Argument, Depends, Option, UsageError

from ..errors import CrossgrainError
from ..services.event_triggers import hook_stdin_payload, select_hook_event
from ..services.execution import RunOptions
from ..services.planning import PlanningService
from ..services.workflow_triggers import (
    hook_runtime_environment,
    make_git_hook_request,
)
from ..services.workflows import discover_workflows
from ..services.workspace import Workspace
from ._app import CrossgrainContext, Text, app
from .common import checked, get_task_executor, get_workspace


@app.cmd("trigger")
@checked
def trigger_event(
    ctx: CrossgrainContext,
    ws: Workspace = Depends(get_workspace),  # noqa: B008
    execute_tasks=Depends(get_task_executor),  # noqa: B008
    event: str = Argument(),
    hook_arg: Annotated[
        list[str] | None,
        Option(help="One original Git hook argument; repeat to preserve ordering."),
    ] = None,
    jobs: int | None = Option(None, help="Override configured concurrency."),
    fresh: bool = Option(False, help="Bypass cache hits for eligible task steps."),
    cache: bool | None = Option(None, help="Override cache reads and writes."),
) -> None:
    """Dispatch every task/workflow subscribed to one supported Git hook event."""
    try:
        request = make_git_hook_request(ws.root, None, event, hook_arg or [])
        workflows = discover_workflows(
            ws.root,
            directories=ws.manifest.workflows.directories,
        )
        selection = select_hook_event(ws, workflows, request)
    except CrossgrainError as exc:
        raise UsageError(str(exc)) from exc
    if not selection.selected:
        ctx.output(Text(f"No subscribers for {request.event}."))
        return

    planning = PlanningService(selection.workspace)
    task_plan = planning.plan_selected(list(selection.selected))
    if request.event == "git-hook.pre-commit":
        for key in task_plan.order:
            task = selection.workspace.tasks[key]
            if not any(
                item.event == request.event and item.context == request.context
                for item in task.definition.triggers
            ):
                raise UsageError(
                    f"pre-commit prerequisite task {key!r} does not declare the "
                    "git-index context; refusing to run without staged-content provenance"
                )
    if ctx.dry:
        ctx.output(
            {
                "event": request.event,
                "context": request.context,
                "workflows": list(selection.workflows),
                "selected": list(task_plan.selected),
                "order": list(task_plan.order),
                "dry_run": True,
            }
        )
        return

    stdin_payload = hook_stdin_payload(
        request,
        selection.workspace,
        selection.selected,
        stdin=sys.stdin.buffer,
        root=ws.root,
    )
    options = RunOptions.from_settings(
        ws.effective_settings(jobs=jobs, cache=cache), fresh=fresh
    )
    runtime_env = hook_runtime_environment(request, stdin_opt_in=True)
    ok = execute_tasks(
        selection.workspace,
        list(task_plan.selected),
        options,
        emit=lambda line: ctx.output(Text(line)),
        runtime_env=runtime_env,
        hook_stdin=stdin_payload,
    )
    if not ok:
        raise SystemExit(1)


__all__ = ["trigger_event"]
