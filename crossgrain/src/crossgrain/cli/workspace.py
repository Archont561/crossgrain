from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from ..services.scaffold import init_workspace
from ._app import app
from .common import checked, workspace


@app.command()
@checked
def validate():
    """Validate workspace projects, graph, paths and task declarations."""
    ws = workspace()
    ws.effective_settings()
    typer.echo(f"Valid: {len(ws.projects)} projects, {len(ws.tasks)} tasks")


@app.command()
@checked
def ontology():
    """Print the validated workspace ontology and resolved edges as JSON."""
    typer.echo(workspace().ontology().model_dump_json(indent=2, exclude_none=True))


@app.command()
@checked
def settings():
    """Print effective workspace and environment settings as JSON."""
    typer.echo(workspace().effective_settings().model_dump_json(indent=2))


_DEFAULT_INIT_PATH = Path(".")


@app.command()
@checked
def init(path: Annotated[Path, typer.Argument()] = _DEFAULT_INIT_PATH):
    """Create a minimal workspace manifest without overwriting files."""
    f = init_workspace(path)
    typer.echo(f"Created {f}")


@app.command("workspace-docs")
@checked
def workspace_docs(
    document: str = typer.Option(
        "all",
        "--document",
        help="all (readme and agents), readme, agents, contributing, license, security, or code-of-conduct.",
    ),
    readme_template: str | None = typer.Option(
        None, "--readme-template", help="Workspace-relative template path or builtin."
    ),
    agents_template: str | None = typer.Option(
        None, "--agents-template", help="Workspace-relative template path or builtin."
    ),
    template: str | None = typer.Option(
        None, "--template", help="Template for one additional workspace document."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show changes without writing."
    ),
    force: bool = typer.Option(
        False, "--force", help="Allow replacing existing files."
    ),
):
    """Generate workspace-root documentation from templates."""
    from ..services.documentation import DocumentationService

    plan = DocumentationService(workspace()).plan(
        None,
        document=document,
        force=force,
        readme_template=readme_template,
        agents_template=agents_template,
        template=template,
    )
    typer.echo(plan.message)
    for kind, source in plan.sources:
        typer.echo(f"{kind} template: {source}")
    if dry_run:
        typer.echo("Dry run; no workspace files changed.")
        if plan.requires_force:
            typer.echo("Requires --force to write: " + ", ".join(plan.requires_force))
        typer.echo(plan.diff(), nl=False)
    else:
        plan.apply()
        typer.echo("Applied.")


@app.command("workspace-template")
@checked
def workspace_template(document: str):
    """Print a built-in workspace Jinja2 template (readme or agents)."""
    from ..services.documentation import DocumentationService

    typer.echo(DocumentationService.builtin(document, scope="workspace"), nl=False)
