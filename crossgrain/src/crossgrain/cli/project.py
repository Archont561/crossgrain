"""Project inspection and safe, validated project management."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from ..services.project_mutation import ProjectMutationService
from ..services.projects import ProjectService
from ._app import app
from .common import checked, workspace

project_app = typer.Typer(
    no_args_is_help=True, help="Inspect and manage workspace projects."
)
app.add_typer(project_app, name="project")


@project_app.command("list")
@checked
def list_projects(as_json: bool = typer.Option(False, "--json", help="Output JSON.")):
    """List discovered projects (implemented; read-only)."""
    ws = workspace()
    projects = ProjectService(ws).list()
    if as_json:
        typer.echo(
            json.dumps(
                [p.model_dump(mode="json", exclude_none=True) for p in projects],
                indent=2,
            )
        )
    else:
        for p in projects:
            typer.echo(
                f"{p.metadata.name}\t{p.root}\t{p.metadata.kind or '-'}\t{','.join(p.metadata.languages)}"
            )


@project_app.command("show")
@checked
def show_project(
    name: str, as_json: bool = typer.Option(False, "--json", help="Output JSON.")
):
    """Show a project's metadata, dependencies, and tasks (read-only)."""
    ws = workspace()
    project = ProjectService(ws).show(name)
    data = project.model_dump(mode="json", exclude_none=True)
    if as_json:
        typer.echo(json.dumps(data, indent=2))
    else:
        typer.echo(f"Project: {name}\nRoot: {data['root']}")
        for key in ("description", "version", "kind"):
            if getattr(project.metadata, key) is not None:
                typer.echo(f"{key.title()}: {getattr(project.metadata, key)}")
        for label, values in [
            ("Languages", project.metadata.languages),
            ("Tags", project.metadata.tags),
            ("Dependencies", project.metadata.dependencies),
            ("Tasks", project.tasks),
        ]:
            typer.echo(f"{label}: {', '.join(values) if values else '-'}")


def _finish(plan, dry_run: bool):
    typer.echo(plan.message)
    if dry_run:
        typer.echo("Dry run; no workspace files changed.")
        typer.echo(plan.diff(), nl=False)
    else:
        plan.apply()
        typer.echo("Applied.")


@project_app.command("create")
@checked
def create_project(
    name: str,
    template: Annotated[
        str, typer.Option("--template", help="Explicit template: minimal.")
    ],
    path: Annotated[
        Path | None,
        typer.Option("--path", help="Project path relative to workspace root."),
    ] = None,
    kind: Annotated[str | None, typer.Option("--kind")] = None,
    language: Annotated[str | None, typer.Option("--language")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
):
    """Create and register a project from the minimal manifest-only template."""
    _finish(
        ProjectMutationService(workspace()).create(
            name, path=path, template=template, kind=kind, language=language
        ),
        dry_run,
    )


@project_app.command("add")
@checked
def add_project(path: Path, dry_run: bool = typer.Option(False, "--dry-run")):
    """Register an existing project path, relative to the workspace root."""
    _finish(ProjectMutationService(workspace()).add(path), dry_run)


@project_app.command("remove")
@checked
def remove_project(name: str, dry_run: bool = typer.Option(False, "--dry-run")):
    """Unregister a project without deleting its files."""
    _finish(ProjectMutationService(workspace()).remove(name), dry_run)


@project_app.command("link")
@checked
def link_project(
    project: str, dependency: str, dry_run: bool = typer.Option(False, "--dry-run")
):
    """Declare a project relationship (not a task edge or package install)."""
    _finish(ProjectMutationService(workspace()).link(project, dependency), dry_run)


@project_app.command("unlink")
@checked
def unlink_project(
    project: str, dependency: str, dry_run: bool = typer.Option(False, "--dry-run")
):
    """Remove a declared project relationship."""
    _finish(
        ProjectMutationService(workspace()).link(project, dependency, remove=True),
        dry_run,
    )


@project_app.command("template")
@checked
def project_template(document: str):
    """Print a built-in Jinja2 template (readme or agents) for customization."""
    from ..services.documentation import DocumentationService

    typer.echo(DocumentationService.builtin(document), nl=False)


@project_app.command("docs")
@checked
def project_docs(
    name: str,
    document: str = typer.Option("all", "--document", help="all, readme, or agents."),
    readme_template: str | None = typer.Option(
        None, "--readme-template", help="Workspace-relative template path or builtin."
    ),
    agents_template: str | None = typer.Option(
        None, "--agents-template", help="Workspace-relative template path or builtin."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show changes without writing."
    ),
    force: bool = typer.Option(
        False, "--force", help="Allow replacing existing files."
    ),
):
    """Generate README.md and/or AGENTS.md from project metadata."""
    from ..services.documentation import DocumentationService

    plan = DocumentationService(workspace()).plan(
        name,
        document=document,
        force=force,
        readme_template=readme_template,
        agents_template=agents_template,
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
