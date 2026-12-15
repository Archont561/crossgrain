"""Project-level conservative impact explanation."""

import json

import typer

from ..services.changes import git_changes
from ..services.impact import ImpactService
from ._app import app
from .common import app_context, checked


@app.command()
@checked
def impact(
    base: str = typer.Option(
        ..., "--base", help="Git revision compared to working tree."
    ),
    as_json: bool = typer.Option(False, "--json", help="Output JSON."),
):
    """Explain affected projects, including project and task dependencies."""
    ctx = app_context()
    ws = ctx.workspace
    changes = git_changes(ws.root, base)
    reasons = ImpactService(ws, graph=ctx.graph).project_reasons(changes)
    result = [
        {"project": name, "reasons": reasons[name]}
        for name in sorted(reasons)
        if reasons[name]
    ]
    if as_json:
        typer.echo(
            json.dumps({"base": base, "changes": changes, "projects": result}, indent=2)
        )
    elif not result:
        typer.echo("No projects affected.")
    else:
        for project in result:
            typer.echo(f"{project['project']}:")
            for reason in project["reasons"]:
                typer.echo(f"  - {reason}")
