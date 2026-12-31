"""Explicit manual commands for local workflow discovery and execution."""

from __future__ import annotations

from typing import Annotated

from narthex import Argument, CommandGroup, Depends, Option

from ..errors import CrossgrainError
from ..plugins import registered_workflow_actions
from ..services.execution import RunOptions
from ..services.watch import WatchOptions, WatchService
from ..services.workflow_execution import compile_workflow, execute_workflow
from ..services.workflow_triggers import (
    hook_runtime_environment,
    make_git_hook_request,
    match_git_hook_trigger,
    require_safe_hook_context,
)
from ..services.workflows import (
    GitHookTrigger,
    WatchTrigger,
    WorkflowDefinition,
    discover_workflows,
)
from ..services.workspace import Workspace
from ._app import CrossgrainContext, Text, app
from .common import checked, get_watch_service, get_workspace

workflow_app = CommandGroup(
    "workflow", help="Inspect, run, and foreground-watch local workflows."
)


def _watch_interval(value: float | None) -> float | None:
    if value is not None and value < 0.1:
        raise ValueError("must be at least 0.1")
    return value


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


def _compile(workflow, workspace, assignments):
    return compile_workflow(
        workflow,
        workspace,
        assignments,
        actions=registered_workflow_actions(app),
    )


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
                "triggers": ",".join(
                    trigger.event
                    if isinstance(trigger, GitHookTrigger)
                    else trigger.type
                    for trigger in workflow.triggers
                ),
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
    compiled = _compile(workflow, ws, input or [])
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
    compiled = _compile(workflow, ws, input or [])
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


@workflow_app.cmd("dispatch")
@checked
def dispatch_workflow_trigger(
    ctx: CrossgrainContext,
    ws: Workspace = Depends(get_workspace),  # noqa: B008
    name: str = Argument(),
    event: str = Option(help="Explicit hook event, such as git-hook.commit-msg."),
    hook_arg: Annotated[
        list[str] | None,
        Option(help="One original Git hook argument; repeat to preserve ordering."),
    ] = None,
    input: Annotated[
        list[str] | None,
        Option(help="Workflow input NAME=VALUE; repeat for paths inputs."),
    ] = None,
    jobs: int | None = Option(None, help="Override configured concurrency."),
    fresh: bool = Option(False, help="Bypass cache hits for eligible task steps."),
    cache: bool | None = Option(None, help="Override cache reads and writes."),
) -> None:
    """Explicitly dispatch one named workflow for one supported Git hook event."""
    workflow = _named(_discover(ws), name)
    request = make_git_hook_request(ws.root, name, event, hook_arg or [])
    match_git_hook_trigger(workflow, request)
    require_safe_hook_context(request)
    compiled = _compile(workflow, ws, input or [])
    if ctx.dry:
        ctx.output(compiled.plan().as_dict())
        return
    options = RunOptions.from_settings(
        ws.effective_settings(jobs=jobs, cache=cache), fresh=fresh
    )
    runtime_env = hook_runtime_environment(request)
    ok = execute_workflow(
        compiled,
        options,
        emit=lambda line: ctx.output(Text(line)),
        runtime_env=runtime_env,
    )
    if not ok:
        raise SystemExit(1)


@workflow_app.cmd("watch")
@checked
def watch_workflow(
    ctx: CrossgrainContext,
    ws: Workspace = Depends(get_workspace),  # noqa: B008
    watcher: WatchService = Depends(get_watch_service),  # noqa: B008
    name: str = Argument(),
    input: Annotated[
        list[str] | None,
        Option(help="Workflow input NAME=VALUE; repeat for paths inputs."),
    ] = None,
    jobs: int | None = Option(None, help="Override configured concurrency."),
    fresh: bool = Option(False, help="Bypass cache hits for eligible task steps."),
    cache: bool | None = Option(None, help="Override cache reads and writes."),
    interval: float | None = Option(
        None, validate=_watch_interval, help="Override watch polling interval."
    ),
    watch_backend: str | None = Option(
        None, help="Watch backend: poll (default), hybrid, or native."
    ),
) -> None:
    """Run a declared workflow in the foreground and rerun on path changes."""
    workflow = _named(_discover(ws), name)
    triggers = [
        trigger for trigger in workflow.triggers if isinstance(trigger, WatchTrigger)
    ]
    if len(triggers) != 1:
        raise CrossgrainError(
            f"workflow {name!r} must declare exactly one structural watch trigger"
        )
    trigger = triggers[0]
    compiled = _compile(workflow, ws, input or [])
    if ctx.dry:
        ctx.output(compiled.plan().as_dict())
        return

    def resolved(workspace):
        settings = workspace.effective_settings(
            jobs=jobs,
            cache=cache,
            watch_interval=interval,
            watch_backend=watch_backend,
        )
        return WatchOptions.from_settings(settings, fresh=fresh)

    config = resolved(ws)
    emit = lambda line: ctx.output(Text(line))
    emit("Watching workflow paths in the foreground; Ctrl-C to stop.")

    def dispatch(paths: list[str], full: bool) -> bool:
        nonlocal compiled
        if paths:
            for path in paths:
                emit(f"Changed: {path}")
        current_workspace = watcher.load()
        current_workflow = _named(_discover(current_workspace), name)
        compiled = _compile(current_workflow, current_workspace, input or [])
        options = RunOptions.from_settings(
            current_workspace.effective_settings(
                jobs=jobs,
                cache=cache,
                watch_interval=interval,
                watch_backend=watch_backend,
            ),
            fresh=fresh,
        )
        return execute_workflow(compiled, options, emit=emit)

    if not watcher.watch_files(ws, trigger.include, trigger.exclude, config, dispatch):
        raise SystemExit(1)


app.include(workflow_app)

__all__ = ["list_workflows", "plan_workflow", "run_workflow", "workflow_app"]
