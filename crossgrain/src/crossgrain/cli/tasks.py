from __future__ import annotations

import json
import time
from typing import Annotated

import typer

from ..services.changes import git_changes
from ..services.execution import RunOptions, run
from ..services.scaffold import scaffold_script
from ..services.watch import WatchOptions, WatchService
from ._app import app
from .common import app_context, checked, workspace


@app.command("list")
@checked
def list_tasks():
    """List project and root tasks."""
    ws = workspace()
    for k, t in sorted(ws.tasks.items()):
        typer.echo(
            f"{k}\t{ws.projects[t.project].path.relative_to(ws.root) if t.project else '.'}\t{','.join(t.tags)}"
        )


@app.command()
@checked
def plan(
    selector: str,
    tag: Annotated[
        list[str] | None,
        typer.Option("--tag", help="Filter initial selection; repeat for all tags."),
    ] = None,
):
    """Print the prerequisite-first task plan without running it."""
    ctx = app_context()
    task_plan = ctx.planning.plan(selector, tag)
    selected = task_plan.selected
    for k in task_plan.order:
        t = ctx.workspace.tasks[k]
        typer.echo(
            f"{k}"
            + (" [selected]" if k in selected else "")
            + (f" <- {', '.join(t.deps)}" if t.deps else "")
        )


@app.command("run")
@checked
def run_command(
    selector: str,
    tag: Annotated[list[str] | None, typer.Option("--tag")] = None,
    jobs: int | None = typer.Option(
        None, "--jobs", "-j", min=1, help="Override configured concurrency."
    ),
    fresh: bool = typer.Option(
        False, "--fresh", help="Bypass cache hits but update eligible cache records."
    ),
    cache: bool | None = typer.Option(
        None, "--cache/--no-cache", help="Override configured cache reads and writes."
    ),
    watch: bool = typer.Option(
        False, "--watch", help="Watch inputs/sources and rerun on change."
    ),
    interval: float | None = typer.Option(
        None, "--interval", min=0.1, help="Override watch polling interval."
    ),
    watch_backend: str | None = typer.Option(
        None,
        "--watch-backend",
        help="Watch backend: poll (default), hybrid, or native.",
    ),
):
    """Run a selector and its prerequisite closure."""
    ctx = app_context()
    ws = ctx.workspace
    selected = list(ctx.planning.plan(selector, tag).selected)

    def resolved(w):
        return w.effective_settings(
            jobs=jobs,
            cache=cache,
            watch_interval=interval,
            watch_backend=watch_backend,
        )

    config = resolved(ws)
    run_options = RunOptions.from_settings(config, fresh=fresh)
    ok = run(ws, selected, run_options, emit=typer.echo)
    if not watch:
        if not ok:
            raise typer.Exit(1)
        return
    typer.echo("Watching inputs and project sources; Ctrl-C to stop.")
    watch_options = WatchOptions.from_settings(config, fresh=fresh)
    watcher = WatchService(
        load=workspace,
        execute=run,
        sleep=time.sleep,
        emit=typer.echo,
        warn=lambda message: typer.echo(message, err=True),
        planning=lambda ws: app_context(ws).planning,
    )
    if not watcher.watch(
        ws, selector, tag, watch_options, resolved, ok, watch_options.fresh
    ):
        raise typer.Exit(1)


@app.command()
@checked
def affected(
    selector: str,
    base: str = typer.Option(
        ...,
        "--base",
        help="Git revision compared to working tree, including staged and untracked files.",
    ),
    tag: Annotated[list[str] | None, typer.Option("--tag")] = None,
    execute: bool = typer.Option(False, "--run"),
    jobs: int | None = typer.Option(None, "--jobs", "-j", min=1),
    fresh: bool = typer.Option(False, "--fresh"),
    cache: bool | None = typer.Option(None, "--cache/--no-cache"),
):
    """Explain conservative affected project selection and optionally run it."""
    ctx = app_context()
    ws = ctx.workspace
    changes = git_changes(ws.root, base)
    chosen, reasons = ctx.affected().affected(
        ctx.selectors.select(selector, tag), changes
    )
    if not chosen:
        typer.echo("No selected tasks affected.")
        return
    for k in chosen:
        typer.echo(f"{k}:")
        for why in reasons[k]:
            typer.echo(f"  - {why}")
    if execute:
        config = ws.effective_settings(jobs=jobs, cache=cache)
        options = RunOptions.from_settings(config, fresh=fresh)
        if not run(ws, chosen, options, emit=typer.echo):
            raise typer.Exit(1)


@app.command()
@checked
def scaffold(
    name: str,
    language: str = typer.Option(
        ..., "--language", "-l", help="bash, python, or typescript"
    ),
    project: str = typer.Option("", "--project", help="Project name; omit for root."),
):
    """Create a script and print a task snippet; never modify manifests."""
    ws = workspace()
    created = scaffold_script(ws, name, language, project)
    typer.echo(
        f'Created {created.script.relative_to(ws.root)}\nAdd to {created.manifest}:\n\n[tasks.{json.dumps(name)}]\ncommand = "{created.interpreter} scripts/{name}.{created.extension}"\ninputs = ["scripts/{name}.{created.extension}"]'
    )
