"""Explicit generation of workspace-owned helper files."""

from __future__ import annotations

import typer

from ._app import app
from .common import checked, workspace

generate_app = typer.Typer(
    no_args_is_help=True, help="Generate explicit workspace helper files."
)
app.add_typer(generate_app, name="generate")


@generate_app.command("script-utils")
@checked
def generate_script_utils(
    directory: str = typer.Option(
        ...,
        "--dir",
        help="Workspace-relative directory for generated helper files.",
    ),
    lang: str = typer.Option(
        "all",
        "--lang",
        help="Helper language to generate: all, python, or shell.",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show changes without writing."
    ),
    force: bool = typer.Option(
        False, "--force", help="Allow replacing existing files."
    ),
):
    """Generate versioned Crossgrain task-script helper utilities."""
    from ..services.script_utils import ScriptUtilsService

    plan = ScriptUtilsService(workspace()).plan(
        directory=directory, lang=lang, force=force
    )
    typer.echo(plan.message)
    for kind, path in plan.files:
        typer.echo(f"{kind} helper: {path}")
    if dry_run:
        typer.echo("Dry run; no workspace files changed.")
        if plan.requires_force:
            typer.echo("Requires --force to write: " + ", ".join(plan.requires_force))
        typer.echo(plan.diff(), nl=False)
    else:
        plan.apply()
        typer.echo("Applied.")
