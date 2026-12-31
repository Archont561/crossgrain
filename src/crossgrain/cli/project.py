"""Project inspection and safe, validated project management."""

from __future__ import annotations

from pathlib import Path

from narthex import Argument, CommandGroup, Depends, Option

from ..services.documentation import DocumentationService
from ..services.project_mutation import ProjectMutationService
from ..services.projects import ProjectService
from ._app import CrossgrainContext, Text, app
from .common import (
    checked,
    get_builtin_documentation_renderer,
    get_documentation_service,
    get_project_mutation_service,
    get_project_service,
)

project_app = CommandGroup("project", help="Inspect and manage workspace projects.")
app.include(project_app)


@project_app.cmd("list")
@checked
def list_projects(
    ctx: CrossgrainContext, service: ProjectService = Depends(get_project_service)
) -> None:
    """List discovered projects (implemented; read-only)."""
    projects = service.list()
    if ctx.json:
        ctx.output(
            [p.model_dump(mode="json", exclude_none=True) for p in projects],
            shape=list[dict],
        )
    else:
        ctx.output(
            Text(
                "\n".join(
                    f"{p.metadata.name}\t{p.root}\t{p.metadata.kind or '-'}\t{','.join(p.metadata.languages)}"
                    for p in projects
                )
            )
        )


@project_app.cmd("show")
@checked
def show_project(
    ctx: CrossgrainContext,
    service: ProjectService = Depends(get_project_service),
    name: str = Argument(),
) -> None:
    """Show a project's metadata, dependencies, and tasks (read-only)."""
    project = service.show(name)
    data = project.model_dump(mode="json", exclude_none=True)
    if ctx.json:
        ctx.output(data)
        return
    lines = [f"Project: {name}\nRoot: {data['root']}"]
    for key in ("description", "version", "kind"):
        value = getattr(project.metadata, key)
        if value is not None:
            lines.append(f"{key.title()}: {value}")
    for label, values in (
        ("Languages", project.metadata.languages),
        ("Tags", project.metadata.tags),
        ("Dependencies", project.metadata.dependencies),
        ("Tasks", project.tasks),
    ):
        lines.append(f"{label}: {', '.join(values) if values else '-'}")
    ctx.output(Text("\n".join(lines)))


def _finish(ctx: CrossgrainContext, plan) -> Text:
    """Apply a safe mutation plan or return its review diff."""
    lines = [plan.message]
    if ctx.dry:
        lines.append("Dry run; no workspace files changed.")
        diff = plan.diff()
        if diff:
            lines.append(diff.rstrip("\n"))
    else:
        plan.apply()
        lines.append("Applied.")
    return Text("\n".join(lines))


@project_app.cmd("create")
@checked
def create_project(
    ctx: CrossgrainContext,
    service: ProjectMutationService = Depends(get_project_mutation_service),
    name: str = Argument(),
    template: str = Option(help="Explicit template: minimal."),
    path: Path | None = Option(None, help="Project path relative to workspace root."),
    kind: str | None = Option(None),
    language: str | None = Option(None),
) -> None:
    """Create and register a project from the minimal manifest-only template."""
    ctx.output(
        _finish(
            ctx,
            service.create(
                name, path=path, template=template, kind=kind, language=language
            ),
        )
    )


@project_app.cmd("add")
@checked
def add_project(
    ctx: CrossgrainContext,
    service: ProjectMutationService = Depends(get_project_mutation_service),
    path: Path = Argument(),
) -> None:
    """Register an existing project path, relative to the workspace root."""
    ctx.output(_finish(ctx, service.add(path)))


@project_app.cmd("remove")
@checked
def remove_project(
    ctx: CrossgrainContext,
    service: ProjectMutationService = Depends(get_project_mutation_service),
    name: str = Argument(),
) -> None:
    """Unregister a project without deleting its files."""
    ctx.output(_finish(ctx, service.remove(name)))


@project_app.cmd("link")
@checked
def link_project(
    ctx: CrossgrainContext,
    service: ProjectMutationService = Depends(get_project_mutation_service),
    project: str = Argument(),
    dependency: str = Argument(),
) -> None:
    """Declare a project relationship (not a task edge or package install)."""
    ctx.output(_finish(ctx, service.link(project, dependency)))


@project_app.cmd("unlink")
@checked
def unlink_project(
    ctx: CrossgrainContext,
    service: ProjectMutationService = Depends(get_project_mutation_service),
    project: str = Argument(),
    dependency: str = Argument(),
) -> None:
    """Remove a declared project relationship."""
    ctx.output(_finish(ctx, service.link(project, dependency, remove=True)))


@project_app.cmd("template")
@checked
def project_template(
    ctx: CrossgrainContext,
    document: str = Argument(),
    render_builtin=Depends(get_builtin_documentation_renderer),
) -> None:
    """Print a built-in Jinja2 template (readme or agents) for customization."""
    ctx.output(Text(render_builtin(document)))


@project_app.cmd("docs")
@checked
def project_docs(
    ctx: CrossgrainContext,
    service: DocumentationService = Depends(get_documentation_service),
    name: str = Argument(),
    document: str = Option("all", help="all, readme, or agents."),
    readme_template: str | None = Option(
        None, help="Workspace-relative template path or builtin."
    ),
    agents_template: str | None = Option(
        None, help="Workspace-relative template path or builtin."
    ),
    force: bool = Option(False, help="Allow replacing existing files."),
) -> None:
    """Generate README.md and/or AGENTS.md from project metadata."""
    plan = service.plan(
        name,
        document=document,
        force=force,
        readme_template=readme_template,
        agents_template=agents_template,
    )
    lines = [
        plan.message,
        *(f"{kind} template: {source}" for kind, source in plan.sources),
    ]
    if ctx.dry:
        lines.append("Dry run; no workspace files changed.")
        if plan.requires_force:
            lines.append("Requires --force to write: " + ", ".join(plan.requires_force))
        diff = plan.diff()
        if diff:
            lines.append(diff.rstrip("\n"))
    else:
        plan.apply()
        lines.append("Applied.")
    ctx.output(Text("\n".join(lines)))
