"""Task planning, execution, impact selection and script scaffolding."""

from __future__ import annotations

import signal
import threading
from typing import Annotated

from narthex import Argument, Depends, Option

from ..services.context import AppContext as ServiceContext
from ..services.execution import RunOptions
from ..services.watch import WatchOptions, WatchService
from ..services.workspace import Workspace
from ._app import CrossgrainContext, Text, app
from .common import (
    checked,
    get_git_changes,
    get_scaffold_script,
    get_service_context,
    get_task_executor,
    get_watch_service,
    get_workspace,
)


def _positive(value):
    if value is not None and value < 1:
        raise ValueError("must be at least 1")
    return value


def _interval(value):
    if value is not None and value < 0.1:
        raise ValueError("must be at least 0.1")
    return value


@app.cmd("list")
@checked
def list_tasks(ctx: CrossgrainContext, ws: Workspace = Depends(get_workspace)) -> None:
    """List project and root tasks."""
    rows = [
        {
            "task": key,
            "path": str(ws.projects[task.project].path.relative_to(ws.root))
            if task.project
            else ".",
            "tags": ",".join(task.tags),
        }
        for key, task in sorted(ws.tasks.items())
    ]
    ctx.output(rows, shape=list[dict])


@app.cmd
@checked
def plan(
    ctx: CrossgrainContext,
    services: ServiceContext = Depends(get_service_context),
    selector: str = Argument(),
    tag: Annotated[
        list[str] | None, Option(help="Filter initial selection; repeat for all tags.")
    ] = None,
) -> None:
    """Print the prerequisite-first task plan without running it."""
    task_plan = services.planning.plan(selector, tag)
    selected = task_plan.selected
    ws = services.workspace
    lines = [
        key
        + (" [selected]" if key in selected else "")
        + (f" <- {', '.join(ws.tasks[key].deps)}" if ws.tasks[key].deps else "")
        for key in task_plan.order
    ]
    ctx.output(Text("\n".join(lines)))


@app.cmd("run")
@checked
def run_command(
    ctx: CrossgrainContext,
    services: ServiceContext = Depends(get_service_context),
    ws: Workspace = Depends(get_workspace),
    execute_tasks=Depends(get_task_executor),
    watcher: WatchService = Depends(get_watch_service),
    selector: str = Argument(),
    tag: Annotated[list[str] | None, Option()] = None,
    jobs: int | None = Option(
        None, validate=_positive, help="Override configured concurrency."
    ),
    fresh: bool = Option(
        False, help="Bypass cache hits but update eligible cache records."
    ),
    cache: bool | None = Option(
        None, help="Override configured cache reads and writes."
    ),
    watch: bool = Option(False, help="Watch inputs/sources and rerun on change."),
    interval: float | None = Option(
        None, validate=_interval, help="Override watch polling interval."
    ),
    watch_backend: str | None = Option(
        None, help="Watch backend: poll (default), hybrid, or native."
    ),
) -> None:
    """Run a selector and its prerequisite closure."""
    selected = list(services.planning.plan(selector, tag).selected)

    def resolved(workspace):
        return workspace.effective_settings(
            jobs=jobs, cache=cache, watch_interval=interval, watch_backend=watch_backend
        )

    config = resolved(ws)
    options = RunOptions.from_settings(config, fresh=fresh)
    if ctx.dry:
        ctx.output({"selector": selector, "selected": selected, "dry_run": True})
        return
    emit = lambda line: ctx.output(Text(line))
    ok = execute_tasks(ws, selected, options, emit=emit)
    if not watch:
        if not ok:
            raise SystemExit(1)
        return
    emit("Watching inputs and project sources; Ctrl-C to stop.")
    watch_options = WatchOptions.from_settings(config, fresh=fresh)
    interrupted = threading.Event()
    previous_handler = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, lambda _signum, _frame: interrupted.set())

    base_sleep = watcher.sleep

    def interruptible_sleep(seconds: float) -> None:
        base_sleep(seconds)
        if interrupted.is_set():
            raise KeyboardInterrupt

    watcher.sleep = interruptible_sleep
    try:
        if not watcher.watch(
            ws, selector, tag, watch_options, resolved, ok, watch_options.fresh
        ):
            raise SystemExit(1)
    finally:
        signal.signal(signal.SIGINT, previous_handler)


@app.cmd
@checked
def affected(
    ctx: CrossgrainContext,
    services: ServiceContext = Depends(get_service_context),
    ws: Workspace = Depends(get_workspace),
    execute_tasks=Depends(get_task_executor),
    selector: str = Argument(),
    base: str = Option(
        help="Git revision compared to working tree, including staged and untracked files."
    ),
    changes_reader=Depends(get_git_changes),
    tag: Annotated[list[str] | None, Option()] = None,
    run: bool = Option(False, help="Execute the affected tasks."),
    jobs: int | None = Option(None, validate=_positive),
    fresh: bool = Option(False),
    cache: bool | None = Option(None),
) -> None:
    """Explain conservative affected project selection and optionally run it."""
    changes = changes_reader(ws.root, base)
    chosen, reasons = services.affected().affected(
        services.selectors.select(selector, tag), changes
    )
    if not chosen:
        ctx.output(Text("No selected tasks affected."))
        return
    lines = []
    for key in chosen:
        lines.append(f"{key}:")
        lines.extend(f"  - {reason}" for reason in reasons[key])
    ctx.output(Text("\n".join(lines)))
    if run:
        if ctx.dry:
            ctx.output({"selected": chosen, "dry_run": True})
            return
        options = RunOptions.from_settings(
            ws.effective_settings(jobs=jobs, cache=cache), fresh=fresh
        )
        if not execute_tasks(
            ws, chosen, options, emit=lambda line: ctx.output(Text(line))
        ):
            raise SystemExit(1)


@app.cmd
@checked
def scaffold(
    ctx: CrossgrainContext,
    ws: Workspace = Depends(get_workspace),
    scaffold_operation=Depends(get_scaffold_script),
    name: str = Argument(),
    language: str = Option(help="bash, python, or typescript"),
    project: str = Option("", help="Project name; omit for root."),
) -> None:
    """Create a script and print a task snippet; never modify manifests."""
    if ctx.dry:
        ctx.output(Text(f"Would scaffold {name} ({language})"))
        return
    created = scaffold_operation(ws, name, language, project)
    ctx.output(
        Text(
            f'Created {created.script.relative_to(ws.root)}\nAdd to {created.manifest}:\n\n[tasks.{name!r}]\ncommand = "{created.interpreter} scripts/{name}.{created.extension}"\ninputs = ["scripts/{name}.{created.extension}"]'
        )
    )
